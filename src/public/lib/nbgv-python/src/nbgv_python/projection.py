# SPDX-FileCopyrightText: 2025 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Project NBGV SemVer2 and its source facts into a Python package version."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from packaging.version import Version

from .errors import NbgvVersionNormalizationError
from .models import source_value

if TYPE_CHECKING:
    from .config import PluginConfig
    from .models import GitVersion

type Channel = Literal["local", "public-index"]

_NUMBER = r"(?:0|[1-9][0-9]*)"
_SEMVER = re.compile(
    rf"(?P<core>{_NUMBER}\.{_NUMBER}\.{_NUMBER})"
    r"(?:-(?P<pre>[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*))?"
    r"(?:\+(?P<local>[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*))?"
)
_RESERVED_LABELS = {"dev", "post", "r", "rev"}
_BUILD, _REVISION, _PRERELEASE = 2, 3, 4
_NUGET_SEMVER2 = 2


@dataclass(frozen=True, slots=True)
class PrereleaseProfile:
    """One NBGV label for each Python prerelease phase."""

    alpha: str = "alpha"
    beta: str = "beta"
    rc: str = "rc"
    implicit_zero: bool = False

    def __post_init__(self) -> None:
        """Validate the resolved vocabulary before version evaluation."""
        labels = (self.alpha, self.beta, self.rc)
        if any(
            not isinstance(label, str)
            or re.fullmatch("[a-z]+", label) is None
            or label in _RESERVED_LABELS
            for label in labels
        ):
            msg = (
                "'prerelease' labels must be lowercase ASCII letters "
                "and cannot be dev, post, r or rev"
            )
            raise ValueError(msg)
        if not self.alpha < self.beta < self.rc:
            msg = (
                "'prerelease' labels must be distinct "
                "and in ascending ASCII order"
            )
            raise ValueError(msg)
        if not isinstance(self.implicit_zero, bool):
            msg = "'prerelease.allow-implicit-zero' must be a boolean"
            raise TypeError(msg)

    def suffix(self, prerelease: str) -> str:
        """Construct the suffix supported by this vocabulary."""
        if not prerelease:
            return ""
        label, separator, number = prerelease.partition(".")
        phases = {self.alpha: "a", self.beta: "b", self.rc: "rc"}
        if separator and re.fullmatch(_NUMBER, number):
            if label == "dev":
                return f".dev{number}"
            if label in phases and (number != "0" or not self.implicit_zero):
                return phases[label] + number
        elif not separator and label in phases and self.implicit_zero:
            return phases[label] + "0"
        msg = (
            f"Unsupported SemVer2 prerelease {prerelease!r}. Use a configured "
            "phase with an explicit number or dev.N. With allow-implicit-zero, "
            "use a bare phase for zero."
        )
        raise ValueError(msg)


_SELECTORS = {
    "semver2": "SemVer2",
    "npmpackageversion": "NpmPackageVersion",
    "npm_package_version": "NpmPackageVersion",
    "nugetpackageversion": "NuGetPackageVersion",
    "nuget_package_version": "NuGetPackageVersion",
    "simpleversion": "SimpleVersion",
    "simple_version": "SimpleVersion",
    "version": "Version",
}


def selector_name(field: str) -> str | None:
    """Resolve a supported selector spelling once."""
    name = field.strip()
    if not name.isascii():
        return None
    return _SELECTORS.get(name.lower().replace("-", "_"))


def is_semver2_field(field: str) -> bool:
    """Recognize the field family that supports a custom prerelease profile."""
    return selector_name(field) in {"SemVer2", "NpmPackageVersion"}


def _source_height(
    payload: Mapping[str, object], options: Mapping[str, object]
) -> tuple[int | None, int]:
    version = source_value(options, "Version", default=None)
    if (
        not isinstance(version, Mapping)
        or "VersionHeightPosition" not in version
    ):
        msg = "Expected VersionOptions.Version.VersionHeightPosition from NBGV"
        raise ValueError(msg)
    position = source_value(version, "VersionHeightPosition")
    if position is not None and (
        type(position) is not int
        or position not in {_BUILD, _REVISION, _PRERELEASE}
    ):
        msg = "Unsupported VersionHeightPosition from NBGV"
        raise ValueError(msg)
    height = source_value(payload, "VersionHeight")
    offset = source_value(payload, "VersionHeightOffset")
    if type(height) is not int or height < 0 or type(offset) is not int:
        msg = (
            "Expected a non-negative VersionHeight "
            "and an integer VersionHeightOffset"
        )
        raise ValueError(msg)
    effective = (
        height + offset
        if position == _PRERELEASE or (position is not None and height > 0)
        else 0
    )
    if effective < 0:
        msg = "NBGV produced a negative effective version height"
        raise ValueError(msg)
    return position, effective


