"""Build the sample with the shipped Hatch hook and a real Git version."""

import subprocess
from pathlib import Path
from zipfile import ZipFile

import pytest
from hatchling.builders.wheel import WheelBuilder
from packaging.utils import parse_wheel_filename

from repo.tests.worktrees import copy_working_files

ROOT = Path(__file__).resolve().parents[3]
SAMPLE = Path("scopes/nbgv-python/samples/nbgv-hatch-demo")


def test_versioned_sample(
    git_worktree: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Compare a fresh sample wheel with the committed version recipe."""
    copy_working_files(
        ROOT,
        git_worktree,
        "global.json",
        "nuget.config",
        ".config/dotnet-tools.json",
        "version.json",
        SAMPLE.as_posix(),
    )
    monkeypatch.chdir(git_worktree)
    for args in (
        ["config", "user.name", "Sample"],
        ["config", "user.email", "sample@example.invalid"],
        ["add", "."],
        ["commit", "-qm", "test: Commit the Sample Version"],
    ):
        subprocess.run(["git", *args], check=True)  # noqa: S603, S607
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"],  # noqa: S607
        text=True,
    ).strip()
    subprocess.run(["dotnet", "tool", "restore"], check=True)  # noqa: S607
    monkeypatch.setenv("NBGV_PYTHON_COMMAND", "dotnet tool run nbgv --")
    wheel = Path(next(WheelBuilder(str(git_worktree / SAMPLE)).build()))
    _, version, _, _ = parse_wheel_filename(wheel.name)
    assert version.release == (1, 2, 3)
    assert version.pre is not None
    assert version.pre[0] == "a"
    with ZipFile(wheel) as archive:
        module = archive.read("nbgv_hatch_demo/_version.py").decode()
    assert f'GIT_COMMIT = "{head}"' in module
    assert f'PEP440_VERSION = "{version}"' in module
