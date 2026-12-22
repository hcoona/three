"""PLATFORM-003: preserve both declaration sets across the job boundary."""

import json
import os
import subprocess
import sys
from itertools import product
from pathlib import Path

import pytest

from repo.scripts import acceptance, ci
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT, copy_catalog_modules, copy_working_files


def sample():
    # A and B intentionally declare the same requirement and decision IDs.
    a = {
        "owner": ".",
        "kind": "repository",
        "id": "SHOW-001",
        "requirement": "repo/docs/03-requirements/quote.md#show-001",
        "test": "repo/tests/test_quote.py",
        "implementation": "scopes/B/quote.py",
        "witness": "test_quote",
        "acceptance": "repo/docs/06-acceptance/case.md#show-001",
    }
    b = {
        "owner": "scopes/B",
        "kind": "component",
        "id": "SHOW-001",
        "requirement": "scopes/B/docs/03-requirements/quote.md#show-001",
        "manual": "manual check",
        "implementation": "repo/scripts/prices.py",
        "acceptance": "scopes/B/docs/06-acceptance/case.md#show-001",
    }
    d = {"owner": ".", "id": "ADR-0001", "mode": "Test", "harness": a["acceptance"]}
    e = {
        "owner": "scopes/B",
        "id": "ADR-0001",
        "mode": "Review",
        "harness": b["acceptance"],
    }
    d["record"] = "repo/docs/02-architecture/adr/0001-display.md"
    e["record"] = "scopes/B/docs/02-architecture/adr/0001-display.md"
    d["rule"] = e["rule"] = "repo/docs/01-governance/quote.md#prices"
    view: dict = {
        "guides": [
            {
                "owner": {"root": ".", "kind": "repository"},
                "index": "repo/docs/README.md",
            },
            {
                "owner": {
                    "root": "scopes/B",
                    "kind": "component",
                    "id": "B",
                    "primaryProject": "B.csproj",
                },
                "parentRoot": ".",
                "index": "scopes/B/docs/README.md",
            },
        ],
        "requirements": [
            {"declaration": a, "implementationOwner": "scopes/B", "testOwner": "."},
            {"declaration": b, "implementationOwner": "."},
        ],
        "decisions": [
            {
                "declaration": d,
                "ruleOwner": ".",
                "harnessOwner": ".",
                "requirementId": "SHOW-001",
            },
            {
                "declaration": e,
                "ruleOwner": ".",
                "harnessOwner": "scopes/B",
                "requirementId": "SHOW-001",
            },
        ],
    }
    view["observations"] = {
        "scopes": [
            {
                "owner": view["guides"][0]["owner"],
                "assetRoot": "repo",
                "eligibleTests": ["repo/tests"],
                "tests": "repo/tests",
                "projects": [],
            },
            {
                "owner": view["guides"][1]["owner"],
                "assetRoot": "scopes/B",
                "parentRoot": ".",
                "eligibleTests": ["scopes/B/tests", "repo/tests"],
                "tests": "scopes/B/tests",
                "projects": [{"primary": True, "path": "B.csproj"}],
                "contracts": {},
            },
        ],
        "files": {
            "repo/docs/README.md": ".",
            "scopes/B/docs/README.md": "scopes/B",
            d["record"]: ".",
            e["record"]: "scopes/B",
            a["requirement"].partition("#")[0]: ".",
            b["requirement"].partition("#")[0]: "scopes/B",
            a["implementation"]: "scopes/B",
            b["implementation"]: ".",
            a["test"]: ".",
            d["rule"].partition("#")[0]: ".",
            a["acceptance"].partition("#")[0]: ".",
            b["acceptance"].partition("#")[0]: "scopes/B",
        },
    }
    for row in view["requirements"]:
        row["bases"] = ["repo/docs/README.md"]
    return [a, b], [d, e], json.loads(json.dumps(view))


def sources(routes):
    return {item["requirement"]: ["repo/docs/README.md"] for item in routes}


