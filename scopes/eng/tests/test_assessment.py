"""ENG-013. Distinguish actual adjudication from transport and seal failures."""

import json
from collections import Counter
from pathlib import Path

import pytest

from repo.scripts import assessment, dotnet_setup
from repo.tests.attempt import (
    CASE,
    CONFIG,
    MODEL,
    OTHER,
    SOURCE,
    assess,
    invoke,
    packet,
    sample,
    seal,
)
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT, install_tool

ENG = ROOT / "scopes/eng"
SUITE = "repository"
ITEM = OTHER + " call"
NATIVE = "native A.csproj [net10.0]"
NODE = "node 24 Store test"


def coherent(job):
    """New observations sealed before submission, not corruption in transit."""
    for name in ("selections", "outcomes", "subtests"):
        setattr(
            job.ledger,
            name,
            {
                k: assessment.digest(assessment.encode(v))
                for k, v in getattr(job, name).items()
            },
        )
    job.ledger.codes = {name: [code] for name, code in job.exits.items()}
    job.ledger.deliveries = {
        k: assessment.digest(assessment.encode(v))
        for k, v in (job.dotnet_executions | job.node_executions).items()
    }
    job.ledger.references = {}
    job.ledger.sections["requirements"] = assessment.digest(
        assessment.encode(job.requirements)
    )
    for label, titles in job.node_titles.items():
        job.ledger.refer(label, titles)
    for label, locations in job.native_locations.items():
        job.ledger.refer(label, locations)
    for project, batch in job.pytest_executions.items():
        name = "pytest execution" if project == "." else "pytest execution " + project
        job.ledger.admit(name, batch["workers"])
        job.ledger.refer(name, batch["configurations"])


@pytest.mark.tlc
def test_assessment_oracle(tmp_path: Path, eng_assembly: Path):
    out = tmp_path / "observations"
    expect_states(
        run_tlc(
            ENG,
            tmp_path,
            "AssessmentOracle",
            "AssessmentOracle",
            trace=out,
            participants=(ROOT / "repo",),
        ),
        2534,
        branches=1,
    )
    remaining = set(
        "pass failure missing skipped repeat conflict extra extraFailure noExit badExit badAndMissing noMessage history noPlan lostSelection stale receipt manual unlinked".split()
    )
    for row in out.read_text().splitlines():
        kind, known, passed, failed, gap = json.loads("[" + row[2:-2] + "]")
        remaining.remove(kind)
        job = sample(eng_assembly)
        observed = job.outcomes[SUITE]
        if kind in ("failure", "badAndMissing"):
            observed[CASE + " call"] = ["failed"]
        if kind in ("missing", "badAndMissing", "lostSelection"):
            del observed[ITEM]
        if kind == "lostSelection":
            job.selections[SUITE].remove(ITEM)
        if kind == "repeat":
            observed[ITEM] = ["passed", "passed"]
        if kind == "skipped":
            observed[ITEM] = ["skipped"]
        if kind == "conflict":
            observed[ITEM] = ["failed", "passed"]
        if kind in ("extra", "extraFailure"):
            observed["unselected"] = ["failed" if kind == "extraFailure" else "passed"]
        if kind == "noExit":
            del job.exits[SUITE]
        if kind == "badExit":
            job.exits["files"] = 2
        if kind == "noMessage":
            job.expansion.commits.clear()
            del job.exits["message " + SOURCE]
        if kind == "history":
            job.ledger.full_history = False
        if kind == "noPlan":
            job.plan = None
        if kind == "stale":
            job.dotnet_executions[NATIVE]["order"]["attempt"] = "earlier"
        if kind == "receipt":
            del job.node_executions[NODE]["receipt"]
        if kind == "manual":
            job.requirements.pop()
        if kind == "unlinked":
            del job.pytest_executions["."]["closed"]["repository"]
        assert not job.failures and not job.gaps
        coherent(job)
        result = assess(job, eng_assembly, tmp_path)
        assert not result["checks"]["integrity"]["gaps"] or kind == "noPlan"
        assert (
            result["scopeKnown"],
            result["passed"],
            bool(result["failures"]),
            bool(result["gaps"]),
        ) == (bool(known), bool(passed), bool(failed), bool(gap)), (row, result)
        if kind == "noMessage":
            assert f"message {SOURCE} exit" in result["gaps"]
        if kind == "extraFailure":
            assert "repository unselected" in result["failures"]
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault", ["AssumeScope", "ForgetPartial", "MissExit", "TrustExtras", "LateAttempt"]
)
def test_assessment_fault(fault: str, tmp_path: Path):
    expect_invariant(
        run_tlc(
            ENG, tmp_path, "AssessmentOracle", fault, participants=(ROOT / "repo",)
        ),
        "ExactVerdict",
    )


