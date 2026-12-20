"""PLATFORM-005: test the current attempt with native worker records."""

import json
import shutil
import subprocess
from copy import deepcopy
from pathlib import Path

import pytest

from repo.scripts import assessment, ci, pytest_execution
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT
from scopes.eng.tests.test_execution import (
    ASSIGNED,
    MODEL,
    PLAIN,
    REGULAR,
    collect,
    execute,
    workspace,
)


@pytest.mark.tlc
def test_receipt_oracle(git_worktree: Path, tmp_path: Path, eng_assembly: Path) -> None:
    root = git_worktree
    workspace(root)
    work = tmp_path / "job"
    order, env = collect(root, work, eng_assembly)
    result = execute(root, order, env)
    assert result.returncode == 0, (result.stdout, result.stderr)
    trace = tmp_path / "rows"
    expect_states(
        run_tlc(ROOT / "repo", tmp_path, "ReceiptOracle", "ReceiptOracle", trace=trace),
        26,
    )
    remaining = {
        (v, f)
        for v in (
            "complete",
            "reverse",
            "missing",
            "duplicate",
            "foreign",
            "candidate",
            "attempt",
            "tool",
            "invocation",
            "noExit",
            "noFinish",
            "replay",
            "noTool",
        )
        for f in (0, 1)
    }
    for line in trace.read_text().splitlines():
        variant, failed, admitted = json.loads("[" + line[2:-2] + "]")
        remaining.remove((variant, failed))
        answer = json.loads(result.stdout)
        supplied = answer["execution"]["order"]
        workers = answer["execution"]["workers"]
        record = {
            "order": deepcopy(order),
            "admitted": False,
            "exit": result.returncode,
        }
        if variant == "reverse":
            workers.reverse()
        elif variant in ("attempt", "candidate", "tool", "invocation"):
            supplied[variant] += ".other"
        elif variant == "missing":
            workers.pop(1)
        elif variant == "duplicate":
            workers.append(workers[1])
        elif variant == "foreign":
            workers[1]["slot"] = "extra"
            workers[1]["ticket"] = order["invocation"] + ":extra"
        elif variant == "noExit":
            del workers[1]["exit"]
        elif variant == "noFinish":
            del workers[1]["session"]["finish"]
        elif variant == "replay":
            workers[1]["session"]["ticket"] = "previous:independent"
        elif variant == "noTool":
            # An unselected tool cannot authorize even a self-consistent reply.
            del record["order"]["tool"]
            del supplied["tool"]
        job = ci.Verdict()
        job.exit("files", failed)
        with job.checking("pytest execution"):
            pytest_execution.receive(job, work, record, json.dumps(answer).encode())
        assert record["admitted"] == bool(admitted), line
        assert job.ledger.deliveries == (
            {"pytest execution": assessment.digest(assessment.encode(workers))}
            if admitted
            else {}
        )
        assert bool(job.gaps) != bool(admitted), line
        assert job.failures == ({"files"} if failed else set()), line
        assert job.finish() == int(bool(failed) or not admitted)
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault",
    ["AcceptPreviousBatch", "UseExitAlone", "TrustWorkerCount", "AllowDiagnostic"],
)
def test_receipt_fault(tmp_path: Path, fault: str):
    expect_invariant(
        run_tlc(ROOT / "repo", tmp_path, "ReceiptOracle", fault),
        "ExactReceipt",
        initial=True,
    )


@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "unconfigure",
        "truncated",
        "finish",
        "broken",
        "stale",
        "mixed",
        "cancel",
        "outer",
        "logfinish",
        "monitor",
    ],
)
def test_worker_closure(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
):
    root = git_worktree
    workspace(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    if fault == "stale":
        work = tmp_path / "prior"
        order, env = collect(root, work, eng_assembly)
        assert execute(root, order, env).returncode == 0
        (root / "prior").symlink_to(work / "independent", target_is_directory=True)
        (root / "ran").unlink()
    (root / "fault").write_text(fault)
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, (eng_assembly, ci.build_info(eng_assembly)))
    assert sorted((root / "ran").read_text().splitlines()) == sorted(ASSIGNED)
    evidence = json.loads(
        job.save(tmp_path / "saved.json", {"attempt": "probe"}).read_bytes()
    )
    record = evidence["pytestExecutions"]["."]
    assert record["order"]["assignments"] == ASSIGNED
    assert job.exits["models"] == 0
    assert job.exits["independent"] == (7 if fault == "cancel" else 0)
    assert job.outcomes["models"][MODEL + " call"] == ["passed"]
    assert (PLAIN + " call" in job.outcomes["models"]) == (fault != "stale")
    if fault == "monitor":
        assert (root / "monitor-interrupted").exists()
    assert record["admitted"] == (fault == "ok")
    assert (job.finish() == 0) == (fault == "ok")
    if fault == "ok":
        assert not job.gaps and not job.failures
        return
    assert "pytest execution" in job.gaps
    if fault in ("mixed", "broken"):
        assert {"repository", "repository " + REGULAR + " call"} <= job.failures
    if fault == "cancel":
        assert "independent" in job.failures