def _version_commit(
    selected_pre: str, source_pre: str, configured_prefix: object
) -> str:
    prefix = "g" if configured_prefix is None else configured_prefix
    if not isinstance(prefix, str) or not re.fullmatch("[a-zA-Z]+", prefix):
        msg = "NBGV GitCommitIdPrefix must contain only ASCII letters"
        raise ValueError(msg)
    # SemVer2 uses the version commit. GitCommitIdShort may name a different
    # commit when path filters exclude changes at checkout HEAD.
    expected_prefix = (source_pre + "." if source_pre else "") + prefix
    commit = selected_pre.removeprefix(expected_prefix)
    if commit == selected_pre or not re.fullmatch("[0-9a-fA-F]+", commit):
        msg = (
            "SemVer2 must contain the NBGV prerelease and one prefixed "
            "version commit"
        )
        raise ValueError(msg)
    return prefix + commit


def _source_options(payload: Mapping[str, object]) -> Mapping[str, object]:
    options = source_value(payload, "VersionOptions")
    if not isinstance(options, Mapping):
        msg = "Expected VersionOptions object from NBGV"
        raise TypeError(msg)
    return options


def _verify_core(
    payload: Mapping[str, object], core: str, position: int | None, height: int
) -> None:
    major, minor, build = (
        _nonnegative_integer(payload, key)
        for key in ("VersionMajor", "VersionMinor", "BuildNumber")
    )
    if core != f"{major}.{minor}.{build}":
        msg = "VersionMajor, VersionMinor and BuildNumber must match SemVer2"
        raise ValueError(msg)
    if position == _BUILD and build != height:
        msg = "BuildNumber must match the effective Build height"
        raise ValueError(msg)


def _project(
    value: object,
    profile: PrereleaseProfile,
    channel: Channel,
    epoch: int,
    payload: Mapping[str, object] | None,
) -> Version:
    match = _SEMVER.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        msg = "Expected a three-component SemVer2 string"
        raise ValueError(msg)
    prerelease = match["pre"] or ""
    metadata = match["local"]
    suffix = ""
    commit = None
    if payload is not None:
        if source_value(payload, "VersionFileFound", default=False) is not True:
            msg = "NBGV must find a valid version.json"
            raise ValueError(msg)
        options = _source_options(payload)
        public = source_value(payload, "PublicRelease")
        source_pre = source_value(payload, "PrereleaseVersionNoLeadingHyphen")
        if not isinstance(source_pre, str) or type(public) is not bool:
            msg = (
                "Expected PublicRelease "
                "and PrereleaseVersionNoLeadingHyphen from NBGV"
            )
            raise ValueError(msg)
        _check_metadata(payload, metadata)
        position, height = _source_height(payload, options)
        _verify_core(payload, match["core"], position, height)
        if public:
            if prerelease != source_pre:
                msg = (
                    "SemVer2 prerelease differs from "
                    "PrereleaseVersionNoLeadingHyphen"
                )
                raise ValueError(msg)
        else:
            commit = _version_commit(
                prerelease,
                source_pre,
                source_value(options, "GitCommitIdPrefix", default=None),
            )
            suffix = f".dev{height if position == _REVISION else 0}"
        prerelease = source_pre
    phase = profile.suffix(prerelease)
    if channel == "public-index" and (
        commit is not None or metadata is not None
    ):
        msg = "'public-index' requires PublicRelease=true and no build metadata"
        raise ValueError(msg)
    if commit is not None and phase.startswith(".dev"):
        msg = (
            "Non-public dev.N already uses the development suffix. "
            "Use a numbered phase such as alpha.N."
        )
        raise ValueError(msg)
    local = ".".join(piece for piece in (commit, metadata) if piece is not None)
    epoch_prefix = f"{epoch}!" if epoch else ""
    return Version(
        f"{epoch_prefix}{match['core']}{phase}{suffix}"
        + (f"+{local}" if local else "")
    )


