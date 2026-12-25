"""ENG-008: compare full decisions and reverse references with the scope model."""

import json
import os
import shutil
import subprocess
import sys
from itertools import product
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import (
    ROOT,
    copy_catalog_modules,
    copy_working_files,
    install_tool,
)

ENG = ROOT / "scopes/eng"
GROUP = "scopes/Team"
PARENT = GROUP + "/scopes/Parent"
CHILD = PARENT + "/scopes/Child"
PEER = "scopes/Peer"
JOINT = "scopes/Joint"
ROOTS = [".", GROUP, PARENT, CHILD, PEER, JOINT]
SUITES = {
    "repo": ".",
    "group": GROUP,
    "parent": PARENT,
    "self": CHILD,
    "peer": PEER,
    "joint": JOINT,
}
FOCUS = {
    "child": CHILD + "/price.py",
    "joint": JOINT + "/price.py",
    "shared": GROUP + "/tests/test_quote.py",
    "basis": PEER + "/second.md",
}
QUERY = ("verify", "trace")


def assets(owner: str) -> str:
    return "repo" if owner == "." else owner


def write(file: Path, value: str) -> None:
    file.parent.mkdir(exist_ok=True, parents=True)
    file.write_text(value, encoding="utf-8")


def link(folder: Path, file: Path) -> str:
    return Path(os.path.relpath(file, folder)).as_posix()


def decision(
    root: Path, owner: str, target: str, mode: str, proposed: bool = False
) -> None:
    adr = root / assets(owner) / "docs/02-architecture/adr"
    cases = root / assets(target) / "docs/06-acceptance/items.md"
    rule = "0002-future.md#decision" if proposed else "../rule.md#prices"
    write(
        adr / "README.md",
        "| [ADR-0001](0001-prices.md) | Prices | Accepted | "
        f"[Apply]({rule}) | [{mode}: check quotes]({link(adr, cases)}#price-001) |\n"
        "| [ADR-0002](0002-future.md) | Future | Proposed | — | — |\n",
    )
    write(
        adr / "0001-prices.md",
        "# ADR-0001 — Prices\n\n## Status\n\nAccepted\n\n## Confirmation\n\nCheck price.\n",
    )
    write(
        adr / "0002-future.md",
        "# ADR-0002 — Future\n\n## Status\n\nProposed\n\n## Decision\n\nNot adopted.\n",
    )


def index(root: Path, owner: str, lender: str | None) -> None:
    docs = root / assets(owner) / "docs"
    kind = {".": "repository", GROUP: "group", JOINT: "joint-contract"}.get(
        owner, "component"
    )
    check = "manual: compare quotes"
    if lender:
        path = root / assets(lender) / "tests/test_quote.py"
        check = f"[test_quote]({link(docs, path)})"
    write(
        docs / "README.md",
        f"- {kind}: [PRICE-001](06-acceptance/items.md#price-001) — {check}\n",
    )