@pytest.mark.parametrize(
    "fault",
    [
        "message",
        "case",
        "skipped",
        "conflict",
        "process",
        "receipt",
        "manual",
        "helper",
        "node",
        "tool",
        "trace",
        "model",
        "subtest",
    ],
)
def test_post_seal_loss(tmp_path: Path, eng_assembly: Path, fault: str):
    job = sample(eng_assembly, children=fault == "subtest")
    seal(job)
    if fault == "message":
        del job.exits["message " + job.expansion.commits.pop()]
    if fault == "case":
        for phase in ("setup", "call", "teardown"):
            item = OTHER + " " + phase
            job.selections[SUITE].remove(item)
            del job.outcomes[SUITE][item]
    if fault == "skipped":
        job.outcomes[SUITE][ITEM] = ["skipped"]
    if fault == "conflict":
        job.outcomes[SUITE][ITEM] = ["failed", "passed"]
    if fault == "process":
        job.exits["files"] = 1
    if fault == "receipt":
        del job.dotnet_executions[NATIVE]["receipt"]
    if fault == "manual":
        job.requirements.pop()
    if fault == "helper":
        job.dotnet_setup["Helper.csproj"]["targets"]["net11.0"]["build"]["hash"] = (
            "1" * 64
        )
    if fault == "node":
        job.node_setup["24"]["runtime"]["attempt"] = "other"
    if fault == "tool":
        job.inputs["eng build models"] = []
    if fault == "trace":
        assert job.trace is not None
        job.trace["guides"].clear()
    if fault == "model":
        job.requirements[0]["modelChecks"].clear()
    if fault == "subtest":
        job.subtests.clear()
    decision = assess(job, eng_assembly, tmp_path)
    assert not decision["passed"] and decision["gaps"]
    if fault == "conflict":
        assert SUITE + " " + ITEM in decision["failures"]
    if fault == "process":
        assert decision["failures"] == ["files"]


@pytest.mark.parametrize("state", ["mixed", "missing", "skipped", "extra"])
def test_children_and_exit_conflicts(state: str, tmp_path: Path, eng_assembly: Path):
    job = sample(eng_assembly)
    job.subtests[SUITE] = {ITEM: Counter(passed=1, failed=1)}
    if state == "missing":
        del job.outcomes[SUITE][ITEM]
    if state == "skipped":
        job.subtests[SUITE][ITEM]["skipped"] = 1
    job.ledger.subtests[SUITE] = assessment.digest(
        assessment.encode(job.subtests[SUITE])
    )
    if state == "extra":
        job.exit("unknown", 0)
        job.exit("unknown", 9)
        job.failures.clear()
        job.gaps.clear()
    result = assess(job, eng_assembly, tmp_path)
    assert SUITE + " " + ITEM in result["failures"]
    assert bool(result["gaps"]) == (state != "mixed")
    if state == "extra":
        assert (
            "unknown" in result["failures"]
            and "unknown conflicting exits" in result["gaps"]
        )


@pytest.mark.parametrize(
    "fault",
    ["ticket", "tool", "checkout", "subject", "duplicate", "previous", "replay"],
)
def test_reject_bad_assessment(fault: str, eng_assembly: Path, tmp_path: Path):
    job = sample(eng_assembly)
    order, body = packet(job, ROOT, eng_assembly)
    work = tmp_path / ("assessment-" + order["invocation"])
    raw = None
    if fault == "ticket":
        order["invocation"] = "old"
    if fault == "tool":
        order["assemblyHash"] = "0" * 64
    if fault == "checkout":
        order["checkout"] = str(tmp_path)
    if fault == "subject":
        body["request"]["attempt"] = "prior"
    if fault == "duplicate":
        raw = b'{"tools":{},' + assessment.encode(body)[1:]
    if fault == "previous":
        work.mkdir()
        (work / "decision.json").write_text("{}")
    if fault == "replay":
        assert invoke(ROOT, work, eng_assembly, order, body).returncode == 0
        (work / "decision.json").unlink()
    result = invoke(ROOT, work, eng_assembly, order, body, raw=raw)
    doc = json.loads(result.stdout)
    assert result.returncode == 1 and "assessment" not in doc
    assert doc["status"] in ("failed", "incomplete")


