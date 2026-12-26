"""PLATFORM-004: full discovery, not the dispatched subset, determines coverage."""

import json
import subprocess
from pathlib import Path

import pytest

from repo.scripts import ci, selection
from repo.tests.attempt import SOURCE, assess, sample
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT
from scopes.eng.tests.test_impact import call, commit, git, prepare, write


def reconcile(job, entry, directory):
    # Exercise the real full assessor. Inspect plan gaps separately
    # from any additional admission and per-item findings.
    decision = assess(job, entry, directory)
    job.gaps = set(decision["gaps"])
    job.failures = set(decision["failures"])
    assert (job.finish() == 0) == decision["passed"]
    return decision


@pytest.mark.tlc
def test_plan_oracle(tmp_path: Path, eng_assembly: Path):
    output = tmp_path / "rows"
    expect_states(
        run_tlc(ROOT / "repo", tmp_path, "PlanOracle", "PlanOracle", trace=output),
        1436,
        branches=1,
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
        "extra",
    }
    for line in output.read_text().splitlines():
        scenario, passing, missing, failures = json.loads("[" + line[2:-2] + "]")
        remaining.remove(scenario)
        job = sample(eng_assembly, failure=scenario in ("failed", "failedPartial"))
        if scenario in ("framework", "failedPartial"):
            label = "native A.csproj [net10.0]"
            job.expansion.builds.pop(label)
            job.selections.pop(label)
            job.outcomes.pop(label)
            job.exits.pop(label)
            job.exits.pop("eng " + label)
            job.dotnet_executions.pop(label)
        if scenario == "helper":
            job.expansion.builds.pop("native Helper.csproj [net11.0]")
        if scenario == "isolated":
            job.exits.pop("pytest selection scopes/Price/tests")
        if scenario == "runtime":
            job.node_versions.pop()
            job.expansion.members.pop("26")
            job.expansion.commands.pop("node 26 Store")
            job.selections.pop("node 26 Store test")
            job.outcomes.pop("node 26 Store test")
            job.exits.pop("node 26 Store typecheck")
            job.exits.pop("eng node 26 Store typecheck")
            job.exits.pop("node 26 Store test")
            job.exits.pop("node 26 Store test:delivery")
            job.exits.pop("eng node 26 Store test")
            job.exits.pop("eng node 26 Store test:delivery")
        if scenario == "command":
            job.exits.pop("node 24 Store test:delivery")
        if scenario == "case":
            job.outcomes["models"].clear()
        if scenario == "extra":
            job.exit("message other", 0)
        if scenario == "exit":
            job.exits.pop("models")
        if scenario in ("attempt", "candidate", "payload"):
            job.plan = None
        result = reconcile(job, eng_assembly, tmp_path)
        assert (
            result["passed"],
            len(result["checks"]["scope"]["gaps"]),
            len(job.failures),
        ) == (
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
        ("IgnoreExtraExit", "ExactCoverage"),
    ],
)
def test_selection_fault(tmp_path: Path, fault: str, property_name: str):
    expect_invariant(
        run_tlc(ROOT / "repo", tmp_path, "PlanOracle", fault), property_name
    )


def test_plan_matches_workspace(eng_assembly: Path) -> None:
    actual = call(ROOT, eng_assembly, "plan", "--base", "HEAD")
    assert selection.same_inputs(actual["plan"]["inputs"], ci.discovery_inputs(ROOT))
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


