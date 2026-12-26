"""ENG-017: observe both joins and the wave-specific authorization boundary."""

import hashlib
import json
from pathlib import Path

import pytest

from repo.scripts import ci, pytest_execution
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT
from scopes.eng.tests.test_enrollment import (
    CONFIG,
    EXTRA,
    FAMILY,
    SIBLING,
    override,
    sample,
)
from scopes.eng.tests.test_execution import ENG, MODEL, PLAIN, REGULAR, collect, execute

ROLES = ("repository", "independent", "models", "companion")


def assignment():
    return {
        "repository": [REGULAR],
        "independent": [PLAIN],
        "models": [MODEL, SIBLING],
        "companion": [EXTRA],
    }


def enable(root: Path) -> None:
    with (root / "pyproject.toml").open("a") as stream:
        stream.write("companion-tlc = " + json.dumps([FAMILY]) + "\n")


def prepare(base: Path, tool: Path, kind: str):
    root, work = base / "subject", base / "batch"
    root.mkdir(parents=True)
    sample(root)
    expected = assignment()
    if kind == "oldOnly":
        expected["independent"].extend(expected.pop("companion"))
    else:
        enable(root)
    (root / "fault").write_text("failure" if kind == "firstFailure" else kind)
    if kind == "failedPeer":
        (root / "fail").touch()
    if kind == "ok":
        (root / "barrier").touch()
    with (root / "conftest.py").open("a") as stream:
        stream.write("""
import time

@pytest.hookimpl(trylast=True)
def pytest_runtest_call(item):
    assert ("CI_ENG_LOG" in os.environ) == (SLOT in ("repository","models"))
    assert REPORT.parent.name == SLOT
    if "CI_ENG_LOG" in os.environ:
        assert Path(os.environ["CI_ENG_LOG"]) == REPORT.parents[2] / ("eng-" + SLOT + ".log")
    if SLOT != "repository":
        assert Path(os.environ["CI_TLC_REPORT"]) == REPORT.with_name("tlc.jsonl")
    if SLOT == "companion":
        assert item.funcargs["tmp_path"].parents[1] == REPORT.parent
        assert Path(item.config.getini("cache_dir")).parent == REPORT.parent
    if FAULT == "ok" and (SLOT == "companion" or item.name == "test_tlc_other"):
        assert Path("repository.done").exists() and Path("independent.done").exists()
        peer = "models" if SLOT == "companion" else "companion"
        Path(SLOT + ".started").touch(exist_ok=False)
        deadline = time.monotonic() + 30
        while not Path(peer + ".started").exists():
            assert time.monotonic() < deadline
            time.sleep(0.01)
    if item.name == "test_tlc_other":
        assert FAULT not in ("both", "failedModels")

if SLOT == "companion" and FAULT == "both":
    def pytest_runtest_logfinish():
        pytest.exit("Interrupted after last teardown", returncode=0)
""")
    order, env = collect(root, work, tool, expected=expected)
    env["CI_ENG_LOG"] = env["CI_TLC_REPORT"] = str(base / "leak")
    manifest = root / "pyproject.toml"
    assert (
        order["runtime"]["enrollmentHash"]
        == hashlib.sha256(manifest.read_bytes()).hexdigest()
    )
    if kind.startswith("blocked"):
        slot = {
            "blockedFirst": "independent",
            "blockedPeer": "companion",
            "blockedModels": "models",
        }[kind]
        (work / slot).mkdir()
    if kind == "drift":
        override(root)
    if kind == "changed":
        with manifest.open("a") as stream:
            stream.write("# same names, new bytes\n")
    slots = order["assignments"]
    if kind == "oldOnly":
        order["assignments"] = assignment()
    if kind == "mixedGrant":
        slots["companion"].append(slots["models"].pop())
    if kind == "wrongWave":
        slots["independent"].extend(slots.pop("companion"))
    if kind == "swapped":
        # Both roles are individually legal but disagree with actual discovery.
        slots["repository"], slots["models"] = slots["models"], slots["repository"]
    if kind == "subset":
        manifest.write_text(
            "[tool.eng]\nindependent-tlc = "
            + json.dumps([FAMILY])
            + "\ncompanion-tlc = "
            + json.dumps([FAMILY, FAMILY + "_other"])
            + "\n"
        )
    if kind in ("oldOnly", "wrongWave", "mixedGrant", "subset"):
        agree(root, work, order)
    return root, work, order, env


def agree(root, work, order):
    """Even agreeing caller-supplied lists and digest cannot grant a role."""
    selection = work / "selection.json"
    data = json.loads(selection.read_bytes())
    data["cases"] = [[c, s] for s, nodes in order["assignments"].items() for c in nodes]
    digest = hashlib.sha256((root / "pyproject.toml").read_bytes()).hexdigest()
    for doc in (order, data):
        doc["runtime"]["enrollmentHash"] = digest
    selection.write_text(json.dumps(data))