@pytest.mark.parametrize("project", ["", "scopes/Price/tests"])
def test_sealed_pytest_module_must_be_observed(
    project: str, eng_assembly: Path, tmp_path: Path
):
    job = sample(eng_assembly, failure=True)
    assert job.plan
    path = (project or "repo/tests") + "/test_omitted.py"
    job.expansion.python[project].append(path)
    job.plan["plan"]["inputs"]["pytestModules"].append(path)
    decision = assess(job, eng_assembly, tmp_path)
    assert not decision["scopeKnown"] and not decision["passed"]
    assert (
        decision["failures"] == ["files"]
        and not decision["checks"]["integrity"]["gaps"]
    )
    assert decision["gaps"] == [
        "pytest selection" + (" " + project if project else "") + " modules"
    ]


@pytest.mark.parametrize("stage", ["discovery", "worker", "other-project"])
def test_worker_modules_match_the_discovered_project(
    stage: str, eng_assembly: Path, tmp_path: Path
):
    job = sample(eng_assembly)
    name = "scopes/Price/tests"
    key = "pytest selection " + name
    worker = job.pytest_executions[name]["workers"][0]
    if stage == "discovery":
        job.inputs[key] = []
    elif stage == "worker":
        worker["session"]["modules"] = job.inputs["pytest selection"].copy()
    else:
        extra = job.inputs["pytest selection"][0]
        worker["session"]["modules"].append(extra)
        job.inputs[key].append(extra)
    coherent(job)
    result = assess(job, eng_assembly, tmp_path)
    assert not result["scopeKnown"] and not result["checks"]["integrity"]["gaps"]
    assert not result["failures"] and result["gaps"] == [key + " modules"]


@pytest.mark.parametrize("slot", ["repository", "models", "independent", "isolated"])
@pytest.mark.parametrize("missing", [False, True])
def test_python_witness_needs_its_own_session(
    slot: str, missing: bool, eng_assembly: Path, tmp_path: Path
):
    job = sample(eng_assembly, references=True, failure=missing)
    assert job.trace
    project = "scopes/Price/tests" if slot == "isolated" else "."
    batch = job.pytest_executions[project]
    case = CASE if slot == "repository" else MODEL
    suite = "repository" if slot == "repository" else "models"
    if slot == "isolated":
        case, suite = "test_read.py::test_read", "python " + project
    if slot == "independent":
        # Both model slots contribute to the same logical phase selection.
        from copy import deepcopy

        original = batch["workers"][1]
        worker = deepcopy(original)
        original["session"]["cases"].remove(MODEL)
        original["session"]["modules"].remove(str(ROOT / "repo/tests/test_example.py"))
        batch["order"]["runtime"]["enrollmentHash"] = "a" * 64
        worker.update(
            slot=slot,
            ticket=batch["order"]["invocation"] + ":" + slot,
            startedMs=0,
            endedMs=1,
        )
        worker["session"].update(
            ticket=worker["ticket"],
            runtime=batch["order"]["runtime"],
            cases=[MODEL],
            modules=[str(ROOT / "repo/tests/test_example.py")],
        )
        batch["workers"].append(worker)
        batch["order"]["assignments"][slot] = [MODEL]
        batch["closed"][slot] = batch["closed"]["models"].copy()
        batch["configurations"][slot] = [batch["configurations"]["models"].pop(0)]
        job.exit(slot, 0)
    worker = next(w for w in batch["workers"] if w["slot"] == slot)
    file = (Path(project) / case.partition("::")[0]).as_posix()
    assert str(ROOT / file) in worker["session"]["modules"]
    name = case.split("::")[-1]
    job.trace["requirements"][0]["declaration"].update(test=file, witness=name)
    job.requirements[0].update(
        test=file, witness=name, checks={suite: [case + " call"]}
    )
    if missing:
        worker["session"]["modules"] = [
            str(ROOT / "scopes/eng/tests/test_assessment.py")
        ]
        # The project-level check alone cannot see any of the shared losses.
        if project == ".":
            assert {
                p for w in batch["workers"] for p in w["session"]["modules"]
            } == set(job.inputs["pytest selection"])
    coherent(job)
    decision = assess(job, eng_assembly, tmp_path)
    assert not decision["checks"]["integrity"]["gaps"]
    assert decision["failures"] == (["files"] if missing else [])
    assert decision["passed"] != missing
    if missing:
        assert (
            f". TEST-001 test {file}::{name}" in decision["checks"]["bindings"]["gaps"]
        )


