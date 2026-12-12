# SPDX-FileCopyrightText: 2025 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Tests for version normalization."""

from __future__ import annotations

import pytest
from nbgv_python.errors import NbgvVersionNormalizationError
from nbgv_python.versioning import normalize_version_field


@pytest.mark.parametrize(
    ("value", "field", "expected"),
    [
        ("1.2.3", "SemVer2", "1.2.3"),
        ("1.2.3-alpha.1", " NPM-Package-Version ", "1.2.3a1"),
        ("1.2.3-dev.5", "semver2", "1.2.3.dev5"),
        ("0!1.2.0-1+LOCAL.007", "pep440", "1.2.0.post1+local.7"),
    ],
)
def test_normalize_version_field(value: str, field: str, expected: str) -> None:
    """Canonicalize the selected grammar."""
    assert normalize_version_field(value, field=field) == expected


@pytest.mark.parametrize(
    ("value", "field"),
    [
        ("1.2.3", "template"),
        ("1.2.3", "SimpleVersion"),
        ("1.2.3", "NuGetPackageVersion"),
        ("1.2.3-beta", "SemVer2"),
        ("1.2.3-gabcdef", "SemVer2"),
        ("1.2.3-preview.1", "SemVer2"),
        ("1.2.3-1", "SemVer2"),
        ("1.2.3-unknown.extra", "pep440"),
        (1, "pep440"),
    ],
)
def test_normalize_version_field_rejects_invalid(
    value: object, field: str
) -> None:
    """Reject guesses about an input format or payload."""
    with pytest.raises(NbgvVersionNormalizationError) as exc:
        normalize_version_field(value, field=field)
    assert exc.value.field == field
