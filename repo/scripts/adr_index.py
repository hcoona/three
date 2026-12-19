"""DEV-002: keep an accepted decision connected to its rule and acceptance case."""

import re
from pathlib import Path

from . import acceptance

STATUSES = {"Proposed", "Accepted", "Rejected", "Deprecated", "Superseded"}
LINK = re.compile(r"\[([^]\n]+)\]\(([^#\s)]+\.md)#([a-z0-9-]+)\)")


def check(root: Path) -> None:
    declarations(root, *acceptance.inventory(root))


def declarations(
    root: Path,
    owners: list[tuple[Path, set[str]]],
    files: set[Path],
    *,
    observe: bool = False,
) -> list[dict[str, str]]:
    indices = {acceptance.assets(owner) / "docs": owner for owner, _ in owners}
    directories = {file.parent for file in files if file.suffix == ".md"}
    records = []
    for scope, owner in sorted(indices.items()):
        directory = scope / "02-architecture/adr"
        if scope == Path("repo/docs") or directory in directories:
            rows = check_index(root, directory, files, set(indices), observe=observe)
            records.extend({"owner": owner.as_posix(), **row} for row in rows)
    return records


def check_index(
    root: Path,
    directory: Path,
    files: set[Path],
    docs: set[Path],
    *,
    observe: bool = False,
) -> list[dict[str, str]]:
    declarations = []
    index = directory / "README.md"
    if not acceptance.present(root, files, index):
        raise ValueError(f"Missing ADR index: {index}")
    rows = [
        line for line in acceptance.lines(root / index) if line.startswith("| [ADR-")
    ]
    records = [
        path
        for path in sorted((root / directory).glob("*.md"))
        if path.name not in {"README.md", "0000-template.md"}
    ]
    numbers: set[str] = set()
    for path in records:
        if path.name[:4] in numbers:
            raise ValueError(f"Duplicate ADR number {path.name[:4]} in {directory}.")
        numbers.add(path.name[:4])

    for path in records:
        number = path.name[:4]
        prefix = f"# ADR-{number} — "
        if not acceptance.present(root, files, directory / path.name):
            raise ValueError(f"Unavailable ADR: {path}")
        body = list(acceptance.lines(path))
        fields = [line for line in body if line][:3]
        if (
            not re.fullmatch(r"[0-9]{4}-.+\.md", path.name)
            or number == "0000"
            or len(fields) != 3
            or not fields[0].startswith(prefix)
            or not fields[0].removeprefix(prefix).strip()
            or fields[1] != "## Status"
            or fields[2] not in STATUSES
        ):
            raise ValueError(f"Check {path.name} against the ADR template.")
        title = fields[0].removeprefix(prefix)
        expected = f"| [ADR-{number}]({path.name}) | {title} | {fields[2]} |"
        matches = [row for row in rows if row.startswith(expected)]
        if len(matches) != 1:
            raise ValueError(
                f"Update ADR index {index}: expected one row for {expected}"
            )
        row = matches[0]
        rows.remove(row)
        links = row.removeprefix(expected)
        declaration = {
            "id": f"ADR-{number}",
            "title": title,
            "status": fields[2],
            "record": (directory / path.name).as_posix(),
        }
        declarations.append(declaration)
        if fields[2] != "Accepted":
            if links not in {"", " — | — |"}:
                raise ValueError(
                    f"{index}: inactive ADR-{number} has active constraints"
                )
            continue

        sections = re.split(r"^## ", "\n".join(body), flags=re.MULTILINE)
        confirmation = [
            s.partition("\n")[2] for s in sections if s.startswith("Confirmation\n")
        ]
        if len(confirmation) != 1 or not confirmation[0].strip():
            raise ValueError(
                f"{directory / path.name}: expected one nonempty Confirmation"
            )
        declaration.update(
            check_links(root, index, number, links, files, docs, observe=observe)
        )
    if rows:
        raise ValueError(f"Unmatched ADR index entries in {index}: {rows}")
    return declarations


def check_links(
    root: Path,
    index: Path,
    number: str,
    links: str,
    files: set[Path],
    docs: set[Path],
    *,
    observe: bool,
) -> dict[str, str]:
    facts = {}
    cells = links.split(" |")
    if len(cells) != 3 or cells[-1]:
        raise ValueError(f"{index}: ADR-{number} needs a current rule and harness")
    for field, cell in zip(("rule", "harness"), cells[:2], strict=True):
        match = LINK.fullmatch(cell.strip())
        if not match or not match[1].strip():
            raise ValueError(f"{index}: ADR-{number} needs a {field} link")
        label, target, anchor = match.groups()
        try:
            file = acceptance.local(root, index.parent, target)
        except ValueError as error:
            raise ValueError(
                f"{index}: ADR-{number} invalid {field}: {error}"
            ) from error
        if not acceptance.present(root, files, file):
            raise ValueError(f"{index}: ADR-{number} missing {field}: {file}")
        if field == "rule":
            valid = acceptance.has_heading(root / file, anchor)
        else:
            valid = (
                re.fullmatch(r"(Test|Review): \S.*", label)
                and file.parent.name == "06-acceptance"
                and file.parent.parent in docs
                and any(
                    key.lower() == anchor for key, _ in acceptance.sections(root / file)
                )
            )
        if not valid:
            raise ValueError(f"{index}: ADR-{number} invalid {field}: {cell.strip()}")
        facts[field] = f"{file.as_posix()}#{anchor}"
        if field == "rule":
            facts["label"] = label
        else:
            facts["mode"], facts["example"] = label.split(": ", 1)
        if not observe and field == "harness" and label.startswith("Test:"):
            # A model may cover part of a manual obligation. It is not a
            # substitute for the named implementation check in its own scope.
            owner_docs = file.parent.parent
            routes = owner_docs / "README.md"
            if not acceptance.present(root, files, routes) or not any(
                link[2].lower() == anchor
                and link[3] == file.relative_to(owner_docs).as_posix()
                and link[4] == anchor
                and link[5]
                for line in acceptance.lines(root / routes)
                if (link := acceptance.ENTRY.fullmatch(line))
            ):
                raise ValueError(
                    f"{index}: ADR-{number} test needs an automated route, not a missing or manual one: {target}#{anchor}"
                )
    return facts
