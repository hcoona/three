import re
from pathlib import Path


def check(directory: Path) -> None:
    expected: dict[str, str] = {}
    for path in sorted(directory.glob("*.md")):
        if path.name in {"README.md", "0000-template.md"}:
            continue
        number = path.name[:4]
        prefix = f"# ADR-{number} — "
        header = path.read_text(encoding="utf-8").splitlines()
        fields = [line for line in header if line][:3]
        if (
            not re.fullmatch(r"[0-9]{4}-.+\.md", path.name)
            or number == "0000"
            or len(fields) != 3
            or not fields[0].startswith(prefix)
            or not fields[0].removeprefix(prefix).strip()
            or fields[1] != "## Status"
            or not fields[2].strip()
        ):
            raise ValueError(f"Check {path.name} against the ADR template.")
        if number in expected:
            raise ValueError(f"Duplicate repository ADR number {number}.")
        title = fields[0].removeprefix(prefix)
        expected[number] = f"| [ADR-{number}]({path.name}) | {title} | {fields[2]} |"

    index = (directory / "README.md").read_text(encoding="utf-8")
    rows = [line.rstrip() for line in index.splitlines() if line.startswith("| [ADR-")]
    if sorted(rows) != sorted(expected.values()):
        raise ValueError(
            "Update the repository ADR index to match the records.\n"
            + "\n".join(expected.values())
        )
