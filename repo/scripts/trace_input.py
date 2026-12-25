"""Private declaration transport for eng. Never discovers owners or runs a check."""

import json
import os
import sys
from pathlib import Path

from . import acceptance, adr_index


def path(value: object) -> Path:
    if not isinstance(value, str) or not value or "\0" in value:
        raise ValueError("Expected a nonempty checkout path.")
    result = Path(value)
    if (
        result.anchor
        or ".." in result.parts
        or result.as_posix() != value
        or (os.name == "nt" and ":" in value)
    ):
        raise ValueError(f"Invalid checkout path: {value!r}")
    return result


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate field.")
    return result


def inputs(message: object) -> tuple[list[tuple[Path, set[str]]], set[Path]]:
    if not isinstance(message, dict) or message.keys() != {"owners", "files"}:
        raise ValueError("Expected a document inventory from eng.")
    if not isinstance(message["files"], list) or not isinstance(
        message["owners"], list
    ):
        raise ValueError("Expected lists of files and scopes.")
    files = {path(name) for name in message["files"]}
    if len(files) != len(message["files"]) or Path() in files:
        raise ValueError("Invalid file inventory.")
    owners: dict[Path, set[str]] = {}
    for row in message["owners"]:
        if not isinstance(row, dict) or row.keys() != {"root", "kinds"}:
            raise ValueError("Invalid scope observation.")
        owner = path(row["root"])
        kinds = row["kinds"]
        if (
            owner in owners
            or not isinstance(kinds, list)
            or not kinds
            or not all(isinstance(k, str) and k for k in kinds)
            or len(kinds) != len(set(kinds))
            or ("repository" in kinds) != (owner == Path())
        ):
            raise ValueError(f"Invalid scope observation: {owner}")
        owners[owner] = set(kinds)
    if owners.get(Path()) != {"repository"}:
        raise ValueError("Expected a repository scope.")
    return list(owners.items()), files


def observe(root: Path) -> None:
    if sys.version_info[:2] != (3, 15):
        raise ValueError("The trace adapter requires Python 3.15.")
    try:
        request = json.load(sys.stdin.buffer, object_pairs_hook=unique)
    except (ValueError, RecursionError) as error:
        raise ValueError(f"Invalid trace request: {error}") from error
    owners, files = inputs(request)
    issues: list[str] = []
    documents = []
    index = acceptance.document_index(owners, files)
    for owner, kinds in owners:
        headings: dict[str, dict[str, str]] = {}
        sources: dict[str, list[str]] = {}
        routes: list[dict[str, str]] = []
        issues.extend(
            acceptance.inspect(
                root,
                files,
                owner,
                kinds,
                routes,
                observe=True,
                documents=index,
                headings=headings,
                sources=sources,
            )
        )
        documents.append(
            {
                "owner": owner.as_posix(),
                **headings,
                "routes": routes,
                "bases": sources,
                "references": {r["id"]: acceptance.refinement_files(r) for r in routes},
            }
        )
    try:
        records = adr_index.declarations(root, owners, files, observe=True)
    except ValueError as error:
        issues.append(str(error))
        records = []
    print(
        json.dumps(
            {
                "problems": issues,
                "documents": [] if issues else documents,
                "records": [] if issues else records,
            }
        )
    )