def test_sealed_plan_cannot_lose_a_node_file(eng_assembly: Path, tmp_path: Path):
    job = sample(eng_assembly)
    assert job.plan
    job.plan["plan"]["inputs"]["nodeTests"].append("Store/tests/omitted.test.ts")
    decision = assess(job, eng_assembly, tmp_path)
    assert not decision["passed"] and not decision["scopeKnown"]
    assert not decision["checks"]["integrity"]["gaps"] and not decision["failures"]
    assert set(decision["gaps"]) == {"node 24 test files", "node 26 test files"}


@pytest.mark.parametrize("fault", ["case", "roster", "compiler", "extra"])
def test_node_file_coverage_is_per_runtime(
    fault: str, eng_assembly: Path, tmp_path: Path
):
    job = sample(eng_assembly, failure=True)
    if fault == "roster":
        job.node_setup["24"]["members"][0]["tests"].clear()
    elif fault == "compiler":
        label = "node 24 Store typecheck"
        job.expansion.commands["node 24 Store"].remove("typecheck")
        job.node_setup["24"]["members"][0]["steps"].remove("typecheck")
        del job.node_executions[label]
        for key in (label, "eng " + label):
            del job.inputs[key]
            del job.exits[key]
    else:
        cases = ["other.test.ts::read"]
        if fault == "extra":
            cases.extend(job.selections[NODE])
        job.selections[NODE] = cases
        job.node_titles[NODE] = dict.fromkeys(cases, "read")
        job.outcomes[NODE] = {case: ["passed"] for case in cases}
        job.node_executions[NODE]["order"]["cases"] = cases.copy()
    coherent(job)
    decision = assess(job, eng_assembly, tmp_path)
    assert not decision["passed"] and not decision["scopeKnown"]
    assert (
        decision["failures"] == ["files"]
        and not decision["checks"]["integrity"]["gaps"]
    )
    assert decision["checks"]["scope"]["gaps"] == ["node 24 test files"]


@pytest.mark.parametrize("member", ["Store", "scopes/tests"])
@pytest.mark.parametrize("fault", ["ok", "missing-file", "missing-link", "other-file"])
def test_node_witness_per_member(
    member: str, fault: str, eng_assembly: Path, tmp_path: Path
):
    job = sample(eng_assembly, node_member=member)
    assert job.trace
    for key, path, witness in (
        ("NODE-001", "read.test.ts", "read"),
        ("NODE-002", "delivery.mjs", "test:delivery"),
    ):
        row = dict(
            owner=member,
            id=key,
            test=f"{member}/tests/{path}",
            witness=witness,
            requirement=key + ".md",
        )
        job.routes.append(row)
        job.bases[row["requirement"]] = ["rule.md"]
        job.trace["requirements"].append(
            dict(declaration=row.copy(), bases=["rule.md"])
        )
    job.requirements.clear()
    job.bind()
    assert not job.gaps
    assert job.requirements[-2]["checks"] == {
        f"node {v} {member} test": ["read.test.ts::read"] for v in ("24", "26")
    }
    assert job.requirements[-1]["checks"] == {
        f"node {v} {member} test:delivery": [] for v in ("24", "26")
    }
    label = f"node 26 {member} test:delivery"
    order = job.node_executions[label]["order"]
    if fault == "missing-file":
        del order["deliveryFile"]
    if fault == "other-file":
        order["deliveryFile"] = "tests/neighbor.mjs"
    if fault == "missing-link":
        del job.requirements[-2]["checks"][f"node 24 {member} test"]
    coherent(job)
    decision = assess(job, eng_assembly, tmp_path)
    assert not decision["checks"]["integrity"]["gaps"] and not decision["failures"]
    assert decision["passed"] == (fault == "ok")
    if fault != "ok":
        key = "NODE-001" if fault == "missing-link" else "NODE-002"
        assert any(
            gap.startswith(f"{member} {key} test ")
            for gap in decision["checks"]["bindings"]["gaps"]
        )


