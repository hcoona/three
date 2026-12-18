"""ENG-006: distinguish nesting, membership, participation and direct ownership."""

import json
import subprocess
from itertools import product
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import copy_catalog_modules

ENG = Path(__file__).resolve().parents[1]
SUPPORT = "tests/Support.csproj"


def workspace(
    root: Path, grouped: int, nested: int, helper: int, public: int, partner: str
) -> None:
    root.mkdir()
    subprocess.run(["git", "init", "-q", root], check=True)
    copy_catalog_modules(root)
    team = "Area/Checkout"
    base = team if grouped else "Area"
    prefix = "" if grouped else "Area/"
    rules = "Orders/Rules" if nested else "Rules"
    audience = "public" if public else "private"
    entries = (
        f'["{prefix}Orders"] {{ primaryProject = "src/Orders.csproj"; '
        'contracts { ["app"] = "private" } }\n'
        f'["{prefix}{rules}"] {{ primaryProject = "src/Rules.csproj"\n'
        f'contracts {{ ["app"] = "private"; ["lib"] = "{audience}" }}\n'
        + (f'additionalProjects {{ "{SUPPORT}" }}\n' if helper else "")
        + "}\n"
    )
    group = (
        f'groups {{ ["{team}"] {{ components {{\n{entries}}}\n'
        f'projects {{ "{SUPPORT}" }} }} }}\n'
        if grouped
        else ""
    )
    (root / "repo/repoCatalog.pkl").write_text(
        'amends "verification/catalog/Catalog.pkl"\n'
        + group
        + 'components {\n["Independent"] { primaryProject = "Peer.csproj" }\n'
        + ("" if grouped else entries)
        + '}\njointContracts { ["Area/Settlement"] {\n'
        f'participants {{ "{partner}"; "Peer" }}\n'
        f'projects {{ "{SUPPORT}" }} }} }}\n'
    )
    files = [
        "Independent/Peer.csproj",
        f"{base}/Orders/src/Orders.csproj",
        f"{base}/{rules}/src/Rules.csproj",
        f"Area/Settlement/{SUPPORT}",
    ]
    if helper:
        files.append(f"{base}/{rules}/{SUPPORT}")
    if grouped:
        files.append(f"{team}/{SUPPORT}")
    for path in files:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text("<Project />")
    (root / "repo/tests").mkdir()
    (root / "Area/tests").mkdir()
    (root / "Area/AGENTS.md").touch()


@pytest.mark.tlc
def test_scope_tree(eng_assembly: Path, git_worktree: Path, tmp_path: Path) -> None:
    trace = tmp_path / "tree.txt"
    result = run_tlc(ENG, tmp_path, "ScopeTreeOracle", "ScopeTreeOracle", trace=trace)
    expect_states(result, 32)
    remaining = set(
        product(range(2), range(2), range(2), range(2), ("Orders", "Rules"))
    )

    for i, line in enumerate(trace.read_text().splitlines()):
        grouped, nested, helper, public, partner, *expected = json.loads(
            line.replace("<<", "[").replace(">>", "]")
        )
        remaining.remove((grouped, nested, helper, public, partner))
        root = git_worktree / str(i)
        workspace(root, grouped, nested, helper, public, partner)
        cli = ["dotnet", eng_assembly]
        report = json.loads(
            subprocess.check_output(
                [*cli, "verify", "catalog", "--include-scopes"], cwd=root
            )
        )
        assert report["status"] == "ok" and not report["diagnostics"]
        rows = {row["owner"]["root"]: row for row in report["scopes"]}
        assert len(rows) == len(report["scopes"]) == len(expected)

        for parts, kind, parent, group, primary, support, uses, refs in expected:
            path = "/".join(parts) or "."
            row = rows.pop(path)
            assert row["owner"]["kind"] == kind
            if parent == "-":
                assert "parentRoot" not in row
            else:
                assert row["parentRoot"] == ("/".join(parent) or "."), line
            assert row.get("directGroup") == ("/".join(group) or None), line
            assert row["owner"].get("participants") == (refs or None)
            assert row["owner"].get("primaryProject") == (primary or None)
            if kind == "component":
                assert row["contracts"] == dict(uses), line
            else:
                assert "contracts" not in row and "id" not in row["owner"]

            projects = {primary: True} if primary else {}
            if support:
                projects[SUPPORT] = False
            assert len(row["projects"]) == len(projects)
            for project in row["projects"]:
                assert project["primary"] is projects.pop(project["path"]), line
                if grouped and nested and helper and public and partner == "Rules":
                    file = (Path(path) / project["path"]).as_posix()
                    answer = subprocess.check_output([*cli, "context", file], cwd=root)
                    context = json.loads(answer)["context"]
                    assert context["owner"] == row["owner"]
                    assert context["project"] == project
                    assert ("Area/AGENTS.md" in context["guidance"]) == (
                        path != "Independent"
                    )
        assert not rows
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize("config", ["FlattenMembers", "CountDescendants"])
def test_tree_controls(config: str, tmp_path: Path) -> None:
    result = run_tlc(ENG, tmp_path, "ScopeTreeOracle", config)
    expect_invariant(result, "ExactRelations", initial=True)