def refused(root, work, result):
    response = json.loads(result.stdout)
    assert result.returncode == 1 and "execution" not in response
    assert response["diagnostics"][0]["code"] == "invalid-execution"
    assert not (root / "issued").exists() and not (root / "ran").exists()
    assert list(work.iterdir()) == [work / "selection.json"]


def check_closure(work, order, proc, workers, masks):
    assert [[int(bool(w[k])) for w in workers] for k in ("failed", "gaps")] == masks, (
        masks,
        workers,
    )
    assert max(w["endedMs"] for w in workers[:2]) <= min(
        w["startedMs"] for w in workers[2:]
    )
    for w in workers:
        slot = w["slot"]
        assert w["ticket"] == order["invocation"] + ":" + slot
        if "launch" in w["gaps"]:
            assert "exit" not in w and not w["drained"]
            continue
        assert w["drained"]
        if not w["gaps"]:
            assert w["exit"] == int(w["failed"])
            assert w["session"]["runtime"] == order["runtime"]
            assert w["session"]["cases"] == order["assignments"][slot]
            assert w["session"]["ticket"] == w["ticket"]

    # Compare AdmitWorkers against the real receiver for each terminal row,
    # including a missing launch or a failed peer beside a missing finish.
    job = ci.Verdict()
    cases = json.loads((work / "selection.json").read_bytes())["cases"]
    assert pytest_execution.select(job, ".", cases) == order["assignments"]
    record = {"order": order, "exit": proc.returncode, "admitted": False}
    with job.checking("pytest execution"):
        pytest_execution.receive(job, work, record, proc.stdout)
    failures, gaps = masks
    assert record["admitted"] == (not any(gaps))
    assert [int(s in job.failures) for s in ROLES] == failures
    closed = record["closed"]
    assert isinstance(closed, dict)
    assert [int(s not in closed) for s in ROLES] == gaps
    assert job.exits == {w["slot"]: w["exit"] for w in workers if "exit" in w}


def check_effects(kind, root, work, workers):
    peer = workers[-1]
    if kind == "both":
        assert (
            workers[2]["exit"] == 1
            and peer["exit"] == 0
            and peer["gaps"] == ["session"]
            and "finish" not in peer["session"]
            and peer["session"]["returned"] == 0
            and peer["session"]["cases"] == [EXTRA]
        )
    if kind in ("failedModels", "both"):
        phases = (work / "models/phases.jsonl").read_text().splitlines()
        assert [
            (p["node"], p["status"])
            for p in map(json.loads, phases)
            if p["phase"] == "call"
        ] == [(MODEL, "failed"), (SIBLING, "passed")]
    if kind == "drift":
        assert [w["exit"] for w in workers[2:]] == [4, 4]
    if kind in ("blockedPeer", "drift"):
        assert not (root / "issued").exists()
    else:
        assert (root / "issued").read_text() == peer["ticket"]
    if kind == "ok":
        assert all((root / (s + ".started")).is_file() for s in ROLES)
        assert sorted((root / "ran").read_text().splitlines()) == sorted(ROLES[:3])
        assert not (work.parent / "leak").exists()
        journal = work / "companion/tlc.jsonl"
        assert (
            peer["configurationHash"]
            == hashlib.sha256(journal.read_bytes()).hexdigest()
        )
        assert [json.loads(v) for v in journal.read_text().splitlines()] == [
            [peer["ticket"], str(root / CONFIG), EXTRA]
        ] * 2