def workspace(root: Path) -> None:
    copy_catalog_modules(root)
    copy_working_files(ROOT, root, "repo/scripts")
    write(
        root / "repo/repoCatalog.pkl",
        """amends "verification/catalog/Catalog.pkl"
groups {
  ["scopes/Team"] { components {
    ["scopes/Parent"] { primaryProject = "Parent.csproj" }
    ["scopes/Parent/scopes/Child"] { primaryProject = "Child.csproj" }
  } }
}
components { ["scopes/Peer"] { primaryProject = "Peer.csproj" } }
jointContracts { ["scopes/Joint"] { participants { "Child"; "Peer" } } }
""",
    )
    for part in (PARENT, CHILD, PEER):
        write(root / part / (Path(part).name + ".csproj"), "<Project />")
    write(root / "AGENTS.md", "# Root\n")
    write(root / FOCUS["basis"], "## Shared\nSecondary basis.\n")
    for owner in ROOTS:
        base = root / assets(owner)
        write(base / "AGENTS.md", "# Instructions\n")
        write(base / "tests/README.md", "# Suite\n")
        write(
            base / "tests/test_quote.py",
            "raise RuntimeError('never import')\nasync def test_quote(): pass\n",
        )
        implementation = base / ("scripts/price.py" if owner == "." else "price.py")
        write(implementation, "def price(): pass\n")
        docs = base / "docs"
        write(docs / "02-architecture/rule.md", "## Prices\nCharge once.\n")
        other = link(docs / "03-requirements", root / FOCUS["basis"])
        extra = f" and [also]({other}#shared)" if owner == CHILD else ""
        write(
            docs / "03-requirements/items.md",
            f"Basis: [Rule](../02-architecture/rule.md#prices){extra}\n## PRICE-001\nReturn the price.\n",
        )
        code = root / GROUP / "price.py" if owner == CHILD else implementation
        write(
            docs / "06-acceptance/items.md",
            "## PRICE-001\nReturn the price.\n"
            "Refines [PRICE-001](../03-requirements/items.md#price-001) "
            f"via [price]({link(docs / '06-acceptance', code)}): return the price.\n"
            "Predicate: value equality; no shared state.\n",
        )
        index(root, owner, owner if owner in (CHILD, PEER) else None)
        decision(root, owner, owner, "Review")


def run(cwd: Path, command: list, *args: str, status: str = "ok", env=None):
    result = subprocess.run(
        [*command, *args], cwd=cwd, env=env, capture_output=True, timeout=30
    )
    assert result.returncode == int(status != "ok"), result
    assert not result.stderr, result.stderr
    doc = json.loads(result.stdout)
    assert doc["status"] == status, doc
    if status != "ok":
        assert doc["diagnostics"] and "trace" not in doc and "scopes" not in doc
    return doc


def selected(bits: list[int]) -> list[str]:
    return [owner for owner, yes in zip(ROOTS, bits, strict=True) if yes]


@pytest.mark.tlc
def test_trace_oracle(eng_assembly: Path, git_worktree: Path, tmp_path: Path) -> None:
    path = tmp_path / "traces"
    expect_states(run_tlc(ENG, tmp_path, "TraceOracle", "TraceOracle", trace=path), 160)
    remaining = set(
        product(
            [*SUITES, "manual", "participant"],
            ["test", "review", "cross", "proposal"],
            ["full", *FOCUS],
        )
    )
    workspace(git_worktree)
    command = ["dotnet", eng_assembly]
    valid = 0
    for line in path.read_text().splitlines():
        source, mode, focus, status, guides, decisions, requirements = json.loads(
            line.replace("<<", "[").replace(">>", "]")
        )
        remaining.remove((source, mode, focus))
        target = PEER if mode == "cross" else CHILD
        lender = CHILD if source == "participant" else SUITES.get(source)
        index(git_worktree, CHILD, lender)
        index(git_worktree, JOINT, CHILD if source == "participant" else None)
        decision(
            git_worktree,
            ".",
            target,
            "Review" if mode == "review" else "Test",
            mode == "proposal",
        )
        args = QUERY if focus == "full" else ("trace", FOCUS[focus])
        result = run(git_worktree, command, *args, status=status)
        if status != "ok":
            assert result["diagnostics"][0]["code"] == "invalid-trace", result
            assert not any(guides + decisions + requirements)
            continue
        valid += 1
        assert not result["diagnostics"]
        trace = result["trace"]
        roots = [g["owner"]["root"] for g in trace["guides"]]
        if focus == "full":
            assert "context" not in result
            assert len(trace["observations"]["scopes"]) == len(ROOTS)
            assert sorted(roots) == sorted(selected(guides))
        else:
            assert "observations" not in trace
            assert roots == selected(guides)
            assert result["context"]["path"] == FOCUS[focus]
            assert result["context"]["owner"]["root"] == roots[-1]
        for kind, expected in (
            ("decisions", decisions),
            ("requirements", requirements),
        ):
            assert sorted(r["declaration"]["owner"] for r in trace[kind]) == sorted(
                selected(expected)
            )
        for row in trace["decisions"]:
            item = row["declaration"]
            assert item["status"] == "Accepted" and item["id"] == "ADR-0001"
            assert row["requirementId"] == "PRICE-001"
            assert row["ruleOwner"] == item["owner"]
            assert row["harnessOwner"] == (
                target if item["owner"] == "." else item["owner"]
            )
        for row in trace["requirements"]:
            owner = row["declaration"]["owner"]
            assert row["declaration"]["id"] == "PRICE-001"
            assert row["implementationOwner"] == (GROUP if owner == CHILD else owner)
            suite = lender if owner == CHILD else PEER if owner == PEER else None
            assert row.get("testOwner") == suite
            assert ("manual" in row["declaration"]) == (suite is None)
            if focus == "full":
                assert "reasons" not in row
            else:
                assert ("local" in row["reasons"]) == (owner == roots[-1])
                assert ("reference" in row["reasons"]) == (
                    focus == "shared"
                    and suite == GROUP
                    or focus == "joint"
                    and owner == JOINT
                    or focus == "basis"
                    and owner == CHILD
                )
                assert ("harness" in row["reasons"]) == (
                    owner == target or owner in roots[1:]
                )
    assert not remaining and valid == 70


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault",
    [
        "UnqualifiedId",
        "AcceptProposal",
        "BorrowPeer",
        "InheritParticipants",
        "DropReverse",
    ],
)
def test_trace_fault(tmp_path: Path, fault: str) -> None:
    expect_invariant(
        run_tlc(ENG, tmp_path, "TraceOracle", fault), "ExactTrace", initial=True
    )


