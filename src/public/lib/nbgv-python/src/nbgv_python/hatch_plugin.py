# SPDX-FileCopyrightText: 2025 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Hatchling integration that surfaces `nbgv` as a version source."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface
from hatchling.builders.utils import normalize_inclusion_map
from hatchling.metadata.spec import project_metadata_from_core_metadata
from hatchling.plugin import hookimpl
from hatchling.version.source.plugin.interface import VersionSourceInterface
from packaging.version import Version

from .config import PluginConfig, parse_build_hook
from .errors import NbgvError, NbgvVersionNormalizationError
from .projection import is_semver2_field, project_semver2
from .runner import NbgvRunner
from .templating import build_template_fields
from .versioning import normalize_version_field
from .writer import write_version_file


class NbgvVersionSource(VersionSourceInterface):
    """Hatch plugin that resolves package versions via `nbgv`."""

    PLUGIN_NAME = "nbgv"

    def __init__(
        self,
        *args: Any,  # noqa: ANN401
        **kwargs: Any,  # noqa: ANN401
    ) -> None:  # pragma: no cover
        """Initialize the plugin."""
        super().__init__(*args, **kwargs)
        self._version_data: dict[str, Any] | None = None
        self._template_fields: dict[str, Any] | None = None

    def get_version_data(self) -> dict[str, Any]:
        """Return the version mapping consumed by hatchling."""
        self._version_data = None
        self._template_fields = None
        try:
            root = Path(self.root)
            pkg_info = root / "PKG-INFO"
            if pkg_info.is_file():
                metadata = project_metadata_from_core_metadata(
                    pkg_info.read_text(encoding="utf-8")
                )
                return {"version": str(Version(metadata["version"]))}
            return self._evaluate_source(root)
        except (NbgvError, ValueError, TypeError, OSError) as exc:
            raise RuntimeError(str(exc)) from exc

    def _evaluate_source(self, root: Path) -> dict[str, Any]:
        config = PluginConfig.from_mapping(root, self.config.get("nbgv"))
        runner = NbgvRunner(command=config.command, command_base=root)
        version = runner.get_version(config.working_directory)
        selected = version.get(config.version_field)
        if selected is None:
            message = (
                f"Field '{config.version_field}' was not produced by "
                "'nbgv get-version'"
            )
            raise RuntimeError(message)
        if is_semver2_field(config.version_field):
            normalized = project_semver2(
                selected,
                field=config.version_field,
                profile=config.prerelease,
                channel=config.channel,
                epoch=config.epoch or 0,
                payload=version,
            )
        else:
            normalized = normalize_version_field(
                selected, field=config.version_field
            )
            if config.channel == "public-index" and (
                version.get("VersionFileFound") is not True
                or version.get("PublicRelease") is not True
                or version.get("BuildMetadata") != []
                or Version(normalized).local is not None
            ):
                message = (
                    "'public-index' requires a valid version file, "
                    "PublicRelease=true and no build or local metadata"
                )
                raise NbgvVersionNormalizationError(
                    field=config.version_field,
                    value=selected,
                    message=message,
                )
            if config.epoch:
                normalized = f"{config.epoch}!{normalized}"
        metadata = version.as_dict(include_raw=True)
        fields = build_template_fields(
            version=selected,
            normalized_version=normalized,
            version_info=metadata,
            config=config.template_fields,
        )
        data = {
            "version": normalized,
            "metadata": metadata,
            "template_fields": fields,
        }
        self._version_data = data
        self._template_fields = fields
        return data

    def set_version(  # pragma: no cover - hatch isolates CLI so we cannot test
        self, version: str, version_data: dict[str, Any]
    ) -> None:
        """Raise an error as version setting is not supported."""
        message = (
            "The nbgv hatch plugin does not support mutating the project "
            "version. Create a Git tag instead."
        )
        raise NotImplementedError(message)

    def get_template_fields(self) -> dict[str, Any] | None:
        """Expose template fields for potential build hooks."""
        return self._template_fields

    def fields_for_build(self, version: str) -> dict[str, Any]:
        """Return the fields used to establish builder metadata."""
        if (
            self._version_data is None
            or self._version_data["version"] != version
            or self._template_fields is None
        ):
            message = (
                "The version source did not supply matching build metadata."
            )
            raise RuntimeError(message)
        return self._template_fields


class NbgvBuildHook(BuildHookInterface):
    """Generate or include the file configured for the nbgv version source."""

    PLUGIN_NAME = "nbgv"

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        """Validate and materialize the file before traversal."""
        root = Path(self.root).resolve()
        metadata = self.metadata
        config = parse_build_hook(root, metadata.hatch.build_config)
        project = metadata.config["project"]
        if (
            config is None
            or "version" not in project.get("dynamic", ())
            or metadata.hatch.version.source_name != "nbgv"
        ):
            message = "The nbgv build hook requires a dynamic nbgv version."
            raise RuntimeError(message)
        if "write" in metadata.hatch.version.config.get("nbgv", {}):
            message = (
                "Move [tool.hatch.version.nbgv.write] "
                "to [tool.hatch.build.hooks.nbgv]."
            )
            raise RuntimeError(message)

        path = config.file.relative_to(root)
        distribution_path = self.build_config.get_distribution_path(str(path))
        if self.target_name == "sdist" and Path(distribution_path) != path:
            message = "Keep the generated file at its source path in the sdist."
            raise RuntimeError(message)
        self._check_inclusions(root, config.file, distribution_path, build_data)

        if (root / "PKG-INFO").is_file():
            if self.target_name == "sdist":
                message = "Build new sdists from the source checkout."
                raise RuntimeError(message)
            with config.file.open("rb") as stream:
                stream.read(1)
        else:
            source = metadata.hatch.version.source
            if not isinstance(source, NbgvVersionSource):
                message = (
                    "The nbgv hook requires the nbgv version source instance."
                )
                raise RuntimeError(message)
            write_version_file(
                config, source.fields_for_build(metadata.version), atomic=True
            )

        if version == "editable":
            pattern = "/" + "".join(
                f"\\{char}" if char in "\\[]!*#? " else char
                for char in path.as_posix()
            )
            build_data["artifacts"].append(pattern)
        else:
            build_data["force_include"][str(config.file)] = str(path)

    def _check_inclusions(
        self,
        root: Path,
        file: Path,
        distribution_path: str,
        build_data: dict[str, Any],
    ) -> None:
        destination = Path(distribution_path)
        generated = file.resolve()
        for mapping in (
            self.build_config.force_include,
            normalize_inclusion_map(build_data["force_include"], self.root),
            normalize_inclusion_map(
                build_data.get("force_include_editable", {}), self.root
            ),
        ):
            for raw_source, raw_destination in mapping.items():
                source = (root / raw_source).resolve()
                target = Path(
                    self.build_config.get_distribution_path(raw_destination)
                )
                if (
                    generated.is_relative_to(source)
                    or destination.is_relative_to(target)
                    or target.is_relative_to(destination)
                ):
                    message = "Remove the conflicting force-include."
                    raise RuntimeError(message)


@hookimpl
def hatch_register_version_source() -> type[VersionSourceInterface]:
    """Register the nbgv version source with hatch."""
    return NbgvVersionSource


@hookimpl
def hatch_register_build_hook() -> type[BuildHookInterface]:
    """Register file generation as an explicit Hatch build hook."""
    return NbgvBuildHook


__all__ = [
    "NbgvVersionSource",
    "hatch_register_build_hook",
    "hatch_register_version_source",
]
