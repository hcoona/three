"""Probe Git observations used by the ENG-001 and ENG-002 checkout contract."""

import os
import subprocess
from pathlib import Path

import pytest


def listing(root: Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
        capture_output=True,
    )


def names(root: Path) -> set[bytes]:
    result = listing(root)
    result.check_returncode()
    assert not result.stderr
    assert not result.stdout or result.stdout.endswith(b"\0")
    return set(result.stdout.split(b"\0")) - {b""}


def test_index_and_working_files(git_worktree: Path) -> None:
    root = git_worktree
    caller = root / "Orders"
    caller.mkdir()
    (root / ".gitignore").write_text("ignored/\n", encoding="utf-8")
    tracked = caller / "package.json"
    tracked.write_text('{"type":"module"}', encoding="utf-8")
    missing = caller / "Deleted.csproj"
    missing.touch()
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    tracked.write_text('{"name":"orders"}', encoding="utf-8")
    missing.unlink()
    ignored = root / "ignored"
    ignored.mkdir()
    (ignored / "apm.yml").touch()
    (ignored / "package.json").touch()
    subprocess.run(["git", "add", "-f", "ignored/apm.yml"], cwd=root, check=True)
    client = root / "新 client"
    client.mkdir()
    (client / "package.json").touch()

    top = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=caller, text=True
    )
    assert Path(top.rstrip("\n")).samefile(root)
    assert names(caller) == {b"package.json", b"Deleted.csproj"}
    assert names(root) == {
        b".gitignore",
        b"Orders/package.json",
        b"Orders/Deleted.csproj",
        b"ignored/apm.yml",
        "新 client/package.json".encode(),
    }
    assert not missing.exists()
    staged = subprocess.check_output(["git", "show", ":Orders/package.json"], cwd=root)
    assert staged != tracked.read_bytes()


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission controls")
def test_incomplete_listing(git_worktree: Path) -> None:
    folder = git_worktree / "blocked"
    folder.mkdir()
    (folder / "package.json").touch()
    assert b"blocked/package.json" in names(git_worktree)
    folder.chmod(0)
    try:
        if os.access(folder, os.R_OK):
            pytest.skip("process can still read a mode-000 directory")
        result = listing(git_worktree)
        assert b"blocked/package.json" not in result.stdout.split(b"\0")
        assert result.returncode or b"blocked" in result.stderr
    finally:
        folder.chmod(0o700)


@pytest.mark.skipif(os.name == "nt", reason="POSIX filename and symlink controls")
def test_index_path_through_replaced_directory(
    git_worktree: Path, tmp_path: Path
) -> None:
    project = git_worktree / "Orders"
    project.mkdir()
    (project / "Orders.csproj").touch()
    subprocess.run(["git", "add", "Orders"], cwd=git_worktree, check=True)
    outside = tmp_path / "outside"
    project.rename(outside)
    project.symlink_to(outside, target_is_directory=True)
    (outside / "Extra.csproj").touch()
    (git_worktree / "line\nbreak.csproj").touch()

    listed = names(git_worktree)
    assert b"line\nbreak.csproj" in listed
    assert b"Orders/Orders.csproj" in listed
    assert b"Orders/Extra.csproj" not in listed
    assert project.is_symlink()
    assert not (project / "Orders.csproj").is_symlink()