@pytest.mark.parametrize("title", ["read", "neighbor > read", None, "unrelated"])
def test_node_title_is_not_a_display_suffix(
    title: str | None, eng_assembly: Path, tmp_path: Path
):
    job = sample(eng_assembly)
    assert job.trace
    item = "read.test.ts::neighbor > read"
    links = {}
    for version in ("24", "26"):
        suite = f"node {version} Store test"
        links[suite] = [item]
        job.node_executions[suite]["order"]["cases"] = [item]
        job.selections[suite] = [item]
        job.outcomes[suite] = {item: ["passed"]}
        job.node_titles[suite] = {item: "read"}
    if title is None:
        del job.node_titles[NODE]
    else:
        job.node_titles[NODE][item] = title
    # Supply the same claimed links even when the true title changed.
    row = dict(
        owner="Store",
        id="NODE-001",
        test="Store/tests/read.test.ts",
        witness="read",
        requirement="read.md",
    )
    job.bases["read.md"] = ["rule.md"]
    job.trace["requirements"].append(dict(declaration=row, bases=["rule.md"]))
    job.requirements.append(dict(**row, checks=links, modelChecks={}))
    coherent(job)
    decision = assess(job, eng_assembly, tmp_path)
    assert not decision["checks"]["integrity"]["gaps"] and not decision["failures"]
    assert decision["passed"] == (title == "read")
    if title != "read":
        assert (
            "Store NODE-001 test Store/tests/read.test.ts::read"
            in decision["checks"]["bindings"]["gaps"]
        )


def test_installed_assessment(tmp_path: Path):
    installed = install_tool(
        ROOT, tmp_path / "installed", Path("scopes/eng/src/eng.csproj"), "eng"
    )
    (entry,) = installed.parent.rglob("eng.dll")
    for failing in (False, True):
        job = sample(entry, failure=failing)
        order, body = packet(job, ROOT, entry)
        work = tmp_path / ("assessment-" + order["invocation"])
        result = invoke(ROOT, work, entry, order, body, installed=installed)
        decision = json.loads(result.stdout)["assessment"]
        assert decision["passed"] is not failing and result.returncode == int(failing)
        assert (
            decision["failures"] == (["files"] if failing else [])
            and not decision["gaps"]
        )


@pytest.mark.parametrize(
    "fault", ["neighbour", "phase", "runtime", "lostReference", "testWithoutCommand"]
)
def test_bound_observations_only(fault: str, eng_assembly: Path, tmp_path: Path):
    job = sample(eng_assembly)
    if fault == "neighbour":
        job.requirements[0]["checks"][SUITE] = [ITEM]
    if fault == "phase":
        job.requirements[0]["checks"][SUITE] = [CASE + " setup"]
    if fault == "runtime":
        job.requirements[0]["checks"] = {NODE: ["read.test.ts::read"]}
    if fault == "lostReference":
        del job.dotnet_executions[NATIVE]["receipt"]["outputHash"]
    if fault == "testWithoutCommand":
        job.dotnet_executions[NATIVE]["receipt"]["command"] = []
    coherent(job)
    decision = assess(job, eng_assembly, tmp_path)
    assert not decision["passed"] and decision["gaps"] and not decision["failures"]
    assert not decision["checks"]["integrity"]["gaps"]


