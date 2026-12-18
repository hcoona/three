"""ENG-007: compare layout decisions with the repository oracle."""

import json
import subprocess
from itertools import product
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import copy_catalog_modules

REPO = Path(__file__).resolve().parents[3] / "repo"
ROOTS = {
    "peer": "scopes/B",
    "group": "scopes/A/scopes/B",
    "nested": "scopes/A/scopes/B",
    "category": "scopes/libraries/B",
    "oldRoot": "B",
    "missing": "scopes/Unknown/scopes/B",
    "asset": "repo/B",
    "omittedSlot": "scopes/A/B",
    "wrongCase": "Scopes/B",
    "inTests": "scopes/A/tests/B",
}
EXTRAS = {
    "none": None,
    "repo": "repo/tests/case",
    "host": "README.md",
    "loose": "notes.txt",
    "unclaimed": "scopes/A/scopes/Other/data",
    "atSlot": "scopes/loose",
    "caseSlot": "scopes/A/Scopes/data",
    "data": "scopes/A/src/scopes/data",
    "ignoredHelper": None,
    "orphan": "scopes/Other/data",
}


def invoke(entry: Path, root: Path, *args: str) -> dict:
    result = subprocess.run(["dotnet", entry, *args], cwd=root, capture_output=True)
    assert not result.stderr, result.stderr
    reply = json.loads(result.stdout)
    assert result.returncode == int(reply["status"] != "ok")
    return reply


def put(root: Path, path: str, contents: str = "") -> None:
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(contents)


def sample(root: Path, layout: str) -> None:
    copy_catalog_modules(root)
    put(root, "scopes/A/note")
    put(root, ROOTS[layout] + "/B.csproj", "<Project />")
    if layout == "group":
        body = (
            'groups { ["scopes/A"] { components { ["scopes/B"] { '
            'primaryProject = "B.csproj" } } } }'
        )
    else:
        put(root, "scopes/A/A.csproj", "<Project />")
        body = (
            'components {\n["scopes/A"] { primaryProject = "A.csproj" }\n'
            f'["{ROOTS[layout]}"] {{ primaryProject = "B.csproj" }}\n}}'
        )
    put(
        root,
        "repo/repoCatalog.pkl",
        'amends "verification/catalog/Catalog.pkl"\n' + body,
    )


@pytest.mark.tlc
def test_layout_oracle(eng_assembly: Path, git_worktree: Path, tmp_path: Path) -> None:
    trace = tmp_path / "layout.txt"
    result = run_tlc(REPO, tmp_path, "LayoutOracle", "LayoutOracle", trace=trace)
    expect_states(result, 100)
    remaining = set(product(ROOTS, EXTRAS))
    for i, line in enumerate(trace.read_text().splitlines()):
        placement, extra, ok = json.loads("[" + line[2:-2] + "]")
        remaining.remove((placement, extra))
        root = git_worktree / str(i)
        root.mkdir()
        subprocess.run(["git", "init", "-q", root], check=True)
        sample(root, placement)
        if path := EXTRAS[extra]:
            put(root, path)
        if extra == "ignoredHelper":
            helper = ROOTS[placement] + "/scopes/Loose/Helper.csproj"
            put(root, helper, "<Project />")
            put(root, ".gitignore", "/" + helper + "\n")
            catalog = root / "repo/repoCatalog.pkl"
            catalog.write_text(
                catalog.read_text().replace(
                    'primaryProject = "B.csproj"',
                    'primaryProject = "B.csproj"; additionalProjects { "scopes/Loose/Helper.csproj" }',
                )
            )
        if i % 2:
            subprocess.run(["git", "add", "."], cwd=root, check=True)
        answer = invoke(eng_assembly, root, "verify", "layout")
        if ok:
            assert answer["status"] == "ok" and len(answer["scopes"]) == 3, line
        else:
            assert answer["status"] == "failed" and "scopes" not in answer, line
            assert "invalid-layout" in {d["code"] for d in answer["diagnostics"]}, line
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize(
    "config",
    ["TrustMappedPaths", "SkipLooseFiles", "SkipRegistered", "LiteralSlotOnly"],
)
def test_layout_controls(config: str, tmp_path: Path) -> None:
    result = run_tlc(REPO, tmp_path, "LayoutOracle", config)
    expect_invariant(result, "ExactLayout", initial=True)


def test_layout_is_not_a_catalog_alias(eng_assembly: Path, git_worktree: Path) -> None:
    root = git_worktree
    sample(root, "category")
    assert invoke(eng_assembly, root, "verify", "catalog")["status"] == "ok"
    rejected = invoke(eng_assembly, root, "verify", "layout")
    assert any(d["path"] == "scopes/libraries/B" for d in rejected["diagnostics"])
    put(root, "repo/repoCatalog.pkl", "invalid catalog")
    gap = invoke(eng_assembly, root, "verify", "layout")
    assert gap["status"] == "incomplete" and "scopes" not in gap