@pytest.mark.parametrize("edit", ["import", "delete"])
def test_indirect_catalog_input(
    git_worktree: Path, eng_assembly: Path, edit: str
) -> None:
    root = git_worktree
    prepare(root)
    setting = "repo/verification/settings/Audience.pkl"
    write(root / setting, 'audience = "private"\n')
    if edit == "import":
        catalog = root / "repo/repoCatalog.pkl"
        write(
            catalog,
            catalog.read_text().replace(
                'primaryProject = "Spare.csproj"',
                'primaryProject = "Spare.csproj"; contracts { ["lib"] = import("verification/settings/Audience.pkl").audience }',
            ),
        )
        guide = root / "scopes/Spare/docs/README.md"
        write(guide, guide.read_text().replace("- component:", "- lib:"))
    base = commit(root)
    before = json.dumps(call(root, eng_assembly, "impact", "--snapshot")).encode()
    if edit == "import":
        write(root / setting, 'audience = "public"\n')
    else:
        (root / setting).unlink()
    head = commit(root)
    tree = git(root, "rev-parse", "HEAD^{tree}")
    merge = git(root, "commit-tree", tree, "-p", base, "-p", head, "-m", "candidate")
    git(root, "switch", "-q", "--detach", merge)
    paths = {}
    ci.review_scope(root, base, merge, inventory=paths)
    assert paths == {setting: "M" if edit == "import" else "D"}
    precise = call(root, eng_assembly, "impact", "--base", base, prior=before)
    changes = precise["impact"]["comparison"]["registrations"]
    if edit == "import":
        (delta,) = changes
        assert delta["before"]["contracts"] == {"lib": "private"}
        assert delta["after"]["contracts"] == {"lib": "public"}
    else:
        assert not changes

    request = dict(base=base, head=head, candidate=merge, attempt="catalog")
    reply = call(
        root,
        eng_assembly,
        "plan",
        "--base",
        base,
        "--head",
        head,
        "--candidate",
        merge,
        "--attempt",
        request["attempt"],
    )
    expected = ci.discovery_inputs(root)
    trace = call(root, eng_assembly, "verify", "trace")["trace"]
    selection.admit(json.dumps(reply).encode(), request, trace, paths, expected)
    current = reply["impact"]["current"]
    assert current["scopes"] == trace["observations"]["scopes"]
    assert {
        edge["root"] for edge in current["reasons"] if edge["reason"] == "catalog"
    } == {s["owner"]["root"] for s in current["scopes"]}
    current["reasons"] = [
        edge for edge in current["reasons"] if edge["reason"] != "catalog"
    ]
    with pytest.raises(ValueError, match="scope explanations"):
        selection.admit(json.dumps(reply).encode(), request, trace, paths, expected)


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
    write(root / "repo/scripts/extra.py", "# linked externally\n")
    project = "scopes/Spare/Spare.csproj"
    write(root / project, "<Project />\n")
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
        "duplicate-path",
        "changed",
        "unrelated-scope",
        "lost-decision",
        "lost-reason",
        "project-role",
        "lost-reference",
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
        current = response["impact"]["current"]
        if fault == "duplicate-path":
            response["plan"]["inputs"]["configurations"] *= 2
        if fault == "unrelated-scope":
            next(
                r
                for r in response["impact"]["changes"]
                if r["path"].endswith("new_test.py")
            )["after"]["owner"] = "."
        if fault == "project-role":
            assert project not in trace["observations"]["files"]
            site = next(
                r for r in response["impact"]["changes"] if r["path"] == project
            )
            assert site["after"]["owner"] == "scopes/Spare"
            site["after"] = {"role": "configuration", "guidance": []}
            response["impact"]["unknowns"].append("non-owner-input")
        if fault == "lost-decision":
            current["decisions"].clear()
        if fault == "lost-reason":
            current["reasons"].pop()
        if fault == "lost-reference":
            row = next(
                r
                for r in current["requirements"]
                if "repo/scripts/extra.py" in r["references"]
            )
            row["references"] = []
            row["reasons"].remove("reference")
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
        bad.select("independent", ["a"])
        bad.coverage("independent", ["a"], [("a", "failed")])
        saved = json.loads(bad.save(tmp_path / (fault + ".json"), request).read_bytes())
        assert "plan" not in saved and saved["gaps"] == ["plan"], fault
        assert saved["trace"] == trace and "independent a" in saved["failures"]
        assert ("plan" in saved["failures"]) == (fault == "exit")


def roots_changed(impact):
    return {s["owner"]["root"] for s in impact["current"]["scopes"]}


