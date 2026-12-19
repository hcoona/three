"""ENG-009: compare real Git changes, impact and unfiltered discovery with TLC."""

import json
import shutil
import subprocess
from itertools import product
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT, install_tool
from scopes.eng.tests.test_trace import (
    CHILD,
    ENG,
    GROUP,
    JOINT,
    PARENT,
    PEER,
    workspace,
    write,
)

SPARE = "scopes/Spare"
ROOTS = [".", GROUP, PARENT, CHILD, JOINT, PEER, SPARE]
OLD = CHILD + "/prior.txt"
NEW = SPARE + "/untracked space é\nfile.txt"
INPUTS = {
    "shared": GROUP + "/shared/core.cs",
    "nested": CHILD + "/other.cs",
    "peer": PEER + "/other.cs",
    "joint": JOINT + "/scenario.txt",
    "config": "package.json",
    "extra": "repo/scripts/extra.py",
    "basis": PEER + "/second.md",
}


def git(root: Path, *args: str) -> str:
    return (
        subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=fixture",
                "-c",
                "user.email=review@example.invalid",
                *args,
            ],
            cwd=root,
        )
        .decode()
        .strip()
    )


def commit(root: Path) -> str:
    git(root, "add", ".")
    git(root, "commit", "-qm", "test: Set a Baseline")
    return git(root, "rev-parse", "HEAD")


def prepare(root: Path) -> str:
    workspace(root)
    shutil.copytree(root / PEER, root / SPARE)
    (root / SPARE / "Peer.csproj").rename(root / SPARE / "Spare.csproj")
    catalog = root / "repo/repoCatalog.pkl"
    write(
        catalog,
        catalog.read_text().replace(
            'components { ["scopes/Peer"]',
            'components { ["scopes/Spare"] { primaryProject = "Spare.csproj" }; ["scopes/Peer"]',
        ),
    )
    case = root / SPARE / "docs/06-acceptance/items.md"
    write(
        case,
        case.read_text().replace(
            "return the price.", "see [extra](../../../../repo/scripts/extra.py)."
        ),
    )
    for path in [OLD, *INPUTS.values()]:
        if not (root / path).exists():
            write(
                root / path, '{"type":"module"}\n' if path == "package.json" else "\n"
            )
    return commit(root)


