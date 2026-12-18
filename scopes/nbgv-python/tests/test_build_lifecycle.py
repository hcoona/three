# SPDX-FileCopyrightText: 2026 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Exercise the installed hooks through Hatchling's ordinary builders."""

from __future__ import annotations

import tarfile
from typing import TYPE_CHECKING
from zipfile import ZipFile

import pytest
from hatchling.builders.sdist import SdistBuilder
from hatchling.builders.wheel import WheelBuilder
from nbgv_python.models import GitVersion
from nbgv_python.runner import NbgvRunner

if TYPE_CHECKING:
    from pathlib import Path

SOURCE_FILE = "src/demo/_version.py"
WHEEL_FILE = "demo/_version.py"
VERSION_FILE = b'__version__ = "1.2.3"\n'
MANIFEST = """
[build-system]
requires = ["hatchling", "nbgv-python"]
build-backend = "hatchling.build"
[project]
name = "demo"
dynamic = ["version"]
[tool.hatch.version]
source = "nbgv"
[tool.hatch.version.nbgv]
version-field = "SimpleVersion"
[tool.hatch.build.hooks.nbgv]
file = "src/demo/_version.py"
[tool.hatch.build.targets.wheel]
packages = ["src/demo"]
dev-mode-dirs = ["src"]
[tool.hatch.build.targets.sdist]
only-include = ["pyproject.toml", ".gitignore"]
"""


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Create a consumer with a file excluded by archive selection."""
    checkout = tmp_path / "checkout"
    package = checkout / "src/demo"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    (checkout / "pyproject.toml").write_text(MANIFEST)
    (checkout / ".gitignore").write_text(SOURCE_FILE + "\n")
    response = {
        "SimpleVersion": "1.2.3",
        "SemVer2": "1.2.3",
        "VersionFileFound": True,
        "PublicRelease": True,
        "BuildMetadata": [],
        "VersionHeight": 1,
        "VersionHeightOffset": 0,
        "VersionOptions": {"Version": {"VersionHeightPosition": 3}},
        "VersionMajor": 1,
        "VersionMinor": 2,
        "BuildNumber": 3,
        "PrereleaseVersionNoLeadingHyphen": "",
    }
    monkeypatch.setattr(
        "nbgv_python.hatch_plugin.NbgvRunner.get_version",
        lambda *_: GitVersion.from_payload(response),
    )
    return checkout


def test_metadata_and_builds_share_version(checkout: Path) -> None:
    """Build direct and from the archive, and install editable from source."""
    generated = checkout / SOURCE_FILE
    metadata = WheelBuilder(str(checkout)).metadata
    assert metadata.version == "1.2.3"
    assert not generated.exists()

    direct = next(WheelBuilder(str(checkout)).build())
    assert generated.read_bytes() == VERSION_FILE
    with ZipFile(direct) as wheel:
        assert wheel.namelist().count(WHEEL_FILE) == 1
        assert wheel.read(WHEEL_FILE) == VERSION_FILE
        identity = wheel.read("demo-1.2.3.dist-info/METADATA")

    sdist = next(SdistBuilder(str(checkout)).build())
    with tarfile.open(sdist) as archive:
        archive.extractall(checkout.parent, filter="data")
    unpacked = checkout.parent / "demo-1.2.3"
    assert (unpacked / SOURCE_FILE).read_bytes() == VERSION_FILE
    assert (unpacked / "PKG-INFO").read_bytes() == identity

    # The snapshot must work even when command selection would fail.
    with pytest.MonkeyPatch.context() as env:
        env.setenv("NBGV_PYTHON_COMMAND", '"')
        rebuilt = next(WheelBuilder(str(unpacked)).build())
        with ZipFile(rebuilt) as wheel:
            assert wheel.namelist().count(WHEEL_FILE) == 1
            assert wheel.read(WHEEL_FILE) == VERSION_FILE
            assert wheel.read("demo-1.2.3.dist-info/METADATA") == identity
        (unpacked / SOURCE_FILE).unlink()
        with pytest.raises(FileNotFoundError, match=r"_version\.py"):
            next(WheelBuilder(str(unpacked)).build())

    generated.write_text("previous")
    editable = next(WheelBuilder(str(checkout)).build(versions=["editable"]))
    assert generated.read_bytes() == VERSION_FILE
    with ZipFile(editable) as wheel:
        assert WHEEL_FILE not in wheel.namelist()


def test_editable_rejects_forced_copy(checkout: Path) -> None:
    """A conflicting forced inclusion must fail before altering the file."""
    manifest = checkout / "pyproject.toml"
    manifest.write_text(
        MANIFEST
        + """
[tool.hatch.build.targets.wheel.force-include]
"src/demo/_version.py" = "src/demo/_version.py"
"""
    )
    with pytest.raises(RuntimeError, match="conflicting force-include"):
        next(WheelBuilder(str(checkout)).build(versions=["editable"]))
    assert not (checkout / SOURCE_FILE).exists()


def test_wheel_rejects_forced_child_of_generated_file(checkout: Path) -> None:
    """A wheel cannot contain a generated file and a child at the same path."""
    (checkout / "other.txt").write_text("other file")
    (checkout / "pyproject.toml").write_text(
        MANIFEST
        + """
[tool.hatch.build.targets.wheel.force-include]
"other.txt" = "src/demo/_version.py/child"
"""
    )
    with pytest.raises(RuntimeError, match="conflicting force-include"):
        next(WheelBuilder(str(checkout)).build())
    assert not (checkout / SOURCE_FILE).exists()


def test_build_rejects_ambiguous_template_metadata_before_replacing_file(
    checkout: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A source error must prevent the hook from replacing the file."""
    get_version = NbgvRunner.get_version

    def conflicting(runner: NbgvRunner, project: Path) -> GitVersion:
        original = get_version(runner, project)
        return GitVersion.from_payload(
            original.raw | {"Version": "1.2.3.1", "version": "wrong"}
        )

    monkeypatch.setattr(NbgvRunner, "get_version", conflicting)
    generated = checkout / SOURCE_FILE
    generated.write_bytes(b"previous\n")
    with pytest.raises(RuntimeError, match="Ambiguous NBGV metadata alias"):
        next(WheelBuilder(str(checkout)).build())
    assert generated.read_bytes() == b"previous\n"
