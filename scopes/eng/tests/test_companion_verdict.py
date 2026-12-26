"""ENG-013/017: three model processes, a single set of logical phases."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from repo.tests.attempt import CASE, CONFIG, DIGEST, MODEL, PROJECT, assess, sample
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT
from scopes.eng.tests.test_assessment import coherent
from scopes.eng.tests.test_execution import ENG, PLAIN


def paired(tool: Path):
    """Closed observations, not issuance. The real grants are tested at execute."""
    job = sample(tool, references=True)
    assert job.trace
    batch = job.pytest_executions["."]
    order = batch["order"]
    order["runtime"]["enrollmentHash"] = DIGEST
    regular, models = batch["workers"]
    rows = batch["configurations"]["models"]
    # Distinct parameterized families. The companion's call used the
    # same configuration twice; the logical link still occurs only once.
    peer = rows[1][1]
    early = PLAIN
    module = early.partition("::")[0]
    job.inputs["pytest selection"].append(str(ROOT / module))
    job.expansion.python[""].append(module)
    assert job.plan
    job.plan["plan"]["inputs"]["pytestModules"].append(module)
    assert rows[0] == [CONFIG, MODEL] and rows[3] == rows[1]
    rows[2][1] = early
    slots = order["assignments"] = {
        "repository": order["assignments"]["repository"],
        "independent": [early],
        "models": [MODEL],
        "companion": [peer],
    }
    job.selections["models"] = [
        f"{case} {phase}"
        for case in (MODEL, peer, early)
        for phase in ("setup", "call", "teardown")
    ]
    job.outcomes["models"] = {item: ["passed"] for item in job.selections["models"]}
    batch["configurations"] = {
        "independent": [rows[2]],
        "models": [rows[0]],
        "companion": [rows[1], rows[3]],
    }
    batch["workers"] = []
    for slot, cases in slots.items():
        worker = deepcopy(regular if slot == "repository" else models)
        ticket = order["invocation"] + ":" + slot
        start = 0 if slot in ("repository", "independent") else 4
        worker.update(slot=slot, ticket=ticket, startedMs=start, endedMs=start + 4)
        worker["session"].update(
            ticket=ticket,
            cases=cases,
            modules=[str(ROOT / cases[0].partition("::")[0])],
        )
        batch["workers"].append(worker)
        batch["closed"][slot] = batch["closed"]["models"].copy()
        job.exits[slot] = 0
    file = peer.partition("::")[0]
    call = peer + " call"
    declaration = job.trace["requirements"][0]["declaration"]
    declaration.update(test=file, witness="test_assessment_fault", config=rows[1][0])
    job.requirements[0].update(
        declaration, checks={"models": [call]}, modelChecks={"models": [call]}
    )
    return job, batch


@pytest.mark.parametrize(
    "slot", ["repository", "models", "isolated", "independent", "companion"]
)
@pytest.mark.parametrize("damage", ["absent", "empty", "renamed"])
def test_required_assignment(
    slot: str, damage: str, tmp_path: Path, eng_assembly: Path
):
    """Keep the successful replies. Lose only an assignment before checkpoint."""
    if slot in ("independent", "companion"):
        job, batch = paired(eng_assembly)
        coherent(job)
        suite, process = "models", slot
    else:
        job = sample(eng_assembly)
        project = PROJECT if slot == "isolated" else "."
        batch = job.pytest_executions[project]
        suite = process = "python " + PROJECT if slot == "isolated" else slot
    slots = batch["order"]["assignments"]
    nodes = slots.pop(slot)
    if damage == "empty":
        slots[slot] = []
    if damage == "renamed":
        slots["other"] = nodes
    result = assess(job, eng_assembly, tmp_path)
    assert not result["checks"]["integrity"]["gaps"] and not result["failures"]
    assert not result["passed"] and process + " session" in result["gaps"]
    assert not result["scopeKnown"]
    assert suite + " selection" in result["checks"]["scope"]["gaps"]


@pytest.mark.tlc
def test_companion_verdict(tmp_path: Path, eng_assembly: Path):
    trace = tmp_path / "answers"
    result = run_tlc(
        ENG,
        tmp_path,
        "CompanionVerdict",
        "CompanionVerdict",
        trace=trace,
        participants=(ROOT / "repo",),
    )
    expect_states(result, 1544, branches=1)
    assert "complete state space with 1544 total distinct states" in result.stdout
    assert "Finished checking temporal properties" in result.stdout
    remaining = {"ok", "missing", "failed", "both"}
    for line in trace.read_text().splitlines():
        kind, known, passed, failed, gap = json.loads(
            line.replace("<<", "[").replace(">>", "]")
        )
        remaining.remove(kind)
        job, batch = paired(eng_assembly)
        if kind in ("failed", "both"):
            bad = "models" if kind == "both" else "companion"
            job.exits[bad] = job.exits["pytest execution"] = 1
            batch.update(status="failed", exit=1)
            worker = next(w for w in batch["workers"] if w["slot"] == bad)
            worker.update(failed=True, exit=1)
            worker["session"].update(finish=1, returned=1)
        if kind in ("missing", "both"):
            del job.exits["companion"]
        coherent(job)
        decision = assess(job, eng_assembly, tmp_path)
        assert not decision["checks"]["integrity"]["gaps"]
        assert (
            decision["scopeKnown"],
            decision["passed"],
            bool(decision["failures"]),
            bool(decision["gaps"]),
        ) == (bool(known), bool(passed), bool(failed), bool(gap)), (line, decision)
        if gap:
            assert "companion exit" in decision["checks"]["companion"]["gaps"]
        if failed:
            assert ("models" if kind == "both" else "companion") in decision["failures"]
    assert not remaining


@pytest.mark.tlc
def test_missing_companion_exit(tmp_path: Path):
    expect_invariant(
        run_tlc(
            ENG,
            tmp_path,
            "CompanionVerdict",
            "LoseCompanionExit",
            participants=(ROOT / "repo",),
        ),
        "ExactExits",
    )


@pytest.mark.parametrize("first", ["repository", "independent"])
@pytest.mark.parametrize("second", ["models", "companion"])
def test_wave_order(first: str, second: str, eng_assembly: Path, tmp_path: Path):
    job, batch = paired(eng_assembly)
    # Exactly one of the four inequalities is false.
    for w in batch["workers"]:
        if w["slot"] == first:
            w["endedMs"] = 5
        if w["slot"] in ("companion", "models") and w["slot"] != second:
            w["startedMs"] = 5
    coherent(job)
    result = assess(job, eng_assembly, tmp_path)
    assert not result["passed"] and result["gaps"] == ["pytest execution"]


@pytest.mark.parametrize(
    "fault",
    [
        "reverse",
        "module",
        "journal",
        "uses",
        "omit",
        "silent",
        "session",
        "ticket",
        "hash",
        "changed",
        "count",
    ],
)
def test_physical_binding(fault: str, eng_assembly: Path, tmp_path: Path):
    job, batch = paired(eng_assembly)
    workers = batch["workers"]
    regular, _, models, peer = workers
    if fault == "reverse":
        workers.reverse()
    if fault == "journal":
        # Keep the configuration link but name a different valid test.
        assert job.trace
        link = job.trace["requirements"][0]["declaration"]
        link.update(test=CASE.partition("::")[0], witness="test_one")
        job.requirements[0].update(link, checks={"repository": [CASE + " call"]})
    if fault in ("module", "journal"):
        # Preserve the complete project union but lend the module to a sibling.
        models["session"]["modules"].extend(peer["session"]["modules"])
        peer["session"]["modules"] = regular["session"]["modules"].copy()
    if fault == "uses":
        batch["configurations"]["models"].extend(
            batch["configurations"].pop("companion")
        )
    if fault == "silent":
        models["session"]["modules"].extend(peer["session"]["modules"])
        del job.exits["companion"]
        del batch["closed"]["companion"]
    if fault in ("omit", "silent"):
        workers.pop()
    if fault == "session":
        peer["session"]["cases"] = models["session"]["cases"]
    if fault == "ticket":
        peer["ticket"] = peer["session"]["ticket"] = models["ticket"]
    if fault == "hash":
        del batch["order"]["runtime"]["enrollmentHash"]
        for w in workers:
            del w["session"]["runtime"]["enrollmentHash"]
    coherent(job)
    if fault == "changed":
        peer["endedMs"] += 1
    if fault == "count":
        batch["configurations"]["companion"].pop()
    result = assess(job, eng_assembly, tmp_path)
    assert not result["failures"]
    assert result["scopeKnown"] == (fault != "omit")
    if fault == "omit":
        # This is the only session carrying the companion's module.
        assert result["checks"]["scope"]["gaps"] == ["pytest selection modules"]
        assert "pytest execution" in result["gaps"]
    assert result["passed"] == (fault == "reverse"), result
    if fault == "silent":
        # With neither response nor exit, only the sealed assignment
        # establishes the missing physical process.
        assert result["checks"]["companion"]["gaps"] == ["companion", "companion exit"]
        assert "pytest execution" in result["gaps"]
    if fault == "module":
        assert any(
            "test_assessment_fault" in g for g in result["checks"]["bindings"]["gaps"]
        )
    if fault == "journal":
        assert "companion session" in result["gaps"]
    if fault == "uses":
        assert "TLC binding" in result["gaps"]
    if fault == "count":
        assert "pytest execution references" in result["gaps"]
    if fault == "changed":
        assert "pytest execution" in result["gaps"]
