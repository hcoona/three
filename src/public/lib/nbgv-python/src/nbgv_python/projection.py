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

if TYPE_CHECKING:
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


def is_semver2_field(field: str) -> bool:
    """Recognize the supported names and aliases for the SemVer2 projection."""
    return field.lower().replace("-", "_") in {
        "semver2",
        "npm_package_version",
        "npmpackageversion",
    }


def _source_height(payload: GitVersion, options: Mapping[str, object]) -> int:
    version = options.get("Version")
    if (
        not isinstance(version, Mapping)
        or "VersionHeightPosition" not in version
    ):
        msg = "Expected VersionOptions.Version.VersionHeightPosition from NBGV"
        raise ValueError(msg)
    position = version["VersionHeightPosition"]
    if position is not None and (
        type(position) is not int
        or position not in {_BUILD, _REVISION, _PRERELEASE}
    ):
        msg = "Unsupported VersionHeightPosition from NBGV"
        raise ValueError(msg)
    height = payload.get("VersionHeight")
    offset = payload.get("VersionHeightOffset")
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
    return effective if position == _REVISION else 0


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


def _project(
    value: object,
    profile: PrereleaseProfile,
    channel: Channel,
    epoch: int,
    payload: GitVersion | None,
) -> str:
    match = _SEMVER.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        msg = "Expected a three-component SemVer2 string"
        raise ValueError(msg)
    prerelease = match["pre"] or ""
    metadata = match["local"]
    suffix = ""
    commit = None
    if payload is not None:
        options = payload.get("VersionOptions")
        public = payload.get("PublicRelease")
        source_pre = payload.get("PrereleaseVersionNoLeadingHyphen")
        if payload.get("VersionFileFound") is not True:
            msg = "NBGV must find a valid version.json"
            raise ValueError(msg)
        if (
            not isinstance(options, Mapping)
            or not isinstance(source_pre, str)
            or type(public) is not bool
        ):
            msg = (
                "Expected VersionOptions, PublicRelease "
                "and PrereleaseVersionNoLeadingHyphen from NBGV"
            )
            raise ValueError(msg)
        _check_metadata(payload, metadata)
        height = _source_height(payload, options)
        if public:
            if prerelease != source_pre:
                msg = (
                    "SemVer2 prerelease differs from "
                    "PrereleaseVersionNoLeadingHyphen"
                )
                raise ValueError(msg)
        else:
            commit = _version_commit(
                prerelease, source_pre, options.get("GitCommitIdPrefix")
            )
            suffix = f".dev{height}"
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
    return str(
        Version(
            f"{epoch_prefix}{match['core']}{phase}{suffix}"
            + (f"+{local}" if local else "")
        )
    )


def _check_metadata(payload: GitVersion, metadata: str | None) -> None:
    parts = payload.get("BuildMetadata")
    if (
        not isinstance(parts, list)
        or not all(isinstance(part, str) and part for part in parts)
        or ".".join(parts) != (metadata or "")
    ):
        msg = "SemVer2 build metadata differs from the NBGV BuildMetadata array"
        raise ValueError(msg)


def project_semver2(  # noqa: PLR0913
    value: object,
    *,
    field: str,
    profile: PrereleaseProfile = PrereleaseProfile(),
    channel: Channel = "local",
    epoch: int = 0,
    payload: GitVersion | None = None,
) -> str:
    """Normalize a selected SemVer2-family value with optional source facts."""
    try:
        return _project(value, profile, channel, epoch, payload)
    except ValueError as exc:
        raise NbgvVersionNormalizationError(
            field=field,
            value=value,
            message=f"Field {field!r} produced {value!r}. {exc}",
        ) from exc
