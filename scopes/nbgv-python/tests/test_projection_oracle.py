# SPDX-FileCopyrightText: 2026 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""TLC comparison for standalone SemVer2 normalization."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from nbgv_python.errors import NbgvVersionNormalizationError
from nbgv_python.versioning import normalize_version_field
from packaging.version import Version

from repo.tests.tlc import expect_states, run_tlc

_PACKAGE = Path(__file__).resolve().parents[1]


def _projection_assumption(tokens: tuple[str | int, ...]) -> str:
    value = "1.2.3"
    if tokens:
        value += "-" + ".".join(map(str, tokens))
    terms = ", ".join(
        f"IntV({token})" if isinstance(token, int) else f'StrV("{token}")'
        for token in tokens
    )
    expected = f"PublicResult(Standard, <<{terms}>>)"
    try:
        normalized = normalize_version_field(value, field="SemVer2")
    except NbgvVersionNormalizationError:
        return f"ASSUME ~{expected}.ok"

    version = Version(normalized)
    assert normalized == version.public  # Canonical, with no local metadata.
    release = ", ".join(map(str, version.release))
    pre = "NoPre"
    if version.pre is not None:
        tag, number = version.pre
        pre = f'SomePre("{tag}", {number})'
    post = version.post if version.post is not None else -1
    dev = version.dev if version.dev is not None else -1
    return (
        f"ASSUME {expected} = [FinalPep440({version.epoch}, <<{release}>>) "
        f"EXCEPT !.pre = {pre}, !.post = {post}, !.dev = {dev}]"
    )


@pytest.mark.tlc
def test_default_projection_agrees_with_tlc(tmp_path: Path) -> None:
    """Compare observed results while retaining the model's positive laws."""
    cases: list[tuple[str | int, ...]] = [
        (),
        ("alpha", 0),
        ("beta", 1),
        ("rc", 10),
        ("dev", 0),
        ("dev", 2),
        ("alpha",),
        ("preview", 1),
        ("post", 1),
        ("beta", "beta"),
        ("beta", 1, 0),
        ("beta", 1, "dev", 2),
        (1,),
    ]
    checks = "\n".join(_projection_assumption(tokens) for tokens in cases)
    specs = tmp_path / "specs"
    inputs = tmp_path / "verification"
    specs.mkdir()
    inputs.mkdir()
    for name in ("NbgvPep440Rules.tla", "VersionProjectionV3.tla"):
        shutil.copyfile(_PACKAGE / "specs" / name, specs / name)
    config = "VersionProjectionV3.cfg"
    shutil.copyfile(_PACKAGE / "verification" / config, inputs / config)
    (specs / "ProjectionOracle.tla").write_text(
        "---- MODULE ProjectionOracle ----\nEXTENDS VersionProjectionV3\n"
        f"{checks}\n====\n",
        encoding="utf-8",
    )
    result = run_tlc(
        tmp_path,
        tmp_path,
        "ProjectionOracle",
        "VersionProjectionV3",
        timeout=90,
        fingerprint=0,
    )
    expect_states(result, 3216)
