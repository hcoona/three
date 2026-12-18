"""NBGV-001/002: exercise the installed CLI and plugin outside the tree."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

from repo.tests.worktrees import copy_working_files


def run(cwd: Path, *args: str | Path) -> str:
    """Run an explicit test operation and retain diagnostics on failure."""
    return subprocess.run(  # noqa: S603
        args,
        cwd=cwd,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    ).stdout


@pytest.mark.parametrize("origin", ["wheel", "sdist"])
def test_distribution(
    tmp_path: Path,
    git_worktree: Path,
    monkeypatch: pytest.MonkeyPatch,
    origin: str,
) -> None:
    """Install exactly one candidate and check a separate Hatch consumer."""
    root = Path(__file__).resolve().parents[3]
    dist = tmp_path / "dist"
    for key in list(os.environ):
        if key.startswith(("GITHUB_", "NBGV_")) or key == "PYTHONPATH":
            monkeypatch.delenv(key)

    # Use the locked host's Hatchling, not an unconstrained build environment.
    build = ("uv", "build", "--no-build-isolation", "--python", sys.executable)
    run(
        root,
        *build,
        "--no-sources",
        "--package",
        "nbgv-python",
        f"--{origin}",
        "--out-dir",
        dist,
    )
    if origin == "sdist":
        (source,) = dist.glob("*.tar.gz")
        run(tmp_path, *build, source, "--wheel", "--offline", "--out-dir", dist)
    (wheel,) = dist.glob("*.whl")
    with ZipFile(wheel) as archive:
        assert "nbgv_python/py.typed" in archive.namelist()

    venv = tmp_path / "installed"
    run(
        tmp_path, "uv", "venv", "--no-project", "--python", sys.executable, venv
    )
    windows = sys.platform == "win32"
    scripts = venv / ("Scripts" if windows else "bin")
    python = scripts / ("python.exe" if windows else "python")
    command = scripts / ("nbgv-python.exe" if windows else "nbgv-python")
    requirements = tmp_path / "runtime.txt"
    run(
        root,
        "uv",
        "export",
        "--locked",
        "--package",
        "nbgv-python",
        "--no-dev",
        "--no-emit-workspace",
        "--output-file",
        requirements,
    )
    install = ("uv", "pip", "install", "--python", python)
    run(tmp_path, *install, "--require-hashes", "-r", requirements)
    run(tmp_path, *install, "--offline", "--no-deps", wheel)

    copy_working_files(
        root,
        git_worktree,
        "global.json",
        "nuget.config",
        ".config/dotnet-tools.json",
    )
    (git_worktree / "version.json").write_text(
        '{"version":"1.2.3-beta.{height}",'
        '"publicReleaseRefSpec":["^refs/heads/main$"]}',
    )
    (git_worktree / "pyproject.toml").write_text(
        '[project]\nname="installed-consumer"\ndynamic=["version"]\n'
        '[tool.hatch.version]\nsource="nbgv"\n[tool.hatch.version.nbgv]\n'
        'version-field="SemVer2"\nchannel="public-index"\n',
    )
    run(git_worktree, "git", "add", ".")
    run(
        git_worktree,
        "git",
        "-c",
        "user.name=Consumer",
        "-c",
        "user.email=consumer@example.invalid",
        "commit",
        "-qm",
        "Fixture",
    )
    run(git_worktree, "dotnet", "tool", "restore")
    monkeypatch.setenv("NBGV_PYTHON_COMMAND", "dotnet tool run nbgv --")
    raw = run(git_worktree, command, "get-version", "--format", "json")
    assert json.loads(raw)["SemVer2"] == "1.2.3-beta.1"

    # Add the locked plugin host without reinstalling this package from source.
    monkeypatch.setenv("UV_PROJECT_ENVIRONMENT", str(venv))
    run(
        root,
        "uv",
        "sync",
        "--locked",
        "--package",
        "nbgv-python",
        "--only-group",
        "dev",
        "--no-install-project",
        "--inexact",
    )
    metadata = run(git_worktree, python, "-I", "-m", "hatchling", "metadata")
    assert json.loads(metadata)["version"] == "1.2.3b1"