@pytest.mark.parametrize(
    "fault",
    ["ok", "repeat", "cross", "stale", "wrong", "unknown", "late", "lost-phases"],
)
def test_configuration_needs_its_worker(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
):
    root = git_worktree
    workspace(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    path = "repo/verification/Example.cfg"
    (root / path).parent.mkdir()
    (root / path).touch()
    case = MODEL if fault == "wrong" else PLAIN
    if fault == "unknown":
        case = "not collected"
    with (root / "conftest.py").open("a") as stream:
        stream.write(f"""
def pytest_runtest_call():
    if SLOT == {"models" if fault == "cross" else "independent"!r}:
        ticket = ("before" if {fault == "stale"} else os.environ["CI_PYTEST_TICKET"].partition(":")[0])
        data = [ticket + ":independent", {str(root / path)!r}, {case!r}]
        Path(os.environ["CI_TLC_REPORT"]).write_text((json.dumps(data) + "\\n") * {2 if fault == "repeat" else 1})
""")
    order, env = collect(root, tmp_path / "job", eng_assembly)
    result = execute(root, order, env)
    assert result.returncode == 0
    record = {"order": order, "admitted": False, "exit": 0}
    job = ci.Verdict()
    cases = json.loads((tmp_path / "job/selection.json").read_bytes())["cases"]
    pytest_execution.select(job, ".", cases)
    pytest_execution.receive(job, tmp_path / "job", record, result.stdout)
    if fault == "lost-phases":
        (tmp_path / "job/independent/phases.jsonl").unlink()
    if fault == "late":
        with (tmp_path / "job/independent/tlc.jsonl").open("a") as stream:
            stream.write(" \n")
    used = set()
    pytest_execution.observations(job, tmp_path / "job", record, {root / path}, used)
    assert job.ledger.references == {
        "pytest execution": assessment.digest(
            assessment.encode(record["configurations"])
        )
    }
    ci.check_inputs(root, job, "TLC configuration", {root / path}, used)
    assert not job.failures
    if fault == "ok":
        assert not job.gaps and job.model_cases == {path: [("models", PLAIN + " call")]}
        assert record["configurations"] == {"independent": [[path, PLAIN]]}
    elif fault == "repeat":
        job.routes = [
            {
                "owner": ".",
                "id": "EXAMPLE-001",
                "config": path,
                "test": PLAIN.partition("::")[0],
                "witness": "test_tlc",
            }
        ]
        job.bind()
        assert not job.gaps and record["configurations"] == {
            "independent": [[path, PLAIN]] * 2
        }
        assert job.requirements[0]["modelChecks"] == {"models": [PLAIN + " call"]}
    elif fault == "lost-phases":
        # The original verified call and its unchanged configuration
        # observation are still findings. The edited delivery cannot pass.
        assert "independent . changed phase journal" in job.gaps
        assert not record["admitted"] and job.finish() == 1
        assert job.model_cases == {path: [("models", PLAIN + " call")]}
        assert job.outcomes["models"][PLAIN + " call"] == ["passed"]
    else:
        assert "TLC configuration " + path in job.gaps and not job.model_cases


@pytest.mark.parametrize("lost", ["truncated", "read"])
def test_lost_answer_keeps_failure_without_a_retry(
    lost: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = git_worktree
    workspace(root)
    (root / "fault").write_text("failure")
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    calls = []
    communicate = subprocess.Popen.communicate

    def interrupt(process, *args, **kwargs):
        output, errors = communicate(process, *args, **kwargs)
        if process.args[-2:] == ["execute", "pytest"]:
            calls.append(process.args)
            if lost == "read":
                raise FileNotFoundError("Lost delivery from an already started process")
            output = output[:-3]
        return output, errors

    monkeypatch.setattr(subprocess.Popen, "communicate", interrupt)
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, (eng_assembly, ci.build_info(eng_assembly)))
    assert len(calls) == 1 and sorted(
        (root / "ran").read_text().splitlines()
    ) == sorted(ASSIGNED)
    assert "pytest execution" in job.gaps
    assert "repository " + REGULAR + " call" in job.failures
    assert "models" not in job.exits and job.exits["pytest execution"] == 1
    assert job.outcomes["models"][MODEL + " call"] == ["passed"]


def test_no_tool_can_only_supply_diagnostics(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    root = git_worktree
    workspace(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (root / "diagnose").touch()
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, None)
    assert job.gaps == {"pytest execution"} and not job.failures
    assert not job.pytest_executions["."]["admitted"]
    assert "pytest execution" not in job.exits and job.finish() == 1
    assert job.outcomes["models"][PLAIN + " call"] == ["passed"]
    assert job.outcomes["repository"][REGULAR + " call"] == ["passed"]


@pytest.mark.parametrize("outcome", ["skipped", "failed"])
def test_late_phase_change_preserves_children(
    outcome: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = git_worktree
    workspace(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    file = root / "repo/tests/test_ownership.py"
    problem = "pytest.skip" if outcome == "skipped" else "pytest.fail"
    file.write_text(
        file.read_text().replace(
            "def test_regular(tmp_path, pytestconfig):",
            f"def test_regular(tmp_path, pytestconfig, subtests):\n    with subtests.test(): {problem}('not available')",
        )
    )
    run = pytest_execution.observations

    def change(verdict, work, record, configs, used):
        assert record["admitted"] and bool(verdict.failures) == (outcome == "failed")
        report = work / "repository/phases.jsonl"
        lines = report.read_bytes().splitlines(True)
        assert len(lines) == 4
        assert [
            json.loads(line)["status"] for line in lines if json.loads(line)["child"]
        ] == [outcome]
        report.write_bytes(
            b"".join(line for line in lines if not json.loads(line)["child"])
        )
        run(verdict, work, record, configs, used)

    monkeypatch.setattr(pytest_execution, "observations", change)
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, (eng_assembly, ci.build_info(eng_assembly)))
    if outcome == "skipped":
        assert set(job.exits.values()) == {0}
    assert job.gaps and job.finish() == 1
    saved = json.loads(
        job.save(tmp_path / "changed.json", {"attempt": "changed"}).read_bytes()
    )
    item = REGULAR + " call"
    assert saved["outcomes"]["repository"][item] == [outcome]
    assert saved["subtests"]["repository"][item] == {outcome: 1}
    assert ("repository " + item in saved["failures"]) == (outcome == "failed")


@pytest.mark.parametrize("extra", [None, {}, {"slot": "models", "ticket": "wrong"}])
@pytest.mark.parametrize("position", [0, 3])
def test_malformed_delivery_keeps_known_failure(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
    extra,
    position,
):
    root = git_worktree
    workspace(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (root / "fault").write_text("failure")
    receive = pytest_execution.receive

    def insert(verdict, work, record, answer):
        data = json.loads(answer)
        data["execution"]["workers"].insert(position, extra)
        receive(verdict, work, record, json.dumps(data).encode())

    monkeypatch.setattr(pytest_execution, "receive", insert)
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, (eng_assembly, ci.build_info(eng_assembly)))
    saved = json.loads(
        job.save(tmp_path / "observed.json", {"attempt": "damaged"}).read_bytes()
    )
    assert "pytest execution" in saved["gaps"]
    assert not saved["pytestExecutions"]["."]["admitted"]
    assert "repository " + REGULAR + " call" in saved["failures"]
    assert saved["outcomes"]["models"][MODEL + " call"] == ["passed"]
    assert sorted((root / "ran").read_text().splitlines()) == sorted(ASSIGNED)


@pytest.mark.parametrize("loop", [False, True])
def test_absent_host_preserves_diagnostics(
    loop: bool,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = git_worktree
    workspace(root)
    (root / "diagnose").touch()
    (root / "fault").write_text("failure")
    commands = tmp_path / "commands"
    commands.mkdir()
    if loop:
        (commands / "dotnet").symlink_to("dotnet")
    (commands / "git").symlink_to(shutil.which("git") or "/usr/bin/git")
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    monkeypatch.setenv("PATH", str(commands))
    assert not shutil.which("dotnet")
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, (eng_assembly, ci.build_info(eng_assembly)))
    assert "pytest execution" in job.gaps and "pytest execution" not in job.exits
    assert "repository " + REGULAR + " call" in job.failures
    assert job.outcomes["models"][MODEL + " call"] == ["passed"]
    assert sorted((root / "ran").read_text().splitlines()) == sorted(ASSIGNED)