def test_nested_comments_cannot_supply_model_evidence(
    eng_assembly: Path, git_worktree: Path
) -> None:
    root = git_worktree
    workspace(root)
    base = root / PEER
    case = base / "docs/06-acceptance/items.md"
    write(
        case,
        case.read_text().replace(
            "Predicate: value equality; no shared state.",
            "TLA+: [Quote](../../specs/Price.tla) → [Preserved](../../verification/Price.cfg)",
        ),
    )
    spec = base / "specs/Price.tla"
    config = base / "verification/Price.cfg"
    prefix = '---- MODULE Price ----\nTag == "(*"\n\\* (* ignore this\nOther == TRUE\n'
    operator = "Quote(x) == x\n"
    suffix = "Preserved == Other\n====\n"
    enabled = "INVARIANT Preserved\n"
    write(spec, prefix + "(* active *)" + operator + suffix)
    write(config, enabled)
    run(root, ["dotnet", eng_assembly], *QUERY)
    for file, text, reason in (
        (
            spec,
            prefix + "(* archived (* note *)\n" + operator + "*)\n" + suffix,
            "missing TLA+ operator Quote",
        ),
        (
            config,
            "INVARIANT Other\n(* archived (* note *)\n" + enabled + "*)\n",
            "missing enabled property Preserved",
        ),
        (
            config,
            "INVARIANTS Other CONSTRAINT Preserved\n",
            "missing enabled property Preserved",
        ),
        (
            spec,
            prefix + operator.replace("Quote", "Qu(* not one token *)ote") + suffix,
            "missing TLA+ operator Quote",
        ),
    ):
        live = file.read_text()
        write(file, text)
        result = run(root, ["dotnet", eng_assembly], *QUERY, status="failed")
        assert any(
            d["code"] == "invalid-trace" and reason in d["message"]
            for d in result["diagnostics"]
        )
        write(file, live)