def test_dropped_expansion_keeps_failures(eng_assembly: Path, tmp_path: Path):
    job = sample(eng_assembly, failure=True)
    job.expansion.frameworks.pop("Helper.csproj")
    job.expansion.commands.pop("node 24 Store")
    job.expansion.members.pop("26")
    job.exits.pop("message " + SOURCE)
    job.exits.pop("python scopes/Price/tests")
    job.selections.pop("python scopes/Price/tests")
    job.outcomes.pop("python scopes/Price/tests")
    reconcile(job, eng_assembly, tmp_path)
    assert job.failures == {"files"}
    assert {
        "restore Helper.csproj",
        "node 24 Store commands",
        "node 26 members",
        f"message {SOURCE} exit",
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


@pytest.mark.parametrize(
    "suite", ["models", "node 24 Store test", "native A.csproj [net11.0]"]
)
@pytest.mark.parametrize("status", ["passed", "failed"])
def test_results_cannot_establish_selection(
    suite: str, status: str, tmp_path: Path, eng_assembly: Path
):
    job = sample(eng_assembly)
    job.selections.pop(suite)
    job.outcomes.pop(suite)
    assert job.exits[suite] == 0
    job.coverage(suite, ["read"], [("read", status)])
    reconcile(job, eng_assembly, tmp_path)
    report = json.loads(
        job.save(tmp_path / "late.json", {"attempt": "late"}).read_bytes()
    )
    assert report["outcomes"][suite]["read"] == [status]
    assert (suite + " read" in report["failures"]) == (status == "failed")
    assert suite not in report["selected"]
    assert suite + " selection" in report["gaps"] and job.finish() == 1


@pytest.mark.parametrize("extra", ["message other", "node 26 Store build"])
@pytest.mark.parametrize("code", [0, 1])
def test_extra_process_is_a_gap(
    extra: str, code: int, eng_assembly: Path, tmp_path: Path
):
    job = sample(eng_assembly)
    job.exit(extra, code)
    reconcile(job, eng_assembly, tmp_path)
    assert (extra in job.failures) == bool(code)
    assert job.gaps == {extra + " unexpected exit"}


@pytest.mark.parametrize("omit", [False, True])
def test_pytest_exit_cannot_replace_the_binding(
    eng_assembly: Path, omit: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    root = tmp_path / "probe"
    work = tmp_path / "job"
    root.mkdir()
    work.mkdir()
    (root / "pytest.ini").write_text("[pytest]\nmarkers = tlc\n")
    (root / "test_cases.py").write_text(
        "import pytest\ndef test_a(): pass\n@pytest.mark.tlc\ndef test_b(): pass\n"
    )
    driver = ci.Verdict()
    if omit:
        original = driver.select

        def selective(suite, cases):
            if suite != "models":
                original(suite, cases)

        monkeypatch.setattr(driver, "select", selective)
    ci.pytest_suites(root, work, driver, (eng_assembly, ci.build_info(eng_assembly)))
    saved = json.loads(
        driver.save(tmp_path / "log", {"attempt": "partial"}).read_bytes()
    )
    assert not saved["failures"] and saved["exits"] == {
        "pytest selection": 0,
        "pytest execution": 0,
        "repository": 0,
        "models": 0,
    }
    assert saved["outcomes"]["models"]["test_cases.py::test_b call"] == ["passed"]
    assert saved["outcomes"]["repository"]["test_cases.py::test_a call"] == ["passed"]
    assert ("models" in saved["selected"]) == (not omit)
    assert bool(driver.finish()) == omit


def test_unicode_discovery_order(
    git_worktree: Path, eng_assembly: Path, tmp_path: Path
) -> None:
    root = git_worktree
    base = prepare(root)
    for letter in ("\uff21", "\U00010400"):
        write(root / "repo/tests" / f"test_{letter}.py", "def test_item(): pass\n")
        write(root / "repo/verification" / f"model{letter}.cfg", "INIT Init\n")
    head = commit(root)
    tree = git(root, "rev-parse", "HEAD^{tree}")
    candidate = git(
        root, "commit-tree", tree, "-p", base, "-p", head, "-m", "candidate"
    )
    git(root, "switch", "-q", "--detach", candidate)
    request = {"base": base, "head": head, "candidate": candidate, "attempt": "unicode"}
    paths = {}
    ci.review_scope(root, base, candidate, inventory=paths)
    verdict = ci.Verdict()
    ci.observe_declarations(root, verdict)
    work = eng_assembly.parents[2]
    tool = ci.build_info(eng_assembly)
    ci.verify_trace(root, work, tool, verdict)
    ci.verify_plan(root, work, tool, verdict, request, paths)
    assert verdict.plan and not verdict.gaps
    assert len(verdict.plan["plan"]["inputs"]["configurations"]) == 2
    verdict.inputs["TLC configuration"] = verdict.inputs[
        "TLC configuration observed"
    ] = ci.discovery_inputs(root)["configurations"]
    verdict.ledger.history([head], True)
    decision = assess(verdict, eng_assembly, tmp_path, root=root, request=request)
    assert "TLC configuration plan" not in decision["gaps"]


@pytest.mark.parametrize(
    "extra", ["restore", "build", "member", "command", "isolated", "exit"]
)
def test_unrequested_observation(extra: str, eng_assembly: Path, tmp_path: Path):
    job = sample(eng_assembly)
    if extra == "restore":
        job.expansion.frameworks["NotPlanned.csproj"] = ["net11.0"]
        job.expansion.builds["native NotPlanned.csproj [net11.0]"] = "helper"
    if extra == "build":
        job.expansion.builds["native A.csproj [net8.0]"] = "helper"
    if extra == "member":
        job.expansion.members["28"] = ["Store"]
    if extra == "command":
        job.expansion.commands["node 26 Other"] = ["test"]
    if extra == "isolated":
        job.expansion.python["scopes/Other/tests"] = []
        job.exit("pytest selection scopes/Other/tests", 0)
        job.select("python scopes/Other/tests", ["read"])
        job.exit("python scopes/Other/tests", 0)
        job.coverage("python scopes/Other/tests", ["read"], [("read", "passed")])
    if extra == "exit":
        job.exit("files", 1)
        job.exit("files", 0)
    reconcile(job, eng_assembly, tmp_path)
    assert job.gaps and job.finish() == 1
    if extra == "exit":
        assert job.failures == {"files"}
        assert job.conflicting_exits == {"files": [0, 1]}


def test_unexpected_node_expansion(eng_assembly: Path, tmp_path: Path):
    job = sample(eng_assembly, conventional=False)
    assert job.plan
    inputs = job.plan["plan"]["inputs"]
    assert not inputs["nodeTests"]
    inputs["nodeWorkspace"] = False
    del job.tools["node"]
    reconcile(job, eng_assembly, tmp_path)
    assert job.gaps == {"unexpected node selection"} and not job.failures

    # Preserve the non-Node case and its other actual checks.
    job.node_versions.clear()
    job.node_executions.clear()
    job.node_titles.clear()
    job.node_setup.clear()
    job.ledger.node_runtimes.clear()
    job.ledger.node_listings.clear()
    job.expansion.members.clear()
    job.expansion.commands.clear()
    for table in (
        job.exits,
        job.selections,
        job.outcomes,
        job.inputs,
        job.ledger.codes,
        job.ledger.deliveries,
        job.ledger.references,
        job.ledger.selections,
        job.ledger.outcomes,
    ):
        for key in list(table):
            if key.startswith(("node ", "eng node ")):
                del table[key]
    # This second observation models a separate, freshly sealed job.
    job.gaps.clear()
    job.ledger.sections.clear()
    job.ledger.expansion.clear()
    job.ledger.inputs.clear()
    job.ledger.tools.clear()
    reconcile(job, eng_assembly, tmp_path)
    assert not job.gaps and not job.failures


@pytest.mark.parametrize("field", ["candidate", "attempt", "project"])
@pytest.mark.parametrize("project", [".", "scopes/Price/tests"])
def test_self_consistent_batch_for_another_job(
    project: str, field: str, eng_assembly: Path, tmp_path: Path
):
    job = sample(eng_assembly)
    job.pytest_executions[project]["order"][field] = "other"
    reconcile(job, eng_assembly, tmp_path)
    assert not job.failures
    assert job.gaps == {"pytest execution" + ("" if project == "." else " " + project)}
