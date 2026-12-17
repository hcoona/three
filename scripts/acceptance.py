"""Check the documentation routes for each scope of the typed catalog."""

import json
import os
import re
import subprocess
from collections.abc import Iterator
from pathlib import Path

SECTIONS = {
    "00-human-input",
    "01-governance",
    "02-architecture",
    "03-requirements",
    "04-contracts",
    "05-design",
    "06-acceptance",
    "07-operations",
}
ENTRY = re.compile(
    r"- (\w+): \[([A-Z][A-Z0-9-]*-\d+)\]"
    r"\((06-acceptance/[\w.-]+\.md)#([\w-]+)\) — "
    r"(?:\[[^\]]+\]\(([^)]+)\)|manual: \S.*)"
)


def scopes(catalog: dict) -> Iterator[tuple[Path, set[str]]]:
    yield Path(), {"repository"}
    for name, item in catalog["components"].items():
        yield Path(name), set(item["contracts"]) or {"component"}
    for name, group in catalog["groups"].items():
        yield Path(name), {"group"}
        for child, item in group["components"].items():
            yield Path(name) / child, set(item["contracts"]) or {"component"}


def lines(file: Path) -> Iterator[str]:
    """Do not count example rows in fenced code blocks."""
    fence = ""
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        stripped = line.lstrip()
        if fence:
            if stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = ""
        elif block := re.match(r"~~~+|\x60{3,}", stripped):
            fence = block[0]
        else:
            yield line.rstrip()


def check(root: Path) -> None:
    exported = subprocess.check_output(
        [
            "pkl",
            "eval",
            "--no-project",
            "--root-dir",
            ".",
            "--allowed-modules",
            "pkl:,file:",
            "--allowed-resources",
            "^$",
            "verification/catalog/Export.pkl",
        ],
        cwd=root,
    )
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
    )
    files = {Path(os.fsdecode(raw)) for raw in names.split(b"\0") if raw}
    issues = []
    try:
        catalog = json.loads(exported)
        for owner, kinds in scopes(catalog):
            issues.extend(inspect(root, files, owner, kinds))
    except (json.JSONDecodeError, KeyError, AttributeError, TypeError) as error:
        raise ValueError("Invalid typed catalog export") from error
    if issues:
        raise ValueError("\n".join(issues))


def inspect(
    root: Path, files: set[Path], owner: Path, kinds: set[str]
) -> Iterator[str]:
    docs = owner / "docs"
    index = docs / "README.md"

    def present(path: Path) -> bool:
        file = root / path
        return path in files and file.resolve() == file and file.is_file()

    for path in sorted(files):
        if path.is_relative_to(docs) and path != index:
            parts = path.relative_to(docs).parts
            if len(parts) < 2 or parts[0] not in SECTIONS:
                yield f"{path}: use a standard documentation section"
    if not present(index):
        yield f"{index}: missing documentation index"
        return
    found: set[str] = set()
    identifiers: set[str] = set()
    for line in lines(root / index):
        if not (match := ENTRY.fullmatch(line)):
            continue
        kind, key, filename, fragment, target = match.groups()
        if kind not in kinds or key in identifiers:
            yield f"{index}: unexpected kind or repeated ID: {kind} {key}"
        found.add(kind)
        identifiers.add(key)
        record = docs / filename
        if (
            fragment != key.lower()
            or not present(record)
            or sum(row == f"## {key}" for row in lines(root / record)) != 1
        ):
            yield f"{index}: expected one '## {key}' in {record} and #{key.lower()}"
        if target:
            path = Path(os.path.normpath(docs / target))
            if (
                path.is_absolute()
                or ".." in path.parts
                or not any(
                    path.is_relative_to(scope / "tests")
                    for scope in (owner, *owner.parents)
                )
                or path.suffix
                not in {
                    ".py",
                    ".cs",
                    ".ts",
                    ".js",
                    ".mjs",
                    ".mts",
                    ".cts",
                    ".cjs",
                    ".tsx",
                    ".jsx",
                }
                or not present(path)
            ):
                yield f"{index}: {key} needs a test file, not {target}"
    for kind in sorted(kinds - found):
        yield f"{index}: missing '{kind}' acceptance route; see docs/02-architecture/documentation-layout.md#acceptance-index"