@pytest.mark.parametrize(
    "fault",
    [
        "siblingCommand",
        "wrongDiscovery",
        "invocation",
        "clone",
        "missingProgram",
        "noListing",
        "otherListing",
        "changedOutput",
    ],
)
def test_admission_before_checkpoint(fault: str, eng_assembly: Path, tmp_path: Path):
    """Lose or change a native fact between receipt validation and stage closure."""
    job = sample(eng_assembly)
    native = job.dotnet_executions[NATIVE]
    sibling = job.dotnet_executions["native A.csproj [net11.0]"]
    command = job.node_executions[NODE]
    runtime = job.node_setup["24"]["runtime"]
    assert runtime is command["order"]["runtime"]
    if fault == "siblingCommand":
        native["receipt"]["command"] = sibling["receipt"]["command"].copy()
    if fault == "wrongDiscovery":
        native["order"]["listCommand"] = sibling["order"]["listCommand"].copy()
    if fault == "invocation":
        del runtime["invocation"]
    if fault == "clone":
        del runtime["checkout"]
    if fault == "missingProgram":
        del runtime["pnpm"]["digest"]
    if fault == "noListing":
        del command["order"]["listingHash"]
    if fault == "otherListing":
        command["order"]["listingHash"] = "1" * 64
    if fault == "changedOutput":
        command["receipt"]["outputHash"] = "2" * 64
    assert not job.gaps and not job.failures
    decision = assess(job, eng_assembly, tmp_path)
    assert not decision["passed"] and not decision["failures"]
    assert (
        "eng " + (NATIVE if fault in ("siblingCommand", "wrongDiscovery") else NODE)
        in decision["gaps"]
    )
    assert not decision["checks"]["integrity"]["gaps"]

    if fault == "changedOutput":
        # Only the admission seal knows the verified native bytes.
        return
    # Also require the cross-reference itself: even a freshly sealed
    # delivery cannot identify another assembly, clone or listing.
    coherent(job)
    if fault in ("invocation", "clone", "missingProgram"):
        job.ledger.node_runtimes["24"] = assessment.digest(assessment.encode(runtime))
    result = assess(job, eng_assembly, tmp_path)
    assert not result["passed"] and result["gaps"] and not result["failures"]
    assert not result["checks"]["integrity"]["gaps"]


@pytest.mark.parametrize("fault", ["ok", "runtime", "timing", "overlap", "subtest"])
def test_worker_facts_before_checkpoint(fault: str, eng_assembly: Path, tmp_path: Path):
    job = sample(eng_assembly, children=True)
    workers = job.pytest_executions["."]["workers"]
    assert job.subtests[SUITE][ITEM] == {"passed": 2}
    if fault == "runtime":
        del workers[0]["session"]["runtime"]["executable"]
    if fault == "timing":
        del workers[0]["endedMs"]
    if fault == "overlap":
        workers[1]["startedMs"] = workers[0]["startedMs"]
    if fault == "subtest":
        job.subtests[SUITE][ITEM]["passed"] -= 1
    result = assess(job, eng_assembly, tmp_path)
    assert result["passed"] == (fault == "ok") and not result["failures"]
    assert bool(result["gaps"]) == (fault != "ok")
    if fault in ("runtime", "timing", "overlap"):
        coherent(job)
        assert "pytest execution" in assess(job, eng_assembly, tmp_path)["gaps"]


def test_repeated_model_observation(eng_assembly: Path, tmp_path: Path):
    job = sample(eng_assembly)
    actual = job.pytest_executions["."]["configurations"]["models"]
    actual.append([CONFIG, MODEL])
    job.model_cases[CONFIG].append(("models", MODEL + " call"))
    job.requirements.clear()
    job.bind()
    coherent(job)
    decision = assess(job, eng_assembly, tmp_path)
    assert decision["passed"] and not decision["gaps"]
    assert actual == [[CONFIG, MODEL], [CONFIG, MODEL]]
    assert job.requirements[0]["modelChecks"] == {"models": [MODEL + " call"]}


