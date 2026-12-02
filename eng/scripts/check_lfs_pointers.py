"""Check Git LFS pointers in the index."""

from __future__ import annotations

import io
import os
import re
import subprocess
import sys
from itertools import batched

# Implements docs/engineering/workspaces.md#git-lfs.
# Git LFS pointers must be smaller than 1 KiB.
POINTER_CUTOFF = 1024
VERSION = b"version https://git-lfs.github.com/spec/v1"
OID = re.compile(rb"oid sha256:[0-9a-f]{64}")
SIZE = re.compile(rb"size ([1-9][0-9]{0,18})")
EXTENSION = re.compile(rb"ext-([0-9])-\w[^ \r\n]* sha256:[0-9a-f]{64}")
MAX_SIZE = (1 << 63) - 1
MIN_POINTER_LINES = 4  # Version, object ID, size, and trailing newline.


def _git(*args: str, data: bytes | None = None) -> bytes:
    return subprocess.run(
        ("git", "--no-replace-objects", *args),
        input=data,
        stdout=subprocess.PIPE,
        check=True,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
    ).stdout


def _lfs_entries() -> dict[bytes, bytes]:
    entries = {}
    for record in _git("ls-files", "--stage", "-z").split(b"\0")[:-1]:
        header, path = record.split(b"\t", 1)
        mode, oid, stage = header.split()
        if stage == b"0" and mode in {b"100644", b"100755"}:
            entries[path] = oid
    if not entries:
        return {}
    attrs = _git(
        "check-attr",
        "--cached",
        "--stdin",
        "-z",
        "filter",
        data=b"\0".join(entries) + b"\0",
    )
    return {
        path: entries[path]
        for path, _, value in batched(attrs.split(b"\0")[:-1], 3, strict=True)
        if value == b"lfs"
    }


def _is_pointer(content: bytes) -> bool:
    if not content:
        return True
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return False
    lines = content.split(b"\n")
    if len(lines) < MIN_POINTER_LINES or lines[0] != VERSION or lines[-1]:
        return False
    size = SIZE.fullmatch(lines[-2])
    if not OID.fullmatch(lines[-3]) or not size or int(size[1]) > MAX_SIZE:
        return False
    previous = b""
    # Match Git LFS's strict encoding, including unique, ascending priorities.
    for line in lines[1:-3]:
        extension = EXTENSION.fullmatch(line)
        if not extension or extension[1] <= previous:
            return False
        previous = extension[1]
    return True


def _valid_blobs(oids: set[bytes]) -> set[bytes]:
    if not oids:
        return set()
    metadata = _git("cat-file", "--batch-check", data=b"\n".join(oids) + b"\n")
    small = {}
    for record in metadata.splitlines():
        oid, kind, *details = record.split()
        if kind == b"blob":
            (size_text,) = details
            size = int(size_text)
            if size < POINTER_CUTOFF:
                small[oid] = size
    if not small:
        return set()
    # Only request content for immutable blob IDs that passed the size check.
    stream = io.BytesIO(
        _git("cat-file", "--batch", data=b"\n".join(small) + b"\n"),
    )
    valid = set()
    for oid, size in small.items():
        if stream.readline() != b"%s blob %d\n" % (oid, size):
            message = "Unexpected Git blob header."
            raise ValueError(message)
        content = stream.read(size)
        if stream.read(1) != b"\n":
            message = "Unexpected Git blob framing."
            raise ValueError(message)
        if _is_pointer(content):
            valid.add(oid)
    return valid


def main() -> int:
    """Report indexed LFS paths whose blobs cannot be verified as pointers."""
    try:
        entries = _lfs_entries()
        valid = _valid_blobs(set(entries.values()))
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        print(f"Git LFS pointer check failed: {error}", file=sys.stderr)
        return 1
    invalid = [path for path, oid in entries.items() if oid not in valid]
    for path in invalid:
        print(
            f"{os.fsdecode(path)!r}: indexed content is not a canonical "
            "Git LFS pointer",
            file=sys.stderr,
        )
    return int(bool(invalid))


if __name__ == "__main__":
    raise SystemExit(main())
