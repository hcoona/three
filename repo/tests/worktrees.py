"""Shared fixtures for tests that need their own Git worktree."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def eng_assembly(
    pytestconfig: pytest.Config, tmp_path_factory: pytest.TempPathFactory
) -> Path:
    """Use the job's selection, or build once for a standalone pytest session."""
    from repo.scripts import ci

    if pytestconfig.pluginmanager.hasplugin("repo.tests.ci_pytest"):
        return ci.worker_eng(Path(os.environ["CI_ENG_LOG"]))
    return ci.build_eng(ROOT, tmp_path_factory.mktemp("direct build"))


@pytest.fixture
def git_worktree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    root = tmp_path / "working copy"
    subprocess.run(["git", "init", "-q", "-b", "main", root], check=True)
    return root


def copy_catalog_modules(root: Path) -> None:
    directory = Path("repo/verification/catalog")
    (root / directory).mkdir(parents=True)
    for name in ("Catalog.pkl", "Export.pkl"):
        shutil.copyfile(ROOT / directory / name, root / directory / name)


def copy_working_files(root: Path, destination: Path, *paths: str) -> None:
    """Keep shared build files, nested sources and local additions together."""
    listing = subprocess.check_output(
        [
            "git",
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            *(paths or (".",)),
            ":(exclude,glob)**/docs/00-human-input/**",
        ],
        cwd=root,
    )
    for raw in set(listing.split(b"\0")) - {b""}:
        relative = Path(os.fsdecode(raw))
        source = root / relative
        if source.is_symlink() or source.is_file():
            target = destination / relative
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(source, target, follow_symlinks=False)


@pytest.fixture
def apm_workspace(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    monkeypatch.setenv("APM_HOME", str(tmp_path / "apm-home"))
    copy_working_files(ROOT, git_worktree)
    subprocess.run(["apm", "install", "--frozen"], cwd=git_worktree, check=True)
    return git_worktree