@pytest.mark.parametrize("ignored", [False, True])
def test_registered_helper_in_child_slot(
    eng_assembly: Path, git_worktree: Path, ignored: bool
) -> None:
    """An explicit project stays in scope even outside Git discovery."""
    root = git_worktree
    copy_catalog_modules(root)
    helper = "scopes/A/scopes/Loose/Helper.csproj"
    put(root, "scopes/A/A.csproj", "<Project />")
    put(root, helper, "<Project />")
    put(root, ".gitignore", "/" + helper + "\n" if ignored else "")
    put(
        root,
        "repo/repoCatalog.pkl",
        'amends "verification/catalog/Catalog.pkl"\n'
        'components { ["scopes/A"] { primaryProject = "A.csproj"; '
        'additionalProjects { "scopes/Loose/Helper.csproj" } } }\n',
    )
    listed = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=root
    )
    assert (helper.encode() not in listed.splitlines()) == ignored
    bad = invoke(eng_assembly, root, "verify", "layout")
    assert bad["status"] == "failed" and "scopes" not in bad
    assert [d["path"] for d in bad["diagnostics"] if d["code"] == "invalid-layout"] == [
        helper
    ]
    catalog = invoke(eng_assembly, root, "verify", "catalog", "--include-scopes")
    assert "scopes" not in catalog
    assert "misplaced-project" in {d["code"] for d in catalog["diagnostics"]}
    assert "context" not in invoke(eng_assembly, root, "context", helper)
    (root / helper).unlink()
    missing = invoke(eng_assembly, root, "verify", "layout")
    assert {"invalid-layout", "missing-path"} <= {
        d["code"] for d in missing["diagnostics"]
    }


def test_repository_suite_conflict(eng_assembly: Path, git_worktree: Path) -> None:
    root = git_worktree
    copy_catalog_modules(root)
    put(root, "repo/tests/README.md")
    put(root, "repo/tests/Extra/Hidden.csproj", "<Project />")
    put(
        root,
        "repo/repoCatalog.pkl",
        'amends "verification/catalog/Catalog.pkl"\n'
        'components { ["repo/tests/Extra"] { primaryProject = "Hidden.csproj" } }\n',
    )
    hidden = invoke(eng_assembly, root, "context", "repo/tests/Extra")
    assert "context" not in hidden and hidden["status"] == "failed"
    assert "root-conflict" in {d["code"] for d in hidden["diagnostics"]}
    parent = invoke(eng_assembly, root, "context", "repo/tests")
    assert parent["status"] == "incomplete" and "tests" not in parent["context"]
    assert parent["context"]["owner"]["kind"] == "repository"
    assert "scopes" not in invoke(eng_assembly, root, "verify", "layout")


def test_multiple_relationships(eng_assembly: Path, git_worktree: Path) -> None:
    root = git_worktree
    copy_catalog_modules(root)
    put(
        root,
        "repo/repoCatalog.pkl",
        'amends "verification/catalog/Catalog.pkl"\n'
        'groups { ["scopes/Shop"] { components {\n'
        '    ["scopes/Orders"] { primaryProject = "Orders.csproj" }\n'
        '    ["scopes/Orders/scopes/Rules"] { primaryProject = "Rules.csproj" }\n'
        "} } }\n"
        'jointContracts { ["scopes/Sale"] {\n'
        '    participants { "Rules"; "Orders" }\n'
        '    projects { "tests/Probe.csproj" }\n'
        "} }\n",
    )
    orders = "scopes/Shop/scopes/Orders"
    rules = orders + "/scopes/Rules"
    for path in (
        orders + "/Orders.csproj",
        rules + "/Rules.csproj",
        "scopes/Sale/tests/Probe.csproj",
    ):
        put(root, path, "<Project />")
    put(root, rules + "/tests/fixtures/scopes/data")
    put(root, "scopes/Sale/AGENTS.md")
    result = invoke(eng_assembly, root, "verify", "layout")
    rows = {row["owner"]["root"]: row for row in result["scopes"]}
    assert rows[rules]["parentRoot"] == orders
    assert rows[rules]["directGroup"] == "scopes/Shop"
    assert rows["scopes/Sale"]["owner"]["participants"] == ["Rules", "Orders"]
    assert rows[rules]["eligibleTests"] == [rules + "/tests"]
    assert rows["scopes/Sale"]["eligibleTests"] == ["scopes/Sale/tests"]
    assert not invoke(eng_assembly, root, "context", rules)["context"]["guidance"]


def test_explicit_repository_context(eng_assembly: Path, git_worktree: Path) -> None:
    root = git_worktree
    sample(root, "peer")
    put(root, "AGENTS.md")
    put(root, "repo/AGENTS.md")
    put(root, "repo/tests/README.md")
    put(root, "repo/tests/test_case.py")
    put(root, "repo/scripts/ci.py")
    put(root, "repo/scripts/AGENTS.md")
    put(root, "repo/docs/README.md")
    expected = {"kind": "repository", "root": "."}
    for path in (
        ".",
        "repo",
        "repo/tests",
        "repo/tests/test_case.py",
        "repo/docs/README.md",
    ):
        reply = invoke(eng_assembly, root, "context", path)
        assert reply["context"]["owner"] == expected
        assert reply["context"]["tests"] == "repo/tests"
    assert reply["context"]["guidance"] == ["AGENTS.md", "repo/AGENTS.md"]
    result = invoke(eng_assembly, root / "repo/tests", "context", "../scripts/ci.py")
    assert result["context"]["guidance"] == [
        "AGENTS.md",
        "repo/AGENTS.md",
        "repo/scripts/AGENTS.md",
    ]
    result = invoke(eng_assembly, root, "context", "repo/tests")
    assert result["context"]["guidance"][-1] == "repo/tests/README.md"
    for path in ("rogue.txt", "scopes/A/scopes/Loose/note", "repo/tests/Extra.csproj"):
        put(root, path, "<Project />")
        failed = invoke(eng_assembly, root, "context", path)
        assert failed["status"] == "failed" and "context" not in failed
    assert invoke(eng_assembly, root, "context", "scopes/A")["status"] == "ok"
    failed = invoke(eng_assembly, root, "verify", "layout")
    assert "unregistered-project" in {d["code"] for d in failed["diagnostics"]}