@pytest.mark.tlc
def test_companion_oracle(tmp_path: Path, eng_assembly: Path):
    trace = tmp_path / "observations"
    result = run_tlc(
        ENG,
        tmp_path,
        "CompanionOracle",
        "CompanionOracle",
        trace=trace,
        participants=(ROOT / "repo",),
    )
    expect_states(result, 1173, branches=1)
    assert "complete state space with 1173 total distinct states" in result.stdout
    assert "Finished checking temporal properties" in result.stdout
    denied = {"oldOnly", "wrongWave", "mixedGrant", "changed", "subset", "swapped"}
    accepted = set(
        "ok firstFailure blockedFirst blockedPeer blockedModels failedPeer failedModels both drift".split()
    )
    overlap = [[1, 1, 0, 0], [0, 0, 1, 1]]
    for line in trace.read_text().splitlines():
        row = json.loads(line.replace("<<", "[").replace(">>", "]"))
        if isinstance(row[0], int):
            overlap.remove(row)
            continue
        kind, status, *masks = row
        root, work, order, env = prepare(tmp_path / kind, eng_assembly, kind)
        proc = execute(root, order, env)
        if status == "refused":
            denied.remove(kind)
            refused(root, work, proc)
            continue
        accepted.remove(kind)
        doc = json.loads(proc.stdout)
        assert proc.returncode == int(status != "ok") and doc["status"] == status, (
            row,
            doc,
        )
        assert doc["execution"]["order"] == order
        rows = doc["execution"]["workers"]
        assert sorted(w["slot"] for w in rows) == sorted(ROLES)
        by_name = {w["slot"]: w for w in rows}
        workers = [by_name[s] for s in ROLES]
        check_closure(work, order, proc, workers, masks)
        check_effects(kind, root, work, workers)
    assert not denied and not accepted and not overlap


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault", ["ForgetWave", "RaceCompanion", "CloseBeforeDrain", "PublishWithoutPeer"]
)
def test_companion_fault(fault: str, tmp_path: Path):
    result = run_tlc(
        ENG, tmp_path, "CompanionOracle", fault, participants=(ROOT / "repo",)
    )
    expect_invariant(
        result, "ExactPair" if fault == "PublishWithoutPeer" else "Isolation"
    )


@pytest.mark.parametrize(
    "fault",
    [
        "builtin",
        "duplicate",
        "notList",
        "missingFirst",
        "noHash",
        "linked",
        "implicit",
        "split",
        "unapprovedPeer",
    ],
)
def test_no_companion_authority(tmp_path: Path, eng_assembly: Path, fault: str):
    root, work, order, env = prepare(tmp_path, eng_assembly, "refuse")
    manifest = root / "pyproject.toml"
    slots = order["assignments"]
    if fault == "missingFirst":
        slots["models"].extend(slots.pop("independent"))
    original = PLAIN.partition("[")[0]
    if fault == "builtin":
        slots["independent"], slots["companion"] = [EXTRA], [PLAIN]
    if fault in ("implicit", "split", "unapprovedPeer"):
        # Keep four nonempty slots and both additional families in the
        # original grant. Only the second-wave authorization differs.
        slots["models"].remove(SIBLING)
        if fault == "implicit":
            slots["independent"] = [SIBLING]
            slots["companion"].append(PLAIN)
        elif fault == "split":
            slots["independent"].append(SIBLING)
        else:
            slots["companion"].append(SIBLING)
    late = {
        "builtin": [original],
        "duplicate": [FAMILY, FAMILY],
        "notList": FAMILY,
        "implicit": [FAMILY],
        "split": [FAMILY, FAMILY + "_other"],
        "unapprovedPeer": [FAMILY],
    }
    if fault in late:
        manifest.write_text(
            "[tool.eng]\nindependent-tlc = "
            + json.dumps([FAMILY, FAMILY + "_other", original])
            + "\ncompanion-tlc = "
            + json.dumps(late[fault])
            + "\n"
        )
    if fault == "linked":
        manifest.symlink_to(manifest.rename(root / "alternate"))
    agree(root, work, order)
    if fault == "noHash":
        path = work / "selection.json"
        inventory = json.loads(path.read_bytes())
        for doc in (order, inventory):
            del doc["runtime"]["enrollmentHash"]
        path.write_text(json.dumps(inventory))
    refused(root, work, execute(root, order, env))


def test_companion_module(tmp_path: Path, eng_assembly: Path):
    """The ordered sibling imports the same file, hiding a lost module in the union."""
    root, work, order, env = prepare(tmp_path, eng_assembly, "module")
    with (root / "conftest.py").open("a") as stream:
        stream.write("""
@atexit.register
def lend():
    if SLOT == "companion":
        path = REPORT.with_name("session.json")
        data = json.loads(path.read_bytes())
        data["modules"] = [str(Path("repo/tests/test_ownership.py").absolute())]
        path.write_text(json.dumps(data))
""")
    result = execute(root, order, env)
    answer = json.loads(result.stdout)
    rows = {w["slot"]: w for w in answer["execution"]["workers"]}
    assert all(w["exit"] == 0 and w["drained"] for w in rows.values())
    inventory = json.loads((work / "selection.json").read_bytes())
    assert {p for w in rows.values() for p in w["session"]["modules"]} == set(
        inventory["modules"]
    )
    assert (
        rows["companion"]["session"]["modules"]
        == rows["repository"]["session"]["modules"]
    )
    assert result.returncode == 1 and answer["status"] == "incomplete", answer
    assert rows["companion"]["gaps"] == ["collection"]
    assert all(not w["gaps"] for k, w in rows.items() if k != "companion")
