# SPDX-FileCopyrightText: 2025 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Configuration helpers for the hatchling integration."""

from __future__ import annotations

from codecs import lookup
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import TYPE_CHECKING, Any

from .command import parse_command_tokens
from .projection import PrereleaseProfile, selector_name
from .templating import TemplateFieldsConfig, VersionTupleConfig
from .writer import WriteConfig

if TYPE_CHECKING:
    from .projection import Channel

_ALLOWED_KEYS = {
    "channel",
    "command",
    "epoch",
    "prerelease",
    "template-fields",
    "version-field",
    "working-directory",
}


@dataclass(frozen=True, slots=True)
class PluginConfig:
    """Strongly typed view over the hatch configuration mapping."""

    command: tuple[str, ...] | None
    version_field: str
    working_directory: Path
    template_fields: TemplateFieldsConfig
    epoch: int | None
    channel: Channel = "local"
    prerelease: PrereleaseProfile = field(default_factory=PrereleaseProfile)

    @classmethod
    def from_mapping(
        cls,
        root: Path,
        config: Mapping[str, Any] | None,
    ) -> PluginConfig:
        """Parse user configuration under `[tool.hatch.version.nbgv]`."""
        data = dict(config or {})
        template_fields_mapping = data.pop("template-fields", None)
        if "write" in data:
            msg = (
                "Move [tool.hatch.version.nbgv.write] "
                "to [tool.hatch.build.hooks.nbgv]."
            )
            raise ValueError(msg)
        extra = set(data) - _ALLOWED_KEYS
        if extra:
            keys = ", ".join(sorted(extra))
            msg = f"Unsupported configuration keys: {keys}"
            raise ValueError(msg)

        command_value = data.get("command")
        command_tokens: tuple[str, ...] | None = None
        if command_value is not None:
            if isinstance(command_value, Sequence) and not isinstance(
                command_value, str
            ):
                command_tokens = tuple(
                    parse_command_tokens(tuple(command_value))
                )
            else:
                command_tokens = tuple(parse_command_tokens(str(command_value)))

        version_field = _parse_version_field(
            data.get("version-field", "SemVer2")
        )
        channel = data.get("channel", "local")
        if not isinstance(channel, str) or channel not in {
            "local",
            "public-index",
        }:
            msg = "'channel' must be either 'local' or 'public-index'"
            raise ValueError(msg)
        if "prerelease" in data and version_field not in {
            "SemVer2",
            "NpmPackageVersion",
        }:
            msg = "'prerelease' requires a SemVer2-family version-field"
            raise ValueError(msg)
        prerelease = (
            _parse_prerelease(data["prerelease"])
            if "prerelease" in data
            else PrereleaseProfile()
        )

        raw_directory = data.get("working-directory")
        project_root = Path(root)
        if raw_directory is None:
            working_directory = project_root
        else:
            directory_path = Path(str(raw_directory))
            if not directory_path.is_absolute():
                working_directory = project_root / directory_path
            else:
                working_directory = directory_path

        epoch_value = data.get("epoch")
        epoch = _parse_epoch(epoch_value) if epoch_value is not None else None

        template_fields = _parse_template_fields(template_fields_mapping)

        return cls(
            command_tokens,
            version_field,
            working_directory,
            template_fields,
            epoch,
            "local" if channel == "local" else "public-index",
            prerelease,
        )