def test_trace_from_a_nested_suite(eng_assembly: Path, git_worktree: Path) -> None:
    root = git_worktree
    workspace(root)
    caller = root / GROUP / "tests"
    index(root, CHILD, GROUP)
    cli = ["dotnet", eng_assembly]
    trace = run(caller, cli, "trace", "test_quote.py")
    assert trace["context"] == run(caller, cli, "context", "test_quote.py")["context"]
    assert trace["context"]["guidance"] == [
        "AGENTS.md",
        GROUP + "/AGENTS.md",
        GROUP + "/tests/README.md",
    ]
    rows = {r["declaration"]["owner"]: r for r in trace["trace"]["requirements"]}
    assert rows[CHILD]["reasons"] == ["reference"]
    assert rows[CHILD]["testOwner"] == GROUP
    adr = root / "repo/docs/02-architecture/adr/README.md"
    before = adr.read_text()
    for wrong in (
        "../rule.md#gone",
        "0002-future.md#decision",
        "absent/../../rule.md#prices",
    ):
        adr.write_text(before.replace("../rule.md#prices", wrong))
        for args in (QUERY, ("trace", FOCUS["joint"])):
            rejected = run(root, cli, *args, status="failed")
            assert "rule" in rejected["diagnostics"][0]["message"]
        assert run(caller, cli, "context", "test_quote.py") == run(
            root, cli, "context", FOCUS["shared"]
        )
    adr.write_text(before)
    assert run(caller, cli, "trace", "test_quote.py") == trace


def test_installed_trace(
    git_worktree: Path, tmp_path: Path, eng_assembly: Path
) -> None:
    root = git_worktree
    workspace(root)
    app = install_tool(
        ROOT, tmp_path / "install", Path("scopes/eng/src/eng.csproj"), "eng"
    )
    for args in (QUERY, ("trace", FOCUS["child"])):
        assert run(root, [app], *args) == run(root, ["dotnet", eng_assembly], *args)
    shutil.rmtree(root / "repo/scripts")
    assert (
        run(root, [app], *QUERY, status="incomplete")["diagnostics"][0]["code"]
        == "trace-unavailable"
    )
    assert (
        run(root, [app], "context", FOCUS["child"])["context"]["owner"]["root"] == CHILD
    )
    assert run(root, [app], "verify", "layout")["scopes"]


@pytest.mark.parametrize(
    "failure", ["drop", "malformed", "exit", "duplicate", "unknown"]
)
def test_reader_boundary(eng_assembly: Path, git_worktree: Path, failure: str) -> None:
    root = git_worktree
    workspace(root)
    module = root / "repo/scripts/trace_input.py"
    # Change only the producer in a disposable worktree. All documents
    # and definitions still pass the fast checks.
    source = module.read_text()
    if failure == "exit":
        module.write_text(source + "\n    raise SystemExit(37)\n")
    elif failure == "malformed":
        module.write_text(source + "\n    print('{}')\n")
    elif failure == "drop":
        module.write_text(source.replace("else records,", "else records[1:],"))
    elif failure == "duplicate":
        module.write_text(source.replace("else documents,", "else documents * 2,"))
    else:
        module.write_text(source.replace('"records":', '"unexpected":'))
    assert module.read_text() != source
    cli = ["dotnet", eng_assembly]
    rejected = run(root, cli, *QUERY, status="incomplete")
    assert rejected["diagnostics"][0]["code"] == "trace-unavailable"
    if failure == "exit":
        assert "37" in rejected["diagnostics"][0]["message"]
    assert run(root, cli, "verify", "layout")["scopes"]
    module.write_text(source)
    assert len(run(root, cli, *QUERY)["trace"]["guides"]) == 6


def test_hidden_section(eng_assembly: Path, git_worktree: Path) -> None:
    """A non-Markdown file outside the focus still belongs to its owner's docs."""
    root = git_worktree
    workspace(root)
    cli = ["dotnet", eng_assembly]
    query = ("trace", FOCUS["child"])
    check = [sys.executable, "-E", "-S", "-B", "-m", "repo.scripts", "check-acceptance"]
    misplaced = Path(PEER) / "docs/notes/deep/diagram.txt"
    write(root / misplaced, "A -> B\n")
    failure = f"{misplaced}: use a standard documentation section"
    result = subprocess.run(check, cwd=root, capture_output=True, text=True)
    rejected = run(root, cli, *query, status="failed")
    assert result.returncode == 1 and not result.stdout
    assert failure in result.stderr
    assert rejected["diagnostics"] == [{"code": "invalid-trace", "message": failure}]

    destination = root / PEER / "docs/05-design/diagram.txt"
    destination.parent.mkdir()
    (root / misplaced).rename(destination)
    subprocess.run(check, cwd=root, check=True)
    assert run(root, cli, *query)["context"]["owner"]["root"] == CHILD


