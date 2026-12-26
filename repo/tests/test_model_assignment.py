"""PLATFORM-010: native fixture identity and physical-to-logical attribution."""

import hashlib
import json
from pathlib import Path

import pytest

from repo.scripts import ci, pytest_execution
from repo.tests.ci_pytest import enrollment
from repo.tests.worktrees import ROOT
from scopes.eng.tests.test_companion import ROLES, assignment, enable, prepare
from scopes.eng.tests.test_enrollment import (
    CONFIG,
    EXTRA,
    FAMILY,
    SIBLING,
    override,
    sample,
)
from scopes.eng.tests.test_execution import MODEL, PLAIN, REGULAR, execute


def test_model_assignment(
    git_worktree: Path,
    eng_assembly: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = git_worktree
    sample(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    # Explicit enrollment is necessary, not sufficient.
    # Only one additional family actually meets the native requirements.
    families = [FAMILY]
    ordered = {MODEL, SIBLING}
    regular = {REGULAR}
    for i, (marker, arg, definition) in enumerate(
        [
            ("", "", ""),
            (
                "@pytest.mark.tlc",
                ", indirect=True",
                "@pytest.fixture\ndef value(request): return request.param",
            ),
            (
                "@pytest.mark.tlc",
                "",
                "@pytest.fixture\ndef tmp_path(tmp_path_factory): return tmp_path_factory.mktemp('replacement')",
            ),
            (
                "@pytest.mark.tlc",
                "",
                "@pytest.fixture\ndef tmp_path_factory(tmp_path_factory): return tmp_path_factory",
            ),
            (
                "@pytest.mark.tlc",
                "",
                "@pytest.fixture\ndef eng_assembly(): return 1\n@pytest.fixture(autouse=True)\ndef hidden(eng_assembly): pass",
            ),
            (
                "@pytest.mark.tlc",
                "",
                "@pytest.fixture(autouse=True)\ndef shared(): pass",
            ),
        ]
    ):
        file = f"scopes/Example/tests/test_peer{i}.py"
        (root / file).write_text(f"""import os,pytest
{definition}
{marker}
@pytest.mark.parametrize("value",[1]{arg})
def test_extra(value,tmp_path):
    assert "CI_ENG_LOG" in os.environ
""")
        family = file + "::test_extra"
        families.append(family)
        (ordered if marker else regular).add(family + "[1]")
    # The same function name in a different, unlisted module isn't a grant.
    file = "scopes/Other/tests/test_other.py"
    (root / file).parent.mkdir(parents=True)
    (root / file).write_text("""import pytest

@pytest.mark.tlc
@pytest.mark.parametrize("value", [1])
def test_extra(value, tmp_path): pass
""")
    ordered.add(file + "::test_extra[1]")
    file = "scopes/Example/tests/test_plain.py"
    (root / file).write_text("""import pytest

@pytest.mark.tlc
def test_extra(tmp_path): pass
""")
    families.append(file + "::test_extra")
    ordered.add(families[-1])
    manifest = root / "pyproject.toml"
    manifest.write_text("[tool.eng]\nindependent-tlc = " + json.dumps(families) + "\n")
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, (eng_assembly, ci.build_info(eng_assembly)))
    batch = job.pytest_executions["."]
    slots = batch["order"]["assignments"]
    assert not job.gaps and not job.failures and batch["admitted"]
    assert set(slots["repository"]) == regular
    assert set(slots["independent"]) == {PLAIN, EXTRA}
    assert set(slots["models"]) == ordered
    assert (
        batch["order"]["runtime"]["enrollmentHash"]
        == hashlib.sha256(manifest.read_bytes()).hexdigest()
    )
    for label, tests in (("repository", regular), ("models", ordered | {PLAIN, EXTRA})):
        phases = {
            node + " " + phase
            for node in tests
            for phase in ("setup", "call", "teardown")
        }
        assert set(job.selections[label]) == phases
        assert job.outcomes[label] == {p: ["passed"] for p in phases}


@pytest.mark.parametrize("supervised", [True, False])
def test_independent_result(
    supervised: bool,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = git_worktree
    sample(root)
    (root / "fail").touch()
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    tool = None
    if supervised:
        tool = (eng_assembly, ci.build_info(eng_assembly))
    else:
        (root / "diagnose").touch()
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, tool)
    batch = job.pytest_executions["."]
    assert batch["admitted"] is supervised
    ticket = batch["order"]["invocation"] + ":independent"
    assert (root / "issued").read_text() == ticket
    assert (
        job.exits["independent"] == 1
        and job.exits["models"] == job.exits["repository"] == 0
    )
    assert job.outcomes["models"][EXTRA + " call"] == ["failed"]
    assert job.outcomes["models"][SIBLING + " call"] == ["passed"]
    assert job.failures == {"independent", "models " + EXTRA + " call"} | (
        {"pytest execution"} if supervised else set()
    )
    if supervised:
        assert not job.gaps
        assert batch["configurations"] == {"independent": [[CONFIG, EXTRA]] * 2}
        assert job.model_cases[CONFIG] == [("models", EXTRA + " call")] * 2
    else:
        assert "pytest execution" in job.gaps and "pytest execution" not in job.exits
        assert not batch["configurations"]


@pytest.mark.parametrize(
    "bad", ["link", "duplicate", "pattern", "parameter", "string", "key"]
)
def test_invalid_approval(bad: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "pyproject.toml"
    assert enrollment() == (frozenset(), frozenset(), None)
    values = {
        "duplicate": [FAMILY, FAMILY],
        "pattern": [FAMILY + "*"],
        "parameter": [EXTRA],
        "string": FAMILY,
    }.get(bad, [FAMILY])
    path.write_text("[tool.eng]\nindependent-tlc = " + json.dumps(values) + "\n")
    if bad == "link":
        path.symlink_to(path.rename(tmp_path / "linked.toml"))
    if bad == "key":
        with path.open("a") as out:
            print("independent-tlc = []", file=out)
    with pytest.raises(pytest.UsageError):
        enrollment()


@pytest.mark.parametrize("mode", ["normal", "failed", "diagnose", "lost"])
def test_companion_assignment(
    mode: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = git_worktree
    sample(root)
    enable(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    tool = (eng_assembly, ci.build_info(eng_assembly))
    if mode != "normal":
        (root / "fail").touch()
    if mode == "diagnose":
        (root / "diagnose").touch()
        tool = None
    if mode == "lost":
        exchange = pytest_execution.exchange

        def lose(*args):
            exchange(*args)
            raise OSError("Lost after dispatch")

        monkeypatch.setattr(pytest_execution, "exchange", lose)
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, tool)
    batch = job.pytest_executions["."]
    assert batch["order"]["assignments"] == assignment()
    assert (root / "issued").read_text() == batch["order"]["invocation"] + ":companion"
    assert sorted((root / "ran").read_text().splitlines()) == sorted(ROLES[:3])
    assert job.outcomes["models"][SIBLING + " call"] == ["passed"]
    assert job.outcomes["models"][EXTRA + " call"] == [
        "passed" if mode == "normal" else "failed"
    ]
    assert set(job.selections) == {"repository", "models"}
    assert job.selections["models"] == [
        f"{node} {phase}"
        for node in (PLAIN, MODEL, EXTRA, SIBLING)
        for phase in ("setup", "call", "teardown")
    ]
    if mode != "normal":
        assert "models " + EXTRA + " call" in job.failures
    if mode == "lost":
        assert batch["exit"] == 1 and len(job.exits) == 2
        assert not batch["admitted"] and "pytest execution" in job.gaps
        assert not batch["configurations"]
        return
    assert (
        job.exits["repository"] == job.exits["independent"] == job.exits["models"] == 0
    )
    assert job.exits["companion"] == int(mode != "normal")
    if mode == "diagnose":
        assert (root / "ran").read_text().splitlines() == list(ROLES[:3])
        assert not batch["admitted"] and not batch["configurations"]
        assert "pytest execution" in job.gaps and "pytest execution" not in job.exits
    else:
        assert not job.gaps and batch["admitted"]
        assert job.failures == (
            {"companion", "pytest execution", "models " + EXTRA + " call"}
            if mode == "failed"
            else set()
        )
        assert batch["configurations"] == {"companion": [[CONFIG, EXTRA]] * 2}
        assert job.model_cases[CONFIG] == [("models", EXTRA + " call")] * 2


@pytest.mark.parametrize("mode", ["empty", "ineligible", "refused"])
def test_no_late_peer(
    mode: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = git_worktree
    sample(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    manifest = root / "pyproject.toml"
    if mode == "empty":
        with manifest.open("a") as stream:
            stream.write("companion-tlc = []\n")
    else:
        enable(root)
    if mode == "ineligible":
        override(root)
    if mode == "refused":
        start = pytest_execution.start

        def change(*args):
            with manifest.open("a") as stream:
                stream.write("# after selection\n")
            return start(*args)

        monkeypatch.setattr(pytest_execution, "start", change)
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, (eng_assembly, ci.build_info(eng_assembly)))
    batch = job.pytest_executions["."]
    if mode == "refused":
        assert batch["order"]["assignments"] == assignment()
        assert not batch["admitted"] and "pytest execution" in job.gaps
        assert job.exits == {"pytest selection": 0, "pytest execution": 1}
        assert not (root / "ran").exists() and not (root / "issued").exists()
        assert not any((tmp_path / "python-0" / s).exists() for s in ROLES)
        return
    assert not job.gaps and not job.failures and batch["admitted"]
    assert sorted(w["slot"] for w in batch["workers"]) == sorted(ROLES[:3])
    expected = "models" if mode == "ineligible" else "independent"
    assert (root / "issued").read_text() == batch["order"][
        "invocation"
    ] + ":" + expected
    assert batch["configurations"] == {expected: [[CONFIG, EXTRA]] * 2}


def test_no_partial_pair():
    cases = [[node, slot] for slot, group in assignment().items() for node in group]
    for missing in ROLES[:3]:
        with pytest.raises(ValueError, match="four pytest slots"):
            pytest_execution.select(
                ci.Verdict(), ".", [r for r in cases if r[1] != missing]
            )
    with pytest.raises(ValueError, match="Ambiguous"):
        pytest_execution.select(ci.Verdict(), "example/tests", [[EXTRA, "companion"]])


def test_both_joins(tmp_path: Path, eng_assembly: Path):
    root, work, order, env = prepare(tmp_path, eng_assembly, "receiver")
    response = execute(root, order, env)
    assert response.returncode == 0
    for fault in ("reverse", "missing", "ticket", "duplicate", "incomplete", "cross"):
        answer = json.loads(response.stdout)
        rows = answer["execution"]["workers"]
        rows.sort(key=lambda w: ROLES.index(w["slot"]))
        if fault == "missing":
            rows.pop()
        if fault == "duplicate":
            rows[-1] = rows[-2]
        if fault == "ticket":
            rows[-1]["ticket"] = rows[-2]["ticket"]
        if fault == "incomplete":
            rows[-1]["drained"] = False
        if fault == "cross":
            rows[-1]["session"]["cases"] = rows[-2]["session"]["cases"]
        job = ci.Verdict()
        record = {"order": order, "admitted": False, "exit": 0}
        rows.reverse()
        with job.checking("pytest execution"):
            pytest_execution.receive(job, work, record, json.dumps(answer).encode())
        assert record["admitted"] == (fault == "reverse")
        assert bool(job.gaps) == (fault != "reverse")
    for first in ROLES[:2]:
        for second in ROLES[2:]:
            answer = json.loads(response.stdout)
            for w in answer["execution"]["workers"]:
                slot = w["slot"]
                if slot in ROLES[:2]:
                    w.update(startedMs=0, endedMs=5 if slot == first else 4)
                else:
                    w.update(startedMs=4 if slot == second else 5, endedMs=7)
            with pytest.raises(ValueError, match="Overlapping"):
                pytest_execution.receive(
                    ci.Verdict(),
                    work,
                    {"order": order, "exit": 0},
                    json.dumps(answer).encode(),
                )


def test_late_child_survives_peer_gap(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = git_worktree
    sample(root)
    enable(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    filename = "repo/tests/test_ownership.py"
    with (root / filename).open("a") as stream:
        stream.write("""
@pytest.mark.tlc
def test_children(subtests):
    with subtests.test(): assert True
    with subtests.test(): assert False
""")
    project = pytest_execution.observations

    def damage(job, work, record, configs, used):
        assert record["admitted"]
        child = work / "models/phases.jsonl"
        rows = child.read_bytes().splitlines(True)
        child.write_bytes(b"".join(row for row in rows if not json.loads(row)["child"]))
        (work / "companion/tlc.jsonl").unlink()
        project(job, work, record, configs, used)

    monkeypatch.setattr(pytest_execution, "observations", damage)
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, (eng_assembly, ci.build_info(eng_assembly)))
    call = filename + "::test_children call"
    assert job.exits["models"] == 1 and job.exits["companion"] == 0
    assert job.outcomes["models"][call] == ["failed"]
    assert job.outcomes["models"][EXTRA + " call"] == ["passed"]
    assert job.subtests["models"][call] == {"passed": 1, "failed": 1}
    assert "models " + call in job.failures
    assert {
        "models . changed phase journal",
        "TLC configuration report",
        "TLC configuration " + CONFIG,
    } <= job.gaps
    assert not job.model_cases and not job.pytest_executions["."]["admitted"]


def test_lent_companion_module(tmp_path: Path, eng_assembly: Path):
    root, work, order, env = prepare(tmp_path, eng_assembly, "receiver")
    response = execute(root, order, env)
    assert response.returncode == 0
    answer = json.loads(response.stdout)
    rows = {w["slot"]: w for w in answer["execution"]["workers"]}
    session = rows["companion"]["session"]
    assert set(session["modules"]) <= set(rows["models"]["session"]["modules"])
    session["modules"] = rows["repository"]["session"]["modules"]
    # Even mutually consistent delivery and terminal file are insufficient.
    (work / "companion/session.json").write_text(json.dumps(session))
    job = ci.Verdict()
    record = {"order": order, "admitted": False, "exit": 0}
    with job.checking("pytest execution"):
        pytest_execution.receive(job, work, record, json.dumps(answer).encode())
    assert not record["admitted"] and "companion session" in job.gaps
    closed = record["closed"]
    assert isinstance(closed, dict) and set(closed) == set(ROLES[:3])


@pytest.mark.parametrize(
    "fault", ["duplicate", "subset", "original", "pattern", "parameter", "string"]
)
def test_invalid_companion_manifest(
    fault: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.chdir(tmp_path)
    original = PLAIN.partition("[")[0]
    late = {
        "duplicate": [FAMILY, FAMILY],
        "subset": [FAMILY + "_other"],
        "original": [original],
        "pattern": [FAMILY + "*"],
        "parameter": [EXTRA],
        "string": FAMILY,
    }[fault]
    (tmp_path / "pyproject.toml").write_text(
        "[tool.eng]\nindependent-tlc = "
        + json.dumps([FAMILY, original])
        + "\ncompanion-tlc = "
        + json.dumps(late)
        + "\n"
    )
    with pytest.raises(pytest.UsageError):
        enrollment()
