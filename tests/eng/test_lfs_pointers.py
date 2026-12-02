"""Exercise the LFS pointer guard against real Git indexes."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable

CHECKER = (
    Path(__file__).resolve().parents[2] / "eng/scripts/check_lfs_pointers.py"
)
VERSION = b"version https://git-lfs.github.com/spec/v1\n"
SHA = b"sha256:" + b"a" * 64
POINTER = VERSION + b"oid " + SHA + b"\nsize 1\n"
EXTENSION = b"ext-0-example.filter sha256:" + b"b" * 64 + b"\n"
EXTENDED = VERSION + EXTENSION + POINTER.removeprefix(VERSION)
LONGEST_POINTER = EXTENDED.replace(
    b"example.filter", b"example.filter" + b"x" * (1023 - len(EXTENDED))
)
RAW_CONTENT = b"raw binary content\x00"


@pytest.fixture
def repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., bytes]:
    """Initialize a repo with user and system Git attributes disabled."""
    monkeypatch.chdir(tmp_path)
    for key in os.environ.copy():
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_ATTR_NOSYSTEM", "1")

    executable = shutil.which("git")
    assert executable is not None

    def git(*args: str, data: bytes | None = None) -> bytes:
        return subprocess.run(  # noqa: S603
            (executable, *args), input=data, capture_output=True, check=True
        ).stdout

    git("init", "-q")
    git("config", "core.attributesFile", os.devnull)
    git("config", "user.name", "LFS Fixture")
    git("config", "user.email", "lfs-fixture@example.invalid")
    return git


def _stage(git: Callable[..., bytes], path: str, content: bytes) -> None:
    oid = git("hash-object", "-w", "--stdin", data=content).decode().strip()
    git("update-index", "--add", "--cacheinfo", "100644", oid, path)


def _check() -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        (sys.executable, str(CHECKER)),
        capture_output=True,
        text=True,
        check=False,
    )


def test_no_matching_assets_passes(repository: Callable[..., bytes]) -> None:
    """An LFS attribute declaration alone is healthy."""
    _stage(repository, ".gitattributes", b"*.zip filter=lfs\n")
    _stage(repository, "notes.txt", RAW_CONTENT)
    result = _check()
    assert result.returncode == 0, result.stderr


def test_first_raw_asset_fails_with_its_path(
    repository: Callable[..., bytes],
) -> None:
    """NUL-delimited index and attribute queries preserve unusual path names."""
    _stage(repository, ".gitattributes", b"*.zip filter=lfs\n")
    path = "-archive [old]\tline\n.zip"
    _stage(repository, path, RAW_CONTENT)

    result = _check()
    assert result.returncode == 1
    assert result.stderr == (
        f"{path!r}: indexed content is not a canonical Git LFS pointer\n"
    )


def test_staging_only_nested_attributes_reclassifies_tracked_content(
    repository: Callable[..., bytes],
) -> None:
    """Unchanged blobs follow the staged nested attribute rule."""
    _stage(repository, "nested/data.asset", RAW_CONTENT)
    repository(
        "update-ref",
        "HEAD",
        repository(
            "commit-tree",
            repository("write-tree").decode().strip(),
            "-m",
            "Raw asset",
        )
        .decode()
        .strip(),
    )
    assert _check().returncode == 0

    _stage(repository, "nested/.gitattributes", b"*.asset filter=lfs\n")
    Path("nested").mkdir()
    Path("nested/.gitattributes").write_text("*.asset -filter\n")
    assert repository("diff", "--cached", "--name-only").splitlines() == [
        b"nested/.gitattributes",
    ]
    result = _check()
    assert result.returncode == 1
    assert "'nested/data.asset'" in result.stderr


def test_pointer_and_empty_blob_pass_even_with_smudged_worktree(
    repository: Callable[..., bytes],
) -> None:
    """Use indexed content and honor nested opt-outs."""
    _stage(repository, ".gitattributes", b"*.zip filter=lfs\n")
    _stage(repository, "data.zip", POINTER)
    _stage(repository, "with-extension.zip", EXTENDED)
    _stage(repository, "max-pointer-size.zip", LONGEST_POINTER)
    _stage(repository, "empty.zip", b"")
    _stage(repository, "elsewhere/.gitattributes", b"*.zip -filter\n")
    _stage(repository, "elsewhere/not-lfs.zip", RAW_CONTENT)
    Path("data.zip").write_bytes(RAW_CONTENT)
    result = _check()
    assert result.returncode == 0, result.stderr


def test_alternate_index_is_used(
    repository: Callable[..., bytes], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A temporary relative index can hold the prospective commit."""
    _stage(repository, ".gitattributes", b"*.zip filter=lfs\n")
    _stage(repository, "data.zip", POINTER)
    assert _check().returncode == 0

    monkeypatch.setenv("GIT_INDEX_FILE", "alternate.index")
    _stage(repository, ".gitattributes", b"*.zip filter=lfs\n")
    _stage(repository, "data.zip", RAW_CONTENT)
    result = _check()
    assert result.returncode == 1
    assert "'data.zip'" in result.stderr


@pytest.mark.parametrize(
    "content",
    [
        POINTER.replace(b"size 1", b"size 0"),
        POINTER.replace(b"size 1", b"size 01"),
        POINTER.replace(b"size 1", b"size 9223372036854775808"),
        POINTER.replace(b"\n", b"\r\n"),
        POINTER.rstrip(b"\n"),
        EXTENDED.replace(EXTENSION, EXTENSION * 2),
        EXTENDED.replace(
            EXTENSION, EXTENSION.replace(b"ext-0", b"ext-2") + EXTENSION
        ),
        EXTENDED.replace(EXTENSION, EXTENSION.replace(b"ext-0", b"ext-10")),
        LONGEST_POINTER.replace(b"example.filter", b"example.xfilter"),
    ],
    ids=[
        "nonempty-zero",
        "leading-zero",
        "overflow",
        "crlf",
        "missing-newline",
        "duplicate-priority",
        "descending-priority",
        "multi-digit-priority",
        "at-cutoff",
    ],
)
def test_noncanonical_pointer_is_rejected(
    repository: Callable[..., bytes], content: bytes
) -> None:
    """Reject pointer-like content Git LFS would not write canonically."""
    _stage(repository, ".gitattributes", b"*.zip filter=lfs\n")
    _stage(repository, "data.zip", content)
    result = _check()
    assert result.returncode == 1
    assert "'data.zip'" in result.stderr