def test_trace_is_not_a_local_fallback(eng_assembly: Path, git_worktree: Path) -> None:
    root = git_worktree
    workspace(root)
    cli = ["dotnet", eng_assembly]
    catalog = root / "repo/repoCatalog.pkl"
    original = catalog.read_bytes()
    catalog.write_text("invalid")
    rejected = run(root, cli, *QUERY, status="incomplete")
    assert rejected["diagnostics"][0]["code"] == "catalog-evaluation"
    catalog.write_bytes(original)
    write(root / "scopes/Extra/loose", "not registered")
    assert (
        run(root, cli, "context", FOCUS["child"])["context"]["owner"]["root"] == CHILD
    )
    assert (
        run(root, cli, "trace", FOCUS["child"], status="failed")["diagnostics"][0][
            "code"
        ]
        == "invalid-layout"
    )
    (root / "scopes/Extra/loose").unlink()
    assert run(root, cli, "trace", FOCUS["child"])["trace"]["guides"]
    write(root / "package.json", '{"type":"module"}')
    assert (
        run(root, cli, "context", "package.json")["context"]["role"] == "configuration"
    )
    rejected = run(root, cli, "trace", "package.json", status="failed")
    assert rejected["diagnostics"][0]["code"] == "no-owner"


@pytest.mark.parametrize("name", ["eng.csproj", "packages.lock.json"])
def test_recipe_input_reaches_bootstrap(eng_assembly: Path, name: str) -> None:
    path = "scopes/eng/src/" + name
    trace = run(ROOT, ["dotnet", eng_assembly], "trace", path)["trace"]
    (row,) = [
        r
        for r in trace["requirements"]
        if r["declaration"]["owner"] == "." and r["declaration"]["id"] == "PLATFORM-002"
    ]
    assert row["reasons"] == ["reference"]
    assert path in row["references"]
    assert row["declaration"]["test"] == "repo/tests/test_bootstrap.py"


def test_all_basis_links(eng_assembly: Path) -> None:
    for path in (
        "repo/docs/03-requirements/development.md",
        "repo/docs/01-governance/document-governance.md",
    ):
        trace = run(ROOT, ["dotnet", eng_assembly], "trace", path)["trace"]
        assert [g["owner"]["root"] for g in trace["guides"]] == ["."]
        (row,) = [
            r
            for r in trace["requirements"]
            if r["declaration"]["owner"] == "scopes/eng"
            and r["declaration"]["id"] == "ENG-008"
        ]
        assert row["reasons"] == ["reference"]
        assert len(row["bases"]) == 3 and row["bases"][0] == row["declaration"]["basis"]
        assert path in [p.split("#")[0] for p in row["bases"][1:]]


def test_secondary_title(eng_assembly: Path, git_worktree: Path) -> None:
    root = git_worktree
    workspace(root)
    requirement = root / CHILD / "docs/03-requirements/items.md"
    original = requirement.read_text()
    titled = original.replace("#shared)", '#shared "Additional source")')
    assert original != titled
    requirement.write_text(titled)
    cli = ["dotnet", eng_assembly]
    result = run(root, cli, "trace", FOCUS["basis"])
    assert any(
        row["declaration"]["owner"] == CHILD and "reference" in row["reasons"]
        for row in result["trace"]["requirements"]
    )
    for invalid in (
        titled.replace("#shared", "#gone"),
        titled.replace('"Additional source"', "unsupported"),
    ):
        requirement.write_text(invalid)
        assert (
            run(root, cli, *QUERY, status="failed")["diagnostics"][0]["code"]
            == "invalid-trace"
        )