def call(
    root: Path,
    eng: Path,
    *args: str,
    prior: bytes | None = None,
    status: str = "ok",
    installed=False,
):
    command = [eng] if installed else ["dotnet", eng]
    result = subprocess.run(
        [*command, *args, *(["--prior-stdin"] if prior is not None else [])],
        cwd=root,
        input=prior,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == int(status != "ok") and not result.stderr, result
    doc = json.loads(result.stdout)
    assert doc["status"] == status, doc.get("diagnostics")
    if status != "ok":
        assert set(doc) == {"status", "diagnostics"} and doc["diagnostics"]
    else:
        assert not doc["diagnostics"]
    return doc


def snapshot(root, eng):
    return json.dumps(call(root, eng, "impact", "--snapshot")).encode()


def roots(rows):
    return {s["owner"]["root"] for s in rows}


def selected(bits):
    return {k for k, bit in zip(ROOTS, bits, strict=True) if bit}


@pytest.mark.tlc
def test_impact_oracle(eng_assembly: Path, git_worktree: Path, tmp_path: Path) -> None:
    root = git_worktree
    base = prepare(root)
    data = snapshot(root, eng_assembly)
    output = tmp_path / "answers"
    result = run_tlc(
        ENG,
        tmp_path,
        "ImpactOracle",
        "ImpactOracle",
        participants=(ROOT / "repo",),
        trace=output,
    )
    expect_states(result, 33)
    expected = set(
        product(
            ["empty", "add", "delete", "move", *INPUTS], ["none", "valid", "broken"]
        )
    )
    for line in output.read_text().splitlines():
        edit, prior, visible, affected, guides, refs, work = json.loads(
            line.replace("<<", "[").replace(">>", "]")
        )
        expected.remove((edit, prior))
        git(root, "restore", "--worktree", ".")
        (root / NEW).unlink(missing_ok=True)
        wanted = set()
        if edit in ("delete", "move"):
            (root / OLD).unlink()
            wanted.add(("D", OLD))
        if edit in ("move", "add"):
            write(root / NEW, "\n")
            wanted.add(("?", NEW))
        if edit in INPUTS:
            path = INPUTS[edit]
            target = root / path
            write(target, target.read_text() + "\n")
            wanted.add(("M", path))
        answer = call(
            root,
            eng_assembly,
            "plan",
            "--base",
            "HEAD",
            prior={"none": None, "valid": data, "broken": data[:130]}[prior],
            status="ok" if visible else "incomplete",
        )
        if not visible:
            assert not any(affected + guides + refs + work)
            continue
        impact = answer["impact"]
        assert impact["subject"] == {
            "base": base,
            "checkout": base,
            "target": "worktree",
        }
        assert {(f["status"], f["path"]) for f in impact["changes"]} == wanted
        now = impact["current"]
        assert roots(now["scopes"]) == selected(affected), line
        assert roots(now["guides"]) == selected(guides), line
        assert {
            r["owner"] for r in now["requirements"] if "reference" in r["reasons"]
        } == selected(refs), line
        assert {r["declaration"]["owner"] for r in now["decisions"]} == selected(guides)
        assert all(r["id"] == "PRICE-001" for r in now["requirements"])
        assert all(r["declaration"]["id"] == "ADR-0001" for r in now["decisions"])
        assert roots(answer["trace"]["guides"]) == selected(work) == set(ROOTS)
        assert answer["plan"]["coverage"] == "full"
        assert len(answer["trace"]["requirements"]) == len(ROOTS)
        assert "native-dependencies" in impact["unknowns"]
        if edit == "shared":
            assert {"root": CHILD, "reason": "member", "from": GROUP} in now["reasons"]
            assert {"root": JOINT, "reason": "joint-contract", "from": CHILD} in now[
                "reasons"
            ]
            assert {"root": PEER, "reason": "participant", "from": JOINT} in now[
                "reasons"
            ]
        if edit == "extra":
            (hit,) = [row for row in now["requirements"] if row["owner"] == SPARE]
            assert hit["reasons"] == ["reference"] and hit["references"] == [
                INPUTS["extra"]
            ]
        if edit == "config":
            assert "non-owner-input" in impact["unknowns"]
            assert impact["changes"][0]["after"]["role"] == "configuration"
        if prior == "valid":
            assert "prior-inventory" not in impact["unknowns"]
            assert impact["comparison"] == {
                "added": [],
                "removed": [],
                "registrations": [],
            }
            if edit in ("move", "delete"):
                assert CHILD in roots(impact["prior"]["scopes"])
                assert (
                    next(f for f in impact["changes"] if f["path"] == OLD)["before"][
                        "owner"
                    ]
                    == CHILD
                )
        else:
            assert "prior-inventory" in impact["unknowns"]
            assert "comparison" not in impact and "prior" not in impact
            assert all("before" not in c for c in impact["changes"])
    assert not expected


@pytest.mark.tlc
@pytest.mark.parametrize("fault", ["SkipRelations", "OnlyAffected", "TrustPrior"])
def test_impact_fault(tmp_path: Path, fault: str) -> None:
    expect_invariant(
        run_tlc(ENG, tmp_path, "ImpactOracle", fault, participants=(ROOT / "repo",)),
        "ExactPlan",
        initial=True,
    )


def test_base_and_installation(eng_assembly: Path, git_worktree: Path, tmp_path: Path):
    root = git_worktree
    base = prepare(root)
    prior = snapshot(root, eng_assembly)
    tool = install_tool(
        ROOT, tmp_path / "installation", Path("scopes/eng/src/eng.csproj"), "eng"
    )
    git(root, "mv", OLD, SPARE + "/new file")
    caller = root / GROUP / "tests"
    args = ["plan", "--base", base]
    response = call(caller, eng_assembly, *args, prior=prior)
    assert response == call(caller, tool, *args, prior=prior, installed=True)
    focused = call(
        caller, tool, "impact", "--base", "HEAD", prior=prior, installed=True
    )
    assert set(focused) == {"status", "diagnostics", "impact"}
    assert focused["impact"] == response["impact"]
    assert [(r["status"], r["path"]) for r in focused["impact"]["changes"]] == [
        ("A", SPARE + "/new file"),
        ("D", OLD),
    ]
    call(root, eng_assembly, "impact", "--snapshot", status="failed")
    call(root, eng_assembly, "plan", "--base", "missing-revision", status="incomplete")
    damaged = json.loads(prior)
    del damaged["snapshot"]["data"]["files"][OLD]
    call(
        root,
        eng_assembly,
        *args,
        prior=json.dumps(damaged).encode(),
        status="incomplete",
    )
    commit(root)
    call(
        root, eng_assembly, "impact", "--base", "HEAD", prior=prior, status="incomplete"
    )
    git(root, "update-index", "--assume-unchanged", INPUTS["peer"])
    call(root, eng_assembly, *args, status="incomplete")
    git(root, "update-index", "--no-assume-unchanged", INPUTS["peer"])
    assert (
        call(root, eng_assembly, *args, prior=prior)["impact"]["changes"]
        == response["impact"]["changes"]
    )


def test_candidate(eng_assembly: Path, git_worktree: Path):
    root = git_worktree
    base = prepare(root)
    write(root / NEW, "hi\n")
    head = commit(root)
    tree = git(root, "rev-parse", "HEAD^{tree}")
    merge = git(root, "commit-tree", tree, "-p", base, "-p", head, "-m", "merge")
    git(root, "switch", "-q", "--detach", merge)
    args = [
        "plan",
        "--base",
        base,
        "--head",
        head,
        "--candidate",
        merge,
        "--attempt",
        "local sample",
    ]
    answer = call(root, eng_assembly, *args)
    assert answer["impact"]["subject"] == {
        "base": base,
        "head": head,
        "checkout": merge,
        "attempt": "local sample",
        "target": "commit",
    }
    assert answer["impact"]["changes"][0]["path"] == NEW
    for slot in (2, 4, 6, 8):
        bad = list(args)
        bad[slot] = {2: head, 4: base, 6: head, 8: " "}[slot]
        call(root, eng_assembly, *bad, status="failed")
    write(root / "repo/scripts/extra.py", "# another change\n")
    call(root, eng_assembly, *args, status="failed")


@pytest.mark.parametrize(
    "edit", ["move", "audience", "helper", "rename", "drop", "empty"]
)
def test_registration_changes(
    eng_assembly: Path, git_worktree: Path, edit: str
) -> None:
    root = git_worktree
    base = prepare(root)
    before = snapshot(root, eng_assembly)
    catalog = root / "repo/repoCatalog.pkl"
    entry = '["scopes/Spare"] { primaryProject = "Spare.csproj" };'
    replacement = entry
    assert entry in catalog.read_text()
    if edit == "move":
        git(root, "mv", SPARE, "scopes/Later")
        replacement = entry.replace(SPARE, "scopes/Later")
    elif edit == "rename":
        git(root, "mv", SPARE + "/Spare.csproj", SPARE + "/Next.csproj")
        replacement = entry.replace("Spare.csproj", "Next.csproj")
    elif edit == "helper":
        write(root / SPARE / "Helper.csproj", "<Project />")
        replacement = entry.replace(
            " };", '; additionalProjects { "Helper.csproj" } };'
        )
    elif edit == "audience":
        replacement = entry.replace(" };", '; contracts { ["lib"] = "public" } };')
        index = root / SPARE / "docs/README.md"
        write(index, index.read_text().replace("- component:", "- lib:"))
    elif edit == "drop":
        git(root, "rm", "-qr", SPARE)
        replacement = ""
    else:
        git(root, "rm", "-qr", "scopes")
        write(catalog, 'amends "verification/catalog/Catalog.pkl"\n')
    if edit != "empty":
        write(catalog, catalog.read_text().replace(entry, replacement))
    answer = call(root, eng_assembly, "impact", "--base", base, prior=before)
    comparison = answer["impact"]["comparison"]
    assert comparison["added"] == (["Next"] if edit == "rename" else [])
    assert comparison["removed"] == (
        ["Child", "Parent", "Peer", "Spare"]
        if edit == "empty"
        else ["Spare"]
        if edit in ("drop", "rename")
        else []
    )
    rows = comparison["registrations"]
    assert len(rows) == {"rename": 2, "empty": 6}.get(edit, 1)
    if edit in ("move", "helper", "audience"):
        (row,) = rows
        assert row["before"]["owner"]["id"] == row["after"]["owner"]["id"] == "Spare"
        assert row["before"] != row["after"]
    if edit == "helper":
        assert len(rows[0]["after"]["projects"]) == 2
    if edit == "audience":
        assert rows[0]["after"]["contracts"] == {"lib": "public"}
    if edit == "drop":
        assert rows[0]["before"]["owner"]["id"] == "Spare" and "after" not in rows[0]
    if edit == "empty":
        assert roots(answer["impact"]["current"]["scopes"]) == {"."}
    unknown = call(root, eng_assembly, "impact", "--base", base)["impact"]
    assert "comparison" not in unknown and "prior-inventory" in unknown["unknowns"]
    assert roots(unknown["current"]["scopes"]) == roots(
        call(root, eng_assembly, "verify", "layout")["scopes"]
    )


def test_unregistered_child_never_becomes_parent_impact(
    eng_assembly: Path, git_worktree: Path
):
    root = git_worktree
    prepare(root)
    prior = snapshot(root, eng_assembly)
    catalog = root / "repo/repoCatalog.pkl"
    write(
        catalog,
        catalog.read_text().replace(
            '["scopes/Parent/scopes/Child"] { primaryProject = "Child.csproj" }', ""
        ),
    )
    rejected = call(
        root, eng_assembly, "plan", "--base", "HEAD", prior=prior, status="failed"
    )
    assert "invalid-layout" in {r["code"] for r in rejected["diagnostics"]}


def test_staged_replacement_and_unrelated_failure(
    eng_assembly: Path, git_worktree: Path
):
    root = git_worktree
    prepare(root)
    git(root, "rm", "-q", "--cached", OLD)
    response = call(root, eng_assembly, "impact", "--base", "HEAD")
    assert {(c["path"], c["status"]) for c in response["impact"]["changes"]} == {
        (OLD, "?"),
        (OLD, "D"),
    }
    case = root / SPARE / "docs/06-acceptance/items.md"
    original = case.read_text()
    write(case, original.replace("scripts/extra.py)", 'scripts/extra.py "Related")'))
    focused = call(root, eng_assembly, "trace", "repo/scripts/extra.py")
    (linked,) = [
        item
        for item in focused["trace"]["requirements"]
        if item["declaration"]["owner"] == SPARE
    ]
    assert linked["references"] == ["repo/scripts/extra.py"] and linked["reasons"] == [
        "reference"
    ]
    for invalid in ("scripts/missing/../extra.py", "scripts/extra.py unsupported"):
        write(case, original.replace("scripts/extra.py", invalid))
        for action in ("plan", "impact"):
            rejected = call(
                root, eng_assembly, action, "--base", "HEAD", status="failed"
            )
            assert rejected["diagnostics"][0]["code"] == "invalid-trace"


def test_directory_observation_is_not_a_registration(
    git_worktree: Path, eng_assembly: Path
) -> None:
    root = git_worktree
    prepare(root)
    suite = root / GROUP / "tests"
    git(root, "rm", "-qr", GROUP + "/tests")
    base = commit(root)
    prior = snapshot(root, eng_assembly)
    suite.mkdir()
    doc = call(root, eng_assembly, "plan", "--base", base, prior=prior)
    assert doc["impact"]["changes"] == []
    owner = next(
        row
        for row in doc["trace"]["observations"]["scopes"]
        if row["owner"]["root"] == GROUP
    )
    assert owner["tests"] == GROUP + "/tests"
    assert doc["impact"]["comparison"]["registrations"] == []
    assert doc["impact"]["current"]["scopes"] == []


def test_non_git_registration_blocks_snapshot(
    git_worktree: Path, eng_assembly: Path
) -> None:
    root = git_worktree
    prepare(root)
    write(root / ".gitignore", "Helper.csproj\n")
    write(root / SPARE / "Helper.csproj", "<Project />")
    catalog = root / "repo/repoCatalog.pkl"
    write(
        catalog,
        catalog.read_text().replace(
            'primaryProject = "Spare.csproj"',
            'primaryProject = "Spare.csproj"; additionalProjects { "Helper.csproj" }',
        ),
    )
    commit(root)
    assert call(root, eng_assembly, "verify", "trace")["trace"]
    rejected = call(root, eng_assembly, "impact", "--snapshot", status="incomplete")
    assert "Helper.csproj" in rejected["diagnostics"][0]["message"]


def test_tree_path_is_not_a_commit(eng_assembly: Path, git_worktree: Path):
    root = git_worktree
    prepare(root)
    # In "<rev>:<path>", Git treats a trailing peel operator as filename text.
    write(root / "repo/scripts/prices^{commit}/sample.py", "pass\n")
    commit(root)
    assert git(root, "cat-file", "-t", "HEAD:repo/scripts/prices^{commit}") == "tree"
    call(
        root,
        eng_assembly,
        "impact",
        "--base",
        "HEAD:repo/scripts/prices",
        status="incomplete",
    )
