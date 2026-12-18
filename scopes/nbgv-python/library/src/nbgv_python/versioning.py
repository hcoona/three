# SPDX-FileCopyrightText: 2025 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Utilities for normalizing NBGV versions to PEP 440."""

from __future__ import annotations

from packaging.version import Version

from .errors import NbgvVersionNormalizationError
from .projection import is_semver2_field, project_semver2


def normalize_version_field(value: object, *, field: str) -> str:
    """Normalize a string under the explicitly selected grammar."""
    if is_semver2_field(field):
        return project_semver2(value, field=field)
    if field != "pep440" or not isinstance(value, str):
        raise NbgvVersionNormalizationError(
            field=field,
            value=value,
            message=(
                "Choose field='SemVer2' for an NBGV string or "
                "field='pep440' for a Python version string."
            ),
        )
    try:
        return str(Version(value))
    except ValueError as exc:
        raise NbgvVersionNormalizationError(
            field=field,
            value=value,
            message=f"Invalid Python version {value!r}. {exc}",
        ) from exc


__all__ = ["normalize_version_field"]
