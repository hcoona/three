"""PLATFORM-004: full discovery, not the dispatched subset, determines coverage."""

import json
import subprocess
from pathlib import Path

import pytest

from repo.scripts import ci, selection
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT
from scopes.eng.tests.test_impact import call, commit, git, prepare, write


def sample():
    matrix = selection.Expansion(
        commits=["source"],
        python={"": [], "scopes/Price/tests": []},
        frameworks={"A.csproj": ["net10.0", "net11.0"], "Helper.csproj": ["net11.0"]},
        builds={
            "native A.csproj [net10.0]": "tests",
            "native A.csproj [net11.0]": "tests",
            "native Helper.csproj [net11.0]": "helper",
        },
        members={"24": ["Store"], "26": ["Store"]},
        commands={
            "node 24 Store": ["test", "test:delivery"],
            "node 26 Store": ["test", "test:delivery"],
        },
    )
    inputs = {
        "dotnetProjects": list(matrix.frameworks),
        "dotnetSources": [],
        "pytestModules": [],
        "configurations": [],
        "pytestManifests": ["scopes/Price/tests/pyproject.toml"],
        "nodeTests": [],
        "nodeWorkspace": True,
    }
    job = ci.Verdict(
        expansion=matrix,
        plan={"plan": {"inputs": inputs}},
        node_versions=["24", "26"],
        tools={"node": "24, 26"},
    )
    for name in ("C# test input", "TLC configuration"):
        job.inputs[name] = job.inputs[name + " observed"] = []
    for label in (
        "files",
        "trace",
        "plan",
        "eng build",
        "message source",
        "pytest selection",
        "pytest selection scopes/Price/tests",
        "node 24 Store test:delivery",
        "node 26 Store test:delivery",
    ):
        job.exit(label, 0)
    for suite in (
        "repository",
        "models",
        "python scopes/Price/tests",
        "native A.csproj [net10.0]",
        "native A.csproj [net11.0]",
        "node 24 Store test",
        "node 26 Store test",
    ):
        job.exit(suite, 0)
        job.coverage(suite, ["read"], [("read", "passed")])
    return job


@pytest.mark.tlc
def test_plan_oracle(tmp_path: Path):
    output = tmp_path / "rows"
    expect_states(
        run_tlc(ROOT / "repo", tmp_path, "PlanOracle", "PlanOracle", trace=output), 1178
    )
    remaining = {
        "framework",
        "helper",
        "isolated",
        "runtime",
        "command",
        "case",
        "exit",
        "live",
        "failed",
        "attempt",
        "candidate",
        "payload",
        "failedPartial",
    }
    for line in output.read_text().splitlines():
        scenario, passing, missing, failures = json.loads("[" + line[2:-2] + "]")
        remaining.remove(scenario)
        job = sample()
        if scenario in ("framework", "failedPartial"):
            label = "native A.csproj [net10.0]"
            job.expansion.builds.pop(label)
            job.selections.pop(label)
            job.outcomes.pop(label)
            job.exits.pop(label)
        if scenario == "helper":
            job.expansion.builds.pop("native Helper.csproj [net11.0]")
        if scenario == "isolated":
            job.exits.pop("pytest selection scopes/Price/tests")
        if scenario == "runtime":
            job.node_versions.pop()
            job.selections.pop("node 26 Store test")
            job.outcomes.pop("node 26 Store test")
            job.exits.pop("node 26 Store test")
            job.exits.pop("node 26 Store test:delivery")
        if scenario == "command":
            job.exits.pop("node 24 Store test:delivery")
        if scenario == "case":
            job.outcomes["models"].clear()
        if scenario == "exit":
            job.exits.pop("models")
        if scenario in ("attempt", "candidate", "payload"):
            job.plan = None
        if scenario in ("failed", "failedPartial"):
            job.exit("files", 1)
        selection.reconcile(job)
        assert (not job.finish(), len(job.gaps), len(job.failures)) == (
            bool(passing),
            missing,
            failures,
        ), line
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize(
    ("fault", "property_name"),
    [
        ("StartBeforeSeal", "NoEarlyWork"),
        ("CountDispatch", "ExactCoverage"),
        ("UseStalePlan", "ExactCoverage"),
    ],
)
def test_selection_fault(tmp_path: Path, fault: str, property_name: str):
    expect_invariant(
        run_tlc(ROOT / "repo", tmp_path, "PlanOracle", fault), property_name
    )


def test_plan_matches_workspace(eng_assembly: Path) -> None:
    actual = call(ROOT, eng_assembly, "plan", "--base", "HEAD")
    assert actual["plan"]["inputs"] == ci.discovery_inputs(ROOT)
    assert actual["plan"]["steps"].keys() == selection.STEPS
    job = ci.Verdict()
    ci.observe_declarations(ROOT, job)
    ci.verify_trace(ROOT, eng_assembly.parents[2], ci.build_info(eng_assembly), job)
    assert actual["trace"] == job.trace
    expected = {}
    ci.review_scope(ROOT, "HEAD", inventory=expected)
    changes = actual["impact"]["changes"]
    others = set(
        ci.git(ROOT, "ls-files", "--others", "--exclude-standard", "-z")
        .decode()
        .split("\0")
    )
    assert {c["path"]: c["status"] for c in changes} == {
        k: "?" if v == "A" and k in others else v for k, v in expected.items()
    }