def break_suite(view: dict, shape: str) -> None:
    repo = view["observations"]["scopes"][0]
    if shape == "paired":
        row = view["requirements"][0]
        row["testOwner"] = "scopes/B"
        view["observations"]["files"][row["declaration"]["test"]] = "scopes/B"
    elif shape == "missingSuite":
        del repo["tests"]
    elif shape == "ineligible":
        repo["eligibleTests"] = []
    elif shape == "misplaced":
        repo["tests"] = "repo/other"
        repo["eligibleTests"] = ["repo/other"]
    else:
        raise AssertionError(shape)


@pytest.mark.tlc
def test_trace_evidence(tmp_path: Path) -> None:
    trace = tmp_path / "rows"
    result = run_tlc(
        ROOT / "repo",
        tmp_path,
        "TraceEvidenceOracle",
        "TraceEvidenceOracle",
        trace=trace,
    )
    expect_states(result, 84)
    shapes = (
        "full",
        "reverse",
        "missingManual",
        "missingReview",
        "unqualified",
        "different",
        "duplicate",
        "empty",
        "evidence",
        "guide",
        "paired",
        "missingSuite",
        "ineligible",
        "misplaced",
    )
    remaining = set(product(shapes, (0, 1), ("ok", "failed", "incomplete")))
    for row in trace.read_text().splitlines():
        shape, exit_code, status, expected = json.loads("[" + row[2:-2] + "]")
        remaining.remove((shape, exit_code, status))
        routes, decisions, view = sample()
        requirements, links = view["requirements"], view["decisions"]
        if shape == "reverse":
            requirements.reverse()
            links.reverse()
        elif shape == "missingManual":
            requirements.pop()
        elif shape == "missingReview":
            links.pop()
        elif shape == "unqualified":
            requirements[1] = requirements[0]
        elif shape == "different":
            links[1]["declaration"]["mode"] = "Test"
        elif shape == "duplicate":
            links.append(links[-1])
        elif shape == "evidence":
            requirements[0]["testOwner"] = "scopes/B"
        elif shape == "guide":
            view["guides"][1]["parentRoot"] = "scopes/B"
        elif shape in {"paired", "missingSuite", "ineligible", "misplaced"}:
            break_suite(view, shape)
        elif shape == "empty":
            requirements.clear()
            links.clear()
        encoded = json.dumps(
            {"trace": view, "status": status, "diagnostics": []}
        ).encode()
        try:
            received = ci.trace_evidence(
                exit_code, encoded, routes, decisions, sources(routes)
            )
        except ValueError:
            assert not expected, row
        else:
            assert expected and received == view, row
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault",
    ["OnlyTests", "SameSet", "TrustDocument", "AnyKnownOwner", "TrustWitnessOwner"],
)
def test_trace_evidence_fault(tmp_path: Path, fault: str) -> None:
    result = run_tlc(ROOT / "repo", tmp_path, "TraceEvidenceOracle", fault)
    expect_invariant(result, "ExactEvidence", initial=True)


def test_shared_suite_evidence() -> None:
    routes, decisions, view = sample()
    # B borrows the repository's suite, without a suite of its own.
    scope = view["observations"]["scopes"][1]
    del scope["tests"]
    scope["eligibleTests"] = ["repo/tests"]
    test = view["requirements"][1]
    test["testOwner"] = "."
    for declaration in (test["declaration"], routes[1]):
        del declaration["manual"]
        declaration.update(test=routes[0]["test"], witness=routes[0]["witness"])

    def admit():
        packet = json.dumps({"trace": view, "status": "ok", "diagnostics": []})
        return ci.trace_evidence(0, packet.encode(), routes, decisions, sources(routes))

    assert admit() == view
    # Identical owner, but a path prefix is not a suite segment.
    alternate = "repo/tests-extra/test_quote.py"
    routes[1]["test"] = test["declaration"]["test"] = alternate
    view["observations"]["files"][alternate] = "."
    with pytest.raises(ValueError, match="suite"):
        admit()