@pytest.mark.parametrize(
    "change",
    ["ok", "missing", "emptyString", "added", "buildHash", "command", "restore"],
)
def test_setup_retention(change: str, eng_assembly: Path, tmp_path: Path):
    job = sample(eng_assembly)
    setup = job.dotnet_setup["Helper.csproj"]
    helper = setup["targets"]["net11.0"]
    assert helper["inputs"] == []
    if change == "missing":
        del helper["inputs"]
    if change == "emptyString":
        helper["inputs"] = [""]
    if change == "added":
        # A genuine input of the other targets, already in the union.
        helper["inputs"] = ["tests/Case.cs"]
    if change == "buildHash":
        helper["build"]["hash"] = "7" * 64
    if change == "command":
        del helper["build"]["command"]
    if change == "restore":
        setup["restore"]["command"][-1] = "-target:Build"
    decision = assess(job, eng_assembly, tmp_path)
    assert decision["passed"] == (change == "ok") and not decision["failures"]
    if change != "ok":
        assert any("Helper.csproj" in g for g in decision["gaps"])
    if change in ("missing", "emptyString", "command"):
        job.ledger.setups["native Helper.csproj [net11.0]"] = dotnet_setup.fingerprint(
            helper
        )
        assert (
            "native Helper.csproj [net11.0] build"
            in assess(job, eng_assembly, tmp_path)["gaps"]
        )


@pytest.mark.parametrize(
    "change",
    [
        "complete",
        "conditional",
        "reordered",
        "row",
        "duplicate",
        "target",
        "map",
        "incomplete",
        "blank",
        "outside",
        "unrelated",
    ],
)
def test_all_native_witness_rows(change: str, eng_assembly: Path, tmp_path: Path):
    """Reconcile freshly sealed claims, not just mutations after binding."""
    job = sample(eng_assembly, references=True)
    links = job.requirements[-1]["checks"]
    sibling = job.native_locations[NATIVE]["write"]
    if change == "conditional":
        # The file compiles twice, but only one target reports this method.
        job.native_locations[NATIVE]["read"]["method"] = "other"
        del links[NATIVE]
    elif change == "incomplete":
        del job.native_locations[NATIVE]["write"]
    elif change == "blank":
        sibling["method"] = " "
    elif change == "outside":
        sibling["file"] = "Other.cs"
    else:
        if change != "unrelated":
            sibling["method"] = "read"
        if change != "row":
            links[NATIVE].append("write")
        if change == "reordered":
            links[NATIVE].reverse()
        if change == "duplicate":
            links[NATIVE].append("read")
        if change in {"target", "map"}:
            del links[NATIVE]
        if change == "map":
            del job.native_locations[NATIVE]
    coherent(job)
    decision = assess(job, eng_assembly, tmp_path)
    valid = change in {"complete", "conditional", "reordered"}
    assert decision["passed"] is valid and not decision["failures"]
    assert not decision["checks"]["integrity"]["gaps"]
    assert bool(decision["checks"]["bindings"]["gaps"]) == (not valid)


@pytest.mark.parametrize("field", ["file", "method"])
def test_unreadable_native_source(field: str, eng_assembly: Path, tmp_path: Path):
    """An unpaired JSON surrogate in a sibling must not cancel the decision."""
    job = sample(eng_assembly, references=True)
    job.native_locations[NATIVE]["write"][field] = "\ud800"
    job.outcomes[NATIVE]["write"] = ["failed"]
    coherent(job)
    decision = assess(job, eng_assembly, tmp_path)
    assert not decision["passed"] and not decision["checks"]["integrity"]["gaps"]
    assert decision["failures"] == [NATIVE + " write"]
    assert decision["checks"]["bindings"]["gaps"] == [NATIVE + " source locations"]


@pytest.mark.parametrize(
    "fault", ["ok", "sibling", "lostRepeat", "source", "lostWitness"]
)
def test_projected_links(fault: str, eng_assembly: Path, tmp_path: Path):
    job = sample(eng_assembly, references=True)
    rows = job.pytest_executions["."]["configurations"]["models"]
    assert len(rows) == 4 and rows[1] == rows[3] and rows[1][1] != rows[2][1]
    assert not any(route.get("config") == rows[1][0] for route in job.routes)
    if fault == "sibling":
        rows[1][1] = rows[2][1]
    if fault == "lostRepeat":
        rows.pop()
    if fault == "source":
        del job.native_locations[NATIVE]["write"]
    if fault == "lostWitness":
        links = job.requirements[-1]["checks"]
        assert len(links) == 2 and links.pop(NATIVE) == ["read"]
    decision = assess(job, eng_assembly, tmp_path)
    assert not job.failures and not job.gaps
    assert decision["passed"] == (fault == "ok") and not decision["failures"]
    assert bool(decision["gaps"]) == (fault != "ok")
