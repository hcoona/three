"""PLATFORM-003: preserve both declaration sets across the job boundary."""

import json
import os
import subprocess
import sys
from itertools import product
from pathlib import Path

import pytest

from repo.scripts import ci
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT, copy_working_files


def sample():
    # A and B intentionally declare the same requirement and decision IDs.
    a = {
        "owner": ".",
        "id": "SHOW-001",
        "test": "repo/tests/test_quote.py",
        "witness": "test_quote",
        "acceptance": "repo/docs/06-acceptance/case.md#show-001",
    }
    b = {
        "owner": "scopes/B",
        "id": "SHOW-001",
        "manual": "manual check",
        "acceptance": "scopes/B/docs/06-acceptance/case.md#show-001",
    }
    d = {"owner": ".", "id": "ADR-0001", "mode": "Test", "harness": a["acceptance"]}
    e = {
        "owner": "scopes/B",
        "id": "ADR-0001",
        "mode": "Review",
        "harness": b["acceptance"],
    }
    view = {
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
    return [a, b], [d, e], json.loads(json.dumps(view))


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
    expect_states(result, 48)
    shapes = (
        "full",
        "reverse",
        "missingManual",
        "missingReview",
        "unqualified",
        "different",
        "duplicate",
        "empty",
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
        elif shape == "empty":
            requirements.clear()
            links.clear()
        encoded = json.dumps(
            {"trace": view, "status": status, "diagnostics": []}
        ).encode()
        try:
            received = ci.trace_evidence(exit_code, encoded, routes, decisions)
        except ValueError:
            assert not expected, row
        else:
            assert expected and received == view, row
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize("fault", ["OnlyTests", "SameSet", "TrustDocument"])
def test_trace_evidence_fault(tmp_path: Path, fault: str) -> None:
    result = run_tlc(ROOT / "repo", tmp_path, "TraceEvidenceOracle", fault)
    expect_invariant(result, "ExactEvidence", initial=True)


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
    verdict = ci.Verdict(routes=routes, decisions=decisions)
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