@pytest.mark.parametrize(
    "fault",
    [
        "changed",
        "duplicate-field",
        "focus",
        "guide",
        "witness",
        "foreign",
        "exit",
        "parent",
        "deep",
        "test-owner",
        "implementation-owner",
        "rule-owner",
        "guide-kind",
        "guide-id",
        "missing-observation",
        "missing-both",
        "missing-suite",
        "missing-projects",
        "missing-eligibility",
        "missing-contracts",
        "paired",
        "paired-implementation",
        "paired-rule",
        "bad-primary",
        "bad-group",
        "bad-inheritance",
        "not-eligible",
        "different-suite",
        "source",
    ],
)
def test_unavailable_trace(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    entry = tmp_path / ci.ENG_ENTRY
    entry.parent.mkdir(parents=True)
    entry.write_bytes(b"tool")
    vendor = entry.with_name("vendor.dll")
    vendor.write_bytes(b"dependency")
    selected = ci.build_info(entry)
    routes, decisions, view = sample()
    valid = {"status": "ok", "diagnostics": [], "trace": view}
    if fault == "changed":
        vendor.write_bytes(b"changed")
    if fault == "focus":
        valid["context"] = {}
    if fault == "guide":
        view["guides"][1] = view["guides"][0]
    if fault == "witness":
        del view["requirements"][0]["testOwner"]
    if fault == "parent":
        del view["guides"][1]["parentRoot"]
    if fault == "foreign":
        view["decisions"][1]["harnessOwner"] = "."
    scopes = view["observations"]["scopes"]
    if fault == "missing-suite":
        break_suite(view, "missingSuite")
    if fault == "missing-eligibility":
        del scopes[0]["eligibleTests"]
    if fault == "missing-projects":
        del scopes[1]["projects"]
    if fault == "missing-contracts":
        del scopes[1]["contracts"]
    if fault == "paired":
        break_suite(view, "paired")
    if fault == "paired-implementation":
        view["requirements"][0]["implementationOwner"] = "."
        view["observations"]["files"][routes[0]["implementation"]] = "."
    if fault == "paired-rule":
        for decision in view["decisions"]:
            decision["ruleOwner"] = "scopes/B"
        view["observations"]["files"][decisions[0]["rule"].split("#")[0]] = "scopes/B"
    if fault == "bad-group":
        scopes[1]["directGroup"] = "."
    if fault == "bad-primary":
        scopes[1]["projects"][0]["primary"] = 1
    if fault == "bad-inheritance":
        scopes[1]["eligibleTests"].pop()
    if fault == "not-eligible":
        break_suite(view, "ineligible")
    if fault == "different-suite":
        break_suite(view, "misplaced")
    if fault == "test-owner":
        view["requirements"][0]["testOwner"] = "scopes/B"
    if fault == "implementation-owner":
        view["requirements"][0]["implementationOwner"] = "."
    if fault == "rule-owner":
        view["decisions"][0]["ruleOwner"] = "scopes/B"
    if fault == "guide-kind":
        view["guides"][1]["owner"]["kind"] = "unknown"
    if fault == "missing-observation":
        del view["observations"]["files"][routes[0]["requirement"].partition("#")[0]]
    if fault == "missing-both":
        del view["guides"][1]["owner"]["id"]
        del view["observations"]["scopes"][1]["owner"]["id"]
    if fault == "guide-id":
        del view["guides"][1]["owner"]["id"]
    if fault == "source":
        view["requirements"][0]["bases"].append("repo/README.md")
    code = 13 if fault == "exit" else 0
    data = json.dumps(valid).encode()
    if fault == "deep":
        data = b"[" * 5000 + b"]" * 5000
    if fault == "duplicate-field":
        data = b'{"status":"failed",' + data[1:]
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        return subprocess.CompletedProcess(command, code, data)

    monkeypatch.setattr(subprocess, "run", run)
    verdict = ci.Verdict(routes=routes, decisions=decisions, bases=sources(routes))
    with verdict.checking("trace"):
        ci.verify_trace(git_worktree, tmp_path, selected, verdict)
    assert commands == (
        [] if fault == "changed" else [["dotnet", entry, "verify", "trace"]]
    )
    assert verdict.gaps == {"trace"}
    assert verdict.trace is None and verdict.routes == routes
    assert verdict.exits == ({} if fault == "changed" else {"trace": code})
    assert verdict.failures == ({"trace"} if code else set())
    saved = json.loads(
        verdict.save(tmp_path / "report.json", {"attempt": "broken"}).read_bytes()
    )
    assert "trace" not in saved and saved["decisionDeclarations"] == decisions


def test_trace_adapter_never_runs_a_precheck_subset(
    git_worktree: Path, tmp_path: Path
) -> None:
    root = git_worktree
    copy_working_files(ROOT, root, "repo/scripts")
    command = [
        sys.executable,
        "-E",
        "-S",
        "-B",
        "-m",
        "repo.scripts",
        "check-acceptance",
    ]
    env = {**os.environ, "PATH": str(tmp_path)}
    handoff = {"owners": [{"root": ".", "kinds": ["repository"]}], "files": []}
    for request in [b"", b'{"owners":[],"owners":[],"files":[]}'] + [
        json.dumps({**handoff, "files": [p]}).encode()
        for p in ("../x", "a/../b", "/tmp/x", "a//c")
    ]:
        bad = subprocess.run(
            [*command, "--observe-files"],
            cwd=root,
            env=env,
            capture_output=True,
            input=request,
        )
        assert bad.returncode and not bad.stdout
    for args in ([], ["--json"], ["--observe-files", "--json"]):
        result = subprocess.run(
            [*command, *args],
            cwd=root,
            env=env,
            capture_output=True,
            input=json.dumps(handoff).encode(),
        )
        assert result.returncode and not result.stdout, result

    # The private reader must still report the actual document problems.
    (root / "repo/scripts/node_execution.py").unlink()
    response = subprocess.run(
        [*command, "--observe-files"],
        cwd=root,
        env=env,
        capture_output=True,
        input=json.dumps(handoff).encode(),
    )
    assert response.returncode == 0 and not response.stderr, response
    facts = json.loads(response.stdout)
    assert facts["documents"] == facts["records"] == []
    assert any("missing documentation index" in p for p in facts["problems"])
    assert any("Missing ADR index" in p for p in facts["problems"])


def test_job_uses_the_verified_trace(eng_assembly: Path, tmp_path: Path) -> None:
    verdict = ci.Verdict()
    ci.observe_declarations(ROOT, verdict)
    expected = verdict.routes.copy()
    work = eng_assembly.parents[2]
    ci.verify_trace(ROOT, work, ci.build_info(eng_assembly), verdict)
    assert verdict.exits == {"trace": 0}
    assert verdict.trace and verdict.routes == expected
    assert verdict.decisions and all(
        d["status"] == "Accepted" for d in verdict.decisions
    )
    rows = {
        d["declaration"]["id"]: d
        for d in verdict.trace["decisions"]
        if d["declaration"]["owner"] == "."
    }
    assert rows["ADR-0004"]["harnessOwner"] == "scopes/eng"
    assert rows["ADR-0010"]["requirementId"] == "ENG-004"
    assert rows["ADR-0012"]["declaration"]["mode"] == "Review"
    assert "ADR-0011" not in rows
    saved = json.loads(
        verdict.save(tmp_path / "trace.json", {"attempt": "local"}).read_bytes()
    )
    assert saved["trace"] == verdict.trace
    # Mutate a real admitted response; leave the prior inventories untouched.
    for field in ("eligibleTests", "tests", "projects"):
        observed = json.loads(json.dumps(verdict.trace))
        repo = next(
            row
            for row in observed["observations"]["scopes"]
            if row["owner"]["root"] == "."
        )
        del repo[field]
        damaged = json.dumps(
            {"status": "ok", "diagnostics": [], "trace": observed}
        ).encode()
        with pytest.raises(ValueError):
            ci.trace_evidence(
                0, damaged, verdict.routes, verdict.decisions, verdict.bases
            )
    # Equal guide and scope identities can still contradict a second row.
    observed = json.loads(json.dumps(verdict.trace))
    for rows in (observed["guides"], observed["observations"]["scopes"]):
        owners = {row["owner"]["root"]: row["owner"] for row in rows}
        assert owners["scopes/develop-behavior"]["id"] != owners["scopes/eng"]["id"]
        owners["scopes/develop-behavior"]["id"] = owners["scopes/eng"]["id"]
    damaged = json.dumps(
        {"status": "ok", "diagnostics": [], "trace": observed}
    ).encode()
    with pytest.raises(ValueError, match="component ID"):
        ci.trace_evidence(0, damaged, verdict.routes, verdict.decisions, verdict.bases)

    # Substitute *all* references to one file at a time. Otherwise another
    # unchanged witness in that file could already expose the mismatch.
    witnesses = {
        r["declaration"]["test"]
        for r in verdict.trace["requirements"]
        if r.get("testOwner") not in (None, ".")
    }
    assert "scopes/eng/tests/test_trace.py" in witnesses
    for path in witnesses:
        observed = json.loads(json.dumps(verdict.trace))
        for child in observed["requirements"]:
            if child["declaration"].get("test") == path:
                child["testOwner"] = "."
        observed["observations"]["files"][path] = "."
        damaged = json.dumps(
            {"status": "ok", "diagnostics": [], "trace": observed}
        ).encode()
        with pytest.raises(ValueError):
            ci.trace_evidence(
                0, damaged, verdict.routes, verdict.decisions, verdict.bases
            )

    guide = next(
        g for g in saved["trace"]["guides"] if g["owner"]["root"] == "scopes/eng"
    )
    guide["parentRoot"] = "scopes/review-adr"
    damaged = json.dumps(
        {"status": "ok", "diagnostics": [], "trace": saved["trace"]}
    ).encode()
    with pytest.raises(ValueError, match="guide"):
        ci.trace_evidence(0, damaged, verdict.routes, verdict.decisions, verdict.bases)
    assert saved["inputs"]["eng build trace"] == ci.eng_payload(
        ci.build_info(eng_assembly)
    )


def test_verified_owners_match_real_paths(eng_assembly: Path) -> None:
    """Do not equate the owner of the promise, the witness and the source."""

    def query(*args):
        return json.loads(
            subprocess.check_output(["dotnet", eng_assembly, *args], cwd=ROOT)
        )

    layout = query("verify", "layout")["scopes"]
    trace = query("verify", "trace")["trace"]
    assert trace["observations"]["scopes"] == layout
    by_scope = {r["owner"]["root"]: r for r in layout}
    assert len(trace["guides"]) == len(by_scope)
    for row in trace["guides"]:
        scope = by_scope[row["owner"]["root"]]
        assert row["owner"] == scope["owner"]
        assert row.get("parentRoot") == scope.get("parentRoot")
        assert row["index"] == scope["assetRoot"] + "/docs/README.md"

    observed = {}

    def owner(path):
        if path not in observed:
            result = query("context", path)["context"]
            assert result["path"] == path and result["role"] == "owned"
            observed[path] = result["owner"]["root"]
            assert observed[path] == trace["observations"]["files"][path]
        return observed[path]

    for row in trace["requirements"]:
        route = row["declaration"]
        assert row["implementationOwner"] == owner(route["implementation"])
        if "test" in route:
            assert row["testOwner"] == owner(route["test"])
            suite = by_scope[row["testOwner"]]["tests"]
            assert suite in by_scope[route["owner"]]["eligibleTests"]
            assert Path(route["test"]).is_relative_to(suite)
        else:
            assert "manual" in route and "testOwner" not in row
    for row in trace["decisions"]:
        decision = row["declaration"]
        assert row["ruleOwner"] == owner(decision["rule"].split("#")[0])
        assert row["harnessOwner"] == owner(decision["harness"].split("#")[0])


@pytest.mark.parametrize("fault", ["manual", "requirements", "decisions", "suite"])
def test_declaration_failure_keeps_independent_evidence(
    git_worktree: Path, tmp_path: Path, eng_assembly: Path, fault: str
) -> None:
    root = git_worktree
    # This fixture includes no original inputs. The baseline inventory
    # references actual files in the source checkout, so use a minimal case.
    copy_catalog_modules(root)
    copy_working_files(ROOT, root, "repo/scripts")
    (root / "repo/repoCatalog.pkl").write_text(
        'amends "verification/catalog/Catalog.pkl"\n'
    )
    docs = root / "repo/docs"
    adr = docs / "02-architecture/adr"
    adr.mkdir(parents=True)
    (adr.parent / "rule.md").write_text("## Quotes\nPrice.\n")
    (docs / "03-requirements").mkdir()
    (docs / "06-acceptance").mkdir()
    (docs / "03-requirements/quote.md").write_text(
        "Basis: [Rule](../02-architecture/rule.md#quotes)\n## PRICE-001\nPrice.\n"
    )
    (docs / "06-acceptance/quote.md").write_text(
        "## PRICE-001\n"
        "Refines [PRICE-001](../03-requirements/quote.md#price-001) via [Quotes](../02-architecture/rule.md): display.\n"
        "Predicate: compare the displayed amount.\n"
    )
    (docs / "README.md").write_text(
        "- repository: [PRICE-001](06-acceptance/quote.md#price-001) — manual: review display\n"
    )
    for number in ("0001", "0002"):
        (adr / f"{number}-quote.md").write_text(
            f"# ADR-{number} — Prices\n\n## Status\n\nAccepted\n\n## Confirmation\n\nCheck.\n"
        )
    index = adr / "README.md"
    index.write_text(
        "".join(
            f"| [ADR-{number}]({number}-quote.md) | Prices | Accepted | [Rule](../rule.md#quotes) | "
            f"[{mode}: display](../../06-acceptance/quote.md#price-001) |\n"
            for number, mode in (("0001", "Test"), ("0002", "Review"))
        )
    )
    if fault == "suite":
        (root / "repo/repoCatalog.pkl").write_text(
            'amends "verification/catalog/Catalog.pkl"\n'
            'components { ["scopes/A"] { primaryProject = "A.csproj" } }\n'
        )
        child = root / "scopes/A"
        (child / "tests").mkdir(parents=True)
        (child / "A.csproj").write_text("<Project />")
        (child / "tests/test_quote.py").write_text("def test_price(): pass\n")
        for folder in ("03-requirements", "06-acceptance", "02-architecture"):
            (child / "docs" / folder).mkdir(parents=True)
        for name in (
            "03-requirements/quote.md",
            "06-acceptance/quote.md",
            "02-architecture/rule.md",
        ):
            (child / "docs" / name).write_bytes((docs / name).read_bytes())
        (child / "docs/README.md").write_text(
            (docs / "README.md").read_text().replace("repository:", "component:")
        )
        (docs / "README.md").write_text(
            (docs / "README.md")
            .read_text()
            .replace(
                "manual: review display",
                "[test_price](../../scopes/A/tests/test_quote.py)",
            )
        )
        with pytest.raises(ValueError, match="outside"):
            acceptance.check(root)
    if fault == "requirements":
        (docs / "03-requirements/quote.md").unlink()
    elif fault == "decisions":
        index.unlink()
    job = ci.Verdict()
    with job.checking("requirements"):
        ci.observe_declarations(root, job)
    with job.checking("trace"):
        ci.verify_trace(root, eng_assembly.parents[2], ci.build_info(eng_assembly), job)
    job.select("independent", ["case"])
    job.coverage("independent", ["case"], [("case", "passed")])
    job.bind()
    saved = json.loads(
        job.save(tmp_path / "case.json", {"attempt": fault}).read_bytes()
    )
    assert "trace" in saved["gaps"] and saved["exits"]["trace"] == 1
    assert "trace" not in saved and saved["outcomes"]["independent"]["case"] == [
        "passed"
    ]
    if fault != "decisions":
        assert [d["mode"] for d in saved["decisionDeclarations"]] == ["Test", "Review"]
    if fault == "suite":
        assert len(saved["requirements"]) == len(saved["basisLinks"]) == 2
        assert saved["requirements"][0]["test"] == "scopes/A/tests/test_quote.py"
        assert saved["requirements"][1]["manual"] == "review display"
    elif fault != "requirements":
        assert saved["requirements"][0]["manual"] == "review display"
