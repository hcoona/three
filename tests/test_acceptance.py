"""CI-001: a real owner needs its own route to an acceptance case."""

import subprocess
import sys
from pathlib import Path

import pytest

from scripts import acceptance
from tests.worktrees import copy_catalog_modules

ROOT = Path(__file__).resolve().parents[1]


def test_workspace_routes() -> None:
    subprocess.run(
        [sys.executable, "-m", "scripts", "check-acceptance"], cwd=ROOT, check=True
    )


def test_group_and_member_routes(git_worktree: Path) -> None:
    root = git_worktree
    copy_catalog_modules(root)
    (root / "repoCatalog.pkl").write_text(
        'amends "verification/catalog/Catalog.pkl"\n'
        'groups { ["Billing"] { components { ["Tax"] {\n'
        'primaryProject = "src/Tax.csproj"\n'
        'contracts { ["lib"] = "public"; ["app"] = "private" }\n'
        "} } } }\n",
        encoding="utf-8",
    )
    for name, kind in (
        (".", "repository"),
        ("Billing", "group"),
        ("Billing/Tax", "lib"),
    ):
        docs = root / name / "docs"
        (docs / "06-acceptance").mkdir(parents=True)
        (docs / "06-acceptance/rules.md").write_text("## PRICE-001\n")
        (docs / "README.md").write_text(
            f"- {kind}: [PRICE-001](06-acceptance/rules.md#price-001) — manual: compare quotes\n",
            encoding="utf-8",
        )
    with pytest.raises(ValueError, match="Tax.*missing 'app'"):
        acceptance.check(root)
    with (docs / "README.md").open("a", encoding="utf-8") as index:
        index.write(
            "- app: [CLI-001](06-acceptance/rules.md#cli-001) — [CLI](../tests/test_cli.py)\n"
        )
    with pytest.raises(ValueError, match="## CLI-001"):
        acceptance.check(root)
    (docs / "06-acceptance/rules.md").write_text("## PRICE-001\n## CLI-001\n")
    with pytest.raises(ValueError, match="test_cli.py"):
        acceptance.check(root)
    test = root / "Billing/Tax/tests/test_cli.py"
    test.parent.mkdir()
    test.touch()
    acceptance.check(root)
    (docs / "orphan.md").touch()
    with pytest.raises(ValueError, match="orphan.md"):
        acceptance.check(root)


@pytest.mark.parametrize(
    "fault", ["fenced", "fragment", "duplicate", "missing", "outside"]
)
def test_invalid_index(tmp_path: Path, fault: str) -> None:
    docs = tmp_path / "docs"
    (docs / "06-acceptance").mkdir(parents=True)
    record = docs / "06-acceptance/cases.md"
    record.write_text("## SAMPLE-001\n")
    line = "- app: [SAMPLE-001](06-acceptance/cases.md#sample-001) — manual: device required"
    index = docs / "README.md"
    if fault == "fenced":
        line = "~~~markdown\n" + line + "\n~~~"
    elif fault == "fragment":
        line = line.replace("#sample", "#other")
    elif fault == "duplicate":
        record.write_text("## SAMPLE-001\n## SAMPLE-001\n")
    elif fault == "outside":
        line = line.split("manual:")[0] + "[test](../../tests/test_foreign.py)"
    if fault != "missing":
        index.write_text(line + "\n", encoding="utf-8")
    files = {record.relative_to(tmp_path), index.relative_to(tmp_path)}
    assert list(acceptance.inspect(tmp_path, files, Path(), {"app"}))