def _parse_version_field(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        msg = "'version-field' must be a non-empty string"
        raise ValueError(msg)
    name = selector_name(value)
    if name is None:
        msg = (
            f"Unsupported version-field {value!r}. "
            "Use SemVer2 for package versions."
        )
        raise ValueError(msg)
    return name


def _parse_prerelease(value: object) -> PrereleaseProfile:
    if not isinstance(value, Mapping):
        msg = "'prerelease' must be a table"
        raise TypeError(msg)
    if extra := value.keys() - {"alpha", "beta", "rc", "allow-implicit-zero"}:
        msg = f"Unsupported prerelease keys: {', '.join(sorted(extra))}"
        raise ValueError(msg)
    return PrereleaseProfile(
        alpha=value.get("alpha", "alpha"),
        beta=value.get("beta", "beta"),
        rc=value.get("rc", "rc"),
        implicit_zero=value.get("allow-implicit-zero", False),
    )


def _parse_epoch(value: Any) -> int:  # noqa: ANN401
    if isinstance(value, bool):
        msg = "'epoch' must be an integer >= 0"
        raise TypeError(msg)
    if isinstance(value, int):
        epoch = value
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            msg = "'epoch' must be an integer >= 0"
            raise ValueError(msg)
        try:
            epoch = int(stripped, 10)
        except ValueError as exc:  # pragma: no cover - invalid config
            msg = "'epoch' must be an integer >= 0"
            raise ValueError(msg) from exc
    else:
        msg = "'epoch' must be an integer >= 0"
        raise TypeError(msg)
    if epoch < 0:
        msg = "'epoch' must be an integer >= 0"
        raise ValueError(msg)
    return epoch


def _parse_template_fields(mapping: Any) -> TemplateFieldsConfig:  # noqa: ANN401
    if mapping is None:
        return TemplateFieldsConfig()
    if not isinstance(mapping, Mapping):
        msg = "'template-fields' must be a mapping"
        raise TypeError(msg)
    data = dict(mapping)
    version_tuple_mapping = data.pop("version-tuple", None)
    if data:
        keys = ", ".join(sorted(data))
        msg = f"Unsupported template-fields keys: {keys}"
        raise ValueError(msg)
    version_tuple = _parse_version_tuple(version_tuple_mapping)
    return TemplateFieldsConfig(version_tuple=version_tuple)


def _parse_version_tuple(  # noqa: C901, PLR0912, PLR0915
    mapping: Any,  # noqa: ANN401
) -> VersionTupleConfig:
    if mapping is None:
        return VersionTupleConfig()
    if not isinstance(mapping, Mapping):
        msg = "'version-tuple' must be a mapping"
        raise TypeError(msg)
    data = dict(mapping)
    defaults = VersionTupleConfig()
    mode = data.pop("mode", defaults.mode)
    fields_value = data.pop("fields", defaults.fields)
    epoch = data.pop("epoch", defaults.epoch)
    double_quote = data.pop("double-quote", defaults.double_quote)
    normalized_prerelease = data.pop(
        "normalized-prerelease", defaults.normalized_prerelease
    )
    if data:
        keys = ", ".join(sorted(data))
        msg = f"Unsupported version-tuple keys: {keys}"
        raise ValueError(msg)
    if not isinstance(mode, str) or not mode.strip():
        msg = "'mode' must be a non-empty string"
        raise ValueError(msg)
    normalized_mode = mode.strip().lower()
    if normalized_mode not in {"nbgv", "pep440"}:
        msg = "'mode' must be either 'nbgv' or 'pep440'"
        raise ValueError(msg)
    nbgv_fields: tuple[str, ...]
    if isinstance(fields_value, str):
        candidate = fields_value.strip()
        if not candidate:
            msg = "'fields' cannot contain empty names"
            raise ValueError(msg)
        nbgv_fields = (candidate,)
    elif isinstance(fields_value, Sequence) and not isinstance(
        fields_value, str
    ):
        collected: list[str] = []
        for element in fields_value:
            if not isinstance(element, str) or not element.strip():
                msg = "'fields' entries must be non-empty strings"
                raise ValueError(msg)
            collected.append(element.strip())
        nbgv_fields = tuple(collected)
    else:
        msg = "'fields' must be a string or sequence of strings"
        raise TypeError(msg)
    if not nbgv_fields:
        msg = "'fields' must contain at least one entry"
        raise ValueError(msg)
    if epoch is not None and not isinstance(epoch, bool):
        msg = "'epoch' must be a boolean when provided"
        raise TypeError(msg)
    if not isinstance(double_quote, bool):
        msg = "'double-quote' must be a boolean"
        raise TypeError(msg)
    if not isinstance(normalized_prerelease, bool):
        msg = "'normalized-prerelease' must be a boolean"
        raise TypeError(msg)
    return VersionTupleConfig(
        mode=normalized_mode,
        fields=nbgv_fields,
        epoch=epoch,
        double_quote=double_quote,
        normalized_prerelease=normalized_prerelease,
    )


def _table(mapping: object, name: str) -> Mapping[str, Any]:
    if not isinstance(mapping, Mapping):
        msg = f"{name} must be a table."
        raise TypeError(msg)
    return mapping


def parse_build_hook(root: Path, build: object) -> WriteConfig | None:
    """Read the global file declaration without initializing a backend."""
    settings = _table(build, "Hatch build configuration")
    targets = _table(settings.get("targets", {}), "Hatch build targets")
    for name, target in targets.items():
        target_settings = _table(target, f"Hatch target {name}")
        if "nbgv" in _table(target_settings.get("hooks", {}), "Target hooks"):
            msg = "Declare the nbgv hook globally without target overrides."
            raise ValueError(msg)
    hooks = _table(settings.get("hooks", {}), "Hatch build hooks")
    if "nbgv" not in hooks:
        return None
    data = dict(_table(hooks["nbgv"], "The nbgv build hook"))
    enable = data.pop("enable-by-default", True)
    if not isinstance(enable, bool):
        msg = "'enable-by-default' must be a boolean"
        raise TypeError(msg)
    return _parse_hook_output(root, data)


def _parse_hook_output(root: Path, data: dict[str, Any]) -> WriteConfig:
    file_value = data.pop("file", None)
    if not isinstance(file_value, str) or not file_value.strip():
        msg = "The nbgv build hook 'file' must be a non-empty string."
        raise ValueError(msg)
    relative = Path(file_value)
    windows = PureWindowsPath(file_value)
    if relative.anchor or windows.anchor or ".." in windows.parts:
        msg = "The nbgv build hook 'file' must stay inside the project."
        raise ValueError(msg)
    root = root.resolve()
    file_path = root / relative
    resolved = file_path.resolve()
    reserved = {"pkg-info", "pyproject.toml", "hatch.toml"}
    if (
        not resolved.is_relative_to(root)
        or resolved == root
        or (resolved.parent == root and resolved.name.casefold() in reserved)
        or (file_path.exists() and not file_path.is_file())
        or file_path.is_symlink()
    ):
        msg = "The nbgv build hook requires a dedicated, regular project file."
        raise ValueError(msg)
    template = data.pop("template", None)
    if template is not None and not isinstance(template, str):
        msg = "The nbgv build hook 'template' must be a string."
        raise ValueError(msg)
    encoding = data.pop("encoding", "utf-8")
    if not isinstance(encoding, str) or not encoding:
        msg = "The nbgv build hook 'encoding' must be a non-empty string."
        raise ValueError(msg)
    lookup(encoding)
    if data:
        keys = ", ".join(sorted(data))
        msg = f"Unsupported nbgv build hook keys: {keys}"
        raise ValueError(msg)
    return WriteConfig(file=file_path, template=template, encoding=encoding)


__all__ = ["PluginConfig", "parse_build_hook"]