def test_plan_handoff(
    git_worktree: Path,
    eng_assembly: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = git_worktree
    base = prepare(root)
    write(root / "scopes/Spare/tests/new_test.py", "def test_new(): pass\n")
    write(root / "repo/verification/Extra.cfg", "INIT Init\n")
    git(root, "rm", "-q", "scopes/Peer/other.cs")
    head = commit(root)
    tree = git(root, "rev-parse", "HEAD^{tree}")
    candidate = git(
        root, "commit-tree", tree, "-p", base, "-p", head, "-m", "candidate"
    )
    other = git(root, "commit-tree", tree, "-p", base, "-p", head, "-m", "other")
    git(root, "switch", "-q", "--detach", candidate)
    request = {"attempt": "one", "base": base, "head": head, "candidate": candidate}
    job = ci.Verdict()
    paths = {}
    ci.review_scope(root, base, candidate, inventory=paths)
    ci.observe_declarations(root, job)
    work = eng_assembly.parents[2]
    tool = ci.build_info(eng_assembly)
    ci.verify_trace(root, work, tool, job)
    ci.verify_plan(root, work, tool, job, request, paths)
    assert job.trace and job.plan and job.exits == {"trace": 0, "plan": 0}
    assert job.inputs["eng build plan"] == job.inputs["eng build trace"]
    assert job.plan["plan"]["inputs"]["configurations"] == [
        "repo/verification/Extra.cfg"
    ]
    assert roots_changed(job.plan["impact"]) == {"scopes/Spare", "."}
    assert (
        "scopes/Spare/tests/new_test.py" in job.plan["plan"]["inputs"]["pytestModules"]
    )
    trace = job.trace
    inputs = job.plan["plan"]["inputs"]
    original = json.dumps(
        {"status": "ok", "diagnostics": [], "trace": trace, **job.plan}
    ).encode()
    assert job.plan["impact"]["subject"]["checkout"] != other

    for fault in (
        "attempt",
        "head",
        "base",
        "candidate",
        "exit",
        "duplicate",
        "trace",
        "truncated",
        "steps",
        "narrow",
        "missing",
        "changed",
        "owner",
        "partial",
        "payload",
    ):
        response = json.loads(original)
        subject = response["impact"]["subject"]
        if fault in ("base", "head", "attempt"):
            subject[fault] = "stale"
        if fault == "candidate":
            subject["checkout"] = other
        if fault == "trace":
            response["trace"]["requirements"].pop()
        if fault == "steps":
            del response["plan"]["steps"]["review"]
        if fault == "narrow":
            response["plan"]["coverage"] = "affected"
        if fault == "missing":
            response["plan"]["inputs"]["configurations"].clear()
        if fault == "changed":
            response["impact"]["changes"].pop()
        if fault == "owner":
            next(row for row in response["impact"]["changes"] if row["status"] == "A")[
                "after"
            ] = {}
        if fault == "partial":
            response["impact"]["current"]["scopes"].clear()
        data = json.dumps(response).encode()
        if fault == "truncated":
            data = data[:-12]
        if fault == "duplicate":
            data = b'{"plan":{},' + data[1:]
        bad = ci.Verdict(trace=trace, routes=job.routes)
        calls = []

        def run(command, *, cwd, env, stdout, calls=calls, fault=fault, data=data):
            assert command[:3] == ["dotnet", eng_assembly, "plan"]
            calls.append(command)
            return subprocess.CompletedProcess(
                command, 1 if fault == "exit" else 0, data
            )

        with monkeypatch.context() as patch:
            patch.setattr(ci, "discovery_inputs", lambda _: inputs)
            patch.setattr(subprocess, "run", run)
            with bad.checking("plan"):
                ci.verify_plan(
                    root,
                    work,
                    tool + "!" if fault == "payload" else tool,
                    bad,
                    request,
                    paths,
                )
        assert len(calls) == int(fault != "payload")
        bad.coverage("independent", ["a"], [("a", "failed")])
        saved = json.loads(bad.save(tmp_path / (fault + ".json"), request).read_bytes())
        assert "plan" not in saved and saved["gaps"] == ["plan"], fault
        assert saved["trace"] == trace and "independent a" in saved["failures"]
        assert ("plan" in saved["failures"]) == (fault == "exit")


def roots_changed(impact):
    return {s["owner"]["root"] for s in impact["current"]["scopes"]}


def test_dropped_expansion_keeps_failures():
    job = sample()
    job.exit("files", 1)
    job.expansion.frameworks.pop("Helper.csproj")
    job.expansion.commands.pop("node 24 Store")
    job.expansion.members.pop("26")
    job.exits.pop("message source")
    job.exits.pop("python scopes/Price/tests")
    job.selections.pop("python scopes/Price/tests")
    job.outcomes.pop("python scopes/Price/tests")
    selection.reconcile(job)
    assert job.failures == {"files"}
    assert {
        "restore Helper.csproj",
        "node 24 Store commands",
        "node 26 members",
        "message source exit",
        "python scopes/Price/tests exit",
        "python scopes/Price/tests cases",
    } <= job.gaps


def test_no_late_reselection():
    job = ci.Verdict()
    planned = ["a", "b"]
    job.select("suite", planned)
    planned.pop()
    job.coverage("suite", planned, [("a", "passed")])
    assert job.selections["suite"] == ["a", "b"]
    assert job.gaps == {"suite b", "suite selection"}
    with pytest.raises(ValueError, match="late"):
        job.select("suite", planned)
    job.exit("later", 0)
    with pytest.raises(ValueError, match="late"):
        job.select("later", ["after"])