def _check_metadata(
    payload: Mapping[str, object], metadata: str | None
) -> None:
    parts = source_value(payload, "BuildMetadata")
    if (
        not isinstance(parts, list)
        or not all(isinstance(part, str) and part for part in parts)
        or ".".join(parts) != (metadata or "")
    ):
        msg = "SemVer2 build metadata differs from the NBGV BuildMetadata array"
        raise ValueError(msg)


def project_semver2(value: object, *, field: str) -> str:
    """Normalize a standalone SemVer2-family string."""
    try:
        return str(_project(value, PrereleaseProfile(), "local", 0, None))
    except (TypeError, ValueError) as exc:
        raise NbgvVersionNormalizationError(
            field=field,
            value=value,
            message=f"Field {field!r} produced {value!r}. {exc}",
        ) from exc


def project_package(
    version: GitVersion, config: PluginConfig
) -> tuple[str, str]:
    """Return the exact selection and its canonical Python package version."""
    payload = version.raw
    name = config.version_field
    selected: object = None
    try:
        selected = source_value(payload, name)
        return _project_selection(name, selected, payload, config)
    except (TypeError, ValueError) as exc:
        raise NbgvVersionNormalizationError(
            field=name,
            value=selected,
            message=(
                f"Cannot use version-field {name!r}: {exc}. "
                "Check the selected NBGV project and JSON output. "
                "Use SemVer2 for builds requiring prerelease or commit data."
            ),
        ) from exc


def _project_selection(
    name: str,
    selected: object,
    payload: Mapping[str, object],
    config: PluginConfig,
) -> tuple[str, str]:
    if not isinstance(selected, str) or not selected:
        msg = f"Expected a nonempty {name} string"
        raise ValueError(msg)
    reference = source_value(payload, "SemVer2")
    base = _project(
        reference,
        config.prerelease,
        config.channel,
        config.epoch or 0,
        payload,
    )
    if name == "NuGetPackageVersion":
        _check_nuget_options(payload)
    if name in {"SemVer2", "NpmPackageVersion", "NuGetPackageVersion"}:
        if selected != reference:
            msg = f"{name} must match SemVer2 exactly"
            raise ValueError(msg)
        return selected, str(base)
    return selected, _project_numeric(name, selected, base, payload)


def _nonnegative_integer(payload: Mapping[str, object], key: str) -> int:
    value = source_value(payload, key)
    if type(value) is not int or value < 0:
        msg = f"Expected a non-negative integer {key} from NBGV"
        raise ValueError(msg)
    return value


def _check_nuget_options(payload: Mapping[str, object]) -> None:
    options = _source_options(payload)
    nuget = source_value(options, "NuGetPackageVersion", default=None)
    if isinstance(nuget, Mapping):
        semver = source_value(nuget, "SemVer", default=None)
        precision = source_value(nuget, "Precision", default=_BUILD)
        if (
            type(semver) in {int, float}
            and semver == _NUGET_SEMVER2
            and type(precision) is int
            and precision == _BUILD
        ):
            return
    msg = "NuGetPackageVersion requires SemVer 2 and Build precision"
    raise ValueError(msg)


def _project_numeric(
    name: str, selected: str, base: Version, payload: Mapping[str, object]
) -> str:
    if (
        payload["PublicRelease"] is not True
        or base.is_prerelease
        or base.local is not None
    ):
        msg = f"{name} requires a public final release without build metadata"
        raise ValueError(msg)
    core = ".".join(map(str, base.release))
    if name == "SimpleVersion":
        if selected == core:
            return str(base)
        msg = "SimpleVersion must match the three-component SemVer2 core"
        raise ValueError(msg)

    options = _source_options(payload)
    position, height = _source_height(payload, options)
    if position not in {None, _REVISION}:
        msg = (
            "Version requires Revision height or a fixed four-component version"
        )
        raise ValueError(msg)
    revision = _nonnegative_integer(payload, "VersionRevision")
    if selected != f"{core}.{revision}" or (
        position == _REVISION and revision != height
    ):
        msg = "Version must match the SemVer2 core and reported VersionRevision"
        raise ValueError(msg)
    epoch = f"{base.epoch}!" if base.epoch else ""
    return str(Version(epoch + selected))
