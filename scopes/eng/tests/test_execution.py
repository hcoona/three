"""ENG-010: compare native session closure with the bounded worker histories."""

import hashlib
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT, install_tool

ENG = ROOT / "scopes/eng"
REGULAR = "repo/tests/test_ownership.py::test_regular"
PLAIN = "repo/tests/test_ownership.py::test_tlc[1]"
MODEL = "repo/tests/test_ownership.py::test_tlc_other"
ASSIGNED = {"repository": [REGULAR], "independent": [PLAIN], "models": [MODEL]}


def workspace(root: Path) -> None:
    tests = root / "repo/tests"
    tests.mkdir(parents=True)
    (root / "repo/repoCatalog.pkl").write_text("not a catalog")
    (root / "pytest.ini").write_text("[pytest]\nmarkers = tlc\naddopts = -s\n")
    (tests / "test_ownership.py").write_text(
        """import atexit
import json
import os
import sys
import time
from pathlib import Path

import pytest


def run(slot, tmp_path, pytestconfig):
    token = os.environ["CI_PYTEST_TICKET"]
    assert token.endswith(":" + slot)
    assert ("CI_ENG_LOG" in os.environ) == (slot != "independent" and not Path("diagnose").exists())
    assert ("CI_TLC_REPORT" in os.environ) == (slot != "repository")
    path = Path(os.environ["CI_PYTEST_REPORT"])
    cache = Path(pytestconfig.getini("cache_dir"))
    assert path.parent.name == slot and path.parent == cache.parent == tmp_path.parents[1]
    with Path("ran").open("a") as log:
        print(slot, file=log)
    if Path("barrier").exists():
        # Neither first-wave case can finish before the other starts.
        if slot != "models":
            Path(slot + ".started").touch()
            peer = "repository" if slot == "independent" else "independent"
            deadline = time.monotonic() + 30
            while not Path(peer + ".started").exists():
                assert time.monotonic() < deadline
                time.sleep(0.01)
            atexit.register(Path(slot + ".done").touch)
        else:
            assert Path("repository.done").exists() and Path("independent.done").exists()
            os.write(1, bytes([1]) * 160000)
            os.write(2, bytes([2]) * 160000)
    if slot == "repository":
        assert Path("fault").read_text() not in ("failure", "mixed", "broken")


def test_regular(tmp_path, pytestconfig):
    run("repository", tmp_path, pytestconfig)


@pytest.mark.tlc
@pytest.mark.parametrize("number", [1])
def test_tlc(number, tmp_path, pytestconfig):
    run("independent", tmp_path, pytestconfig)


@pytest.mark.tlc
def test_tlc_other(tmp_path, pytestconfig):
    run("models", tmp_path, pytestconfig)
"""
    )
    (root / "conftest.py").write_text(
        """import atexit
import json
import os
from pathlib import Path

import pytest

FAULT = Path("fault").read_text()
SLOT = os.environ["CI_PYTEST_TICKET"].split(":")[1]
REPORT = Path(os.environ["CI_PYTEST_REPORT"])


def pytest_configure(config):
    if FAULT == "outer" and SLOT == "independent":
        config.pluginmanager.register(Outer())
    if FAULT == "monitor" and SLOT == "independent":
        def after(outcome, name, implementations, kwargs):
            if name == "pytest_sessionfinish":
                Path("monitor-interrupted").touch()
                pytest.exit("Later monitor interrupted", returncode=0)
        config.pluginmanager.add_hookcall_monitoring(lambda *args: None, after)
    if FAULT == "drain" and SLOT in ("repository", "models"):
        with open(os.devnull, "wb") as sink:
            os.dup2(sink.fileno(), 1)
            os.dup2(sink.fileno(), 2)


class Outer:
    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_sessionfinish(self):
        yield
        pytest.exit("Outer finish interrupted", returncode=0)


def pytest_runtest_logfinish():
    if FAULT == "logfinish" and SLOT == "independent":
        pytest.exit("Interrupted after last teardown", returncode=0)


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session):
    if SLOT == "independent" and FAULT in ("early", "mixed"):
        os._exit(0)
    if SLOT == "independent" and FAULT == "cancel":
        os._exit(7)
    if SLOT == "repository" and FAULT == "broken":
        with REPORT.open("ab") as stream:
            stream.write(b'{"broken":')
    if SLOT == "independent" and FAULT == "case":
        REPORT.write_bytes(b"".join(REPORT.read_bytes().splitlines(True)[:-1]))


def pytest_unconfigure(config):
    if SLOT == "independent" and FAULT == "unconfigure":
        os._exit(0)


@atexit.register
def after_return():
    if SLOT != "independent":
        return
    terminal = REPORT.with_name("session.json")
    if FAULT == "finishExit":
        os._exit(19)
    if FAULT == "stale":
        old = Path("prior")
        REPORT.write_bytes((old / REPORT.name).read_bytes())
        terminal.write_bytes((old / terminal.name).read_bytes())
    if FAULT == "truncated":
        terminal.write_bytes(terminal.read_bytes()[:-1])
    if FAULT in ("collection", "interpreter", "finish"):
        session = json.loads(terminal.read_bytes())
        if FAULT == "collection":
            session["cases"] = ["elsewhere"]
        if FAULT == "interpreter":
            session["runtime"]["executable"] += ".other"
        if FAULT == "finish":
            session["finish"] = 1
        terminal.write_text(json.dumps(session))
"""
    )
    (root / "fault").write_text("ok")


def collect(
    root: Path, work: Path, tool: Path, *, expected: dict[str, list[str]] | None = None
) -> tuple[dict, dict[str, str]]:
    if expected is None:
        expected = ASSIGNED
    work.mkdir()
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("CI_PYTEST_", "PYTEST_", "CI_ENG_", "CI_TLC_"))
    }
    env.update(
        PYTHONPATH=str(ROOT), CI_PYTEST_PYTHON=sys.executable, CI_PYTEST_WORK=str(work)
    )
    ticket = uuid.uuid4().hex
    selection = work / "selection.json"
    listing = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "repo.tests.ci_pytest",
            "-q",
            "--collect-only",
        ],
        cwd=root,
        env={
            **env,
            "CI_PYTEST_REPORT": str(selection),
            "CI_PYTEST_TICKET": ticket + ":shared",
        },
        check=True,
        capture_output=True,
    )
    assert b"pytest hint " not in listing.stderr + listing.stdout
    inventory = json.loads(selection.read_bytes())
    assert sorted(inventory["cases"]) == sorted(
        [[case, slot] for slot, cases in expected.items() for case in cases]
    )
    assert not inventory["gaps"]
    return {
        "candidate": "local",
        "attempt": "test",
        "invocation": ticket,
        "checkout": str(root),
        "project": ".",
        "tool": str(tool),
        "assemblyHash": hashlib.sha256(tool.read_bytes()).hexdigest(),
        "runtime": inventory["runtime"],
        "assignments": {k: v.copy() for k, v in expected.items()},
    }, env


def execute(root, order, env, *, installed=None, stderr=subprocess.PIPE, data=None):
    command = [installed] if installed else ["dotnet", order["tool"]]
    return subprocess.run(
        [*command, "execute", "pytest"],
        cwd=root,
        env=env,
        stdout=subprocess.PIPE,
        stderr=stderr,
        input=data if data is not None else json.dumps(order).encode(),
        timeout=90,
    )


@pytest.mark.tlc
def test_worker_oracle(eng_assembly: Path, git_worktree: Path, tmp_path: Path) -> None:
    root = git_worktree
    workspace(root)
    trace = tmp_path / "trace"
    expect_states(
        run_tlc(
            ENG,
            tmp_path,
            "WorkerOracle",
            "WorkerOracle",
            trace=trace,
            participants=(ROOT / "repo",),
        ),
        876,
        branches=1,
    )
    expected = {
        "ok",
        "failure",
        "early",
        "stale",
        "case",
        "launch",
        "cancel",
        "drain",
        "finishExit",
        "mixed",
        "collection",
        "interpreter",
    }
    rows = [
        json.loads("[" + line[2:-2] + "]") for line in trace.read_text().splitlines()
    ]
    assert len(rows) == len(expected) and {r[0] for r in rows} == expected
    # Save an actual fully completed session, including its terminal record.
    for kind, failures, gaps, passed in sorted(rows, key=lambda r: r[0] != "ok"):
        (root / "fault").write_text(kind)
        work = tmp_path / kind
        order, env = collect(root, work, eng_assembly)
        if kind == "launch":
            (work / "independent").mkdir()
        if kind == "drain":
            with Path("/dev/full").open("wb") as full:
                result = execute(root, order, env, stderr=full.fileno())
        else:
            result = execute(root, order, env)
        assert result.stdout, (kind, result.returncode, result.stderr)
        answer = json.loads(result.stdout)
        assert answer["execution"]["order"] == order
        workers = answer["execution"]["workers"]
        assert [w["slot"] for w in workers] == ["repository", "independent", "models"]
        assert (
            sum(w["failed"] for w in workers),
            sum(bool(w["gaps"]) for w in workers),
            result.returncode == 0,
        ) == (failures, gaps, bool(passed)), (kind, answer)
        assert answer["status"] == (
            "incomplete" if gaps else "failed" if failures else "ok"
        )
        assert workers[2]["startedMs"] >= max(w["endedMs"] for w in workers[:2])
        assert workers[2]["exit"] == 0 and not workers[2]["gaps"]
        if failures:
            assert workers[1 if kind in ("cancel", "finishExit") else 0]["failed"]
        if gaps:
            assert workers[1]["gaps"]
        if kind in ("ok", "early", "failure", "mixed", "cancel"):
            check_hints(order, result)
        if kind == "ok":
            (root / "prior").symlink_to(work / "independent", target_is_directory=True)
            assert workers[1]["session"]["finish"] == 0
        if kind == "drain":
            assert workers[1]["gaps"] == ["streams"] and workers[1]["exit"] == 0
        if kind == "stale":
            assert "identity" in workers[1]["gaps"] and "ticket" in workers[1]["gaps"]
        if kind in ("early", "mixed"):
            assert workers[1]["gaps"] == ["session"] and workers[1]["exit"] == 0
        if kind == "launch":
            assert "exit" not in workers[1] and workers[1]["gaps"] == ["launch"]


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault",
    [
        "IgnoreInvocation",
        "SkipFinish",
        "PublishFirstWorker",
        "RaceConsumers",
        "RaceIndependent",
    ],
)
def test_execution_fault(tmp_path: Path, fault: str) -> None:
    result = run_tlc(
        ENG, tmp_path, "WorkerOracle", fault, participants=(ROOT / "repo",)
    )
    expect_invariant(result, "Isolation" if fault.startswith("Race") else "ExactBatch")


def test_occupied_slots_and_drain(
    eng_assembly: Path, git_worktree: Path, tmp_path: Path
) -> None:
    root = git_worktree
    workspace(root)
    (root / "barrier").touch()
    order, env = collect(root, tmp_path / "job", eng_assembly)
    result = execute(root, order, env)
    assert result.returncode == 0, (result.stdout, result.stderr[-1300:])
    # The drains can interleave chunks. Require every byte from each
    # stream on the log channel, not an artificial order across them.
    assert result.stderr.count(bytes([1])) == result.stderr.count(bytes([2])) == 160000
    assert json.loads(result.stdout)["status"] == "ok"
    assert sorted((root / "ran").read_text().splitlines()) == sorted(ASSIGNED)
    again = execute(root, order, env)
    assert again.returncode == 1 and json.loads(again.stdout)["status"] == "incomplete"
    assert sorted((root / "ran").read_text().splitlines()) == sorted(ASSIGNED)


def check_hints(order: dict, result: subprocess.CompletedProcess[bytes]) -> None:
    assert b"pytest hint " not in result.stdout
    for slot in order["assignments"]:
        ticket = order["invocation"] + ":" + slot
        for phase in ("setup", "teardown"):
            assert f"pytest hint {ticket} {phase} ".encode() in result.stderr


def test_installed_execution(git_worktree: Path, tmp_path: Path) -> None:
    root = git_worktree
    workspace(root)
    installed = install_tool(ROOT, tmp_path / "package", ENG / "src/eng.csproj", "eng")
    (assembly,) = installed.parent.rglob("eng.dll")
    order, env = collect(root, tmp_path / "job", assembly)
    result = execute(root, order, env, installed=installed)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert json.loads(result.stdout)["execution"]["order"] == order

    check_hints(order, result)
    # Exercise both agreements through the same installed tool.
    from scopes.eng.tests.test_companion import ROLES, prepare

    paired, _, order, env = prepare(tmp_path / "paired", assembly, "installed")
    result = execute(paired, order, env, installed=installed)
    assert result.returncode == 0, (result.stdout, result.stderr)
    batch = json.loads(result.stdout)["execution"]
    assert batch["order"] == order
    assert sorted(w["slot"] for w in batch["workers"]) == sorted(ROLES)
    check_hints(order, result)


def test_reject_before_launch(
    eng_assembly: Path, git_worktree: Path, tmp_path: Path
) -> None:
    root = git_worktree
    workspace(root)
    original, env = collect(root, tmp_path / "job", eng_assembly)
    for fault in (
        "empty",
        "missing",
        "extra",
        "overlap",
        "candidate",
        "attempt",
        "project",
        "invocation",
        "directory",
        "tool",
        "assemblyHash",
        "duplicate",
        "truncated",
    ):
        order = json.loads(json.dumps(original))
        assignments = order["assignments"]
        if fault == "empty":
            assignments["models"] = []
        elif fault == "missing":
            del assignments["independent"]
        elif fault == "extra":
            assignments["repository"].append("extra")
        elif fault == "overlap":
            assignments["repository"].append(PLAIN)
        elif fault == "directory":
            order["runtime"]["directory"] += ".elsewhere"
        elif fault == "attempt":
            order["attempt"] = ""
        elif fault == "candidate":
            order["candidate"] = "0" * 40
        elif fault in order:
            order[fault] += ".other"
        data = json.dumps(order).encode()
        if fault == "duplicate":
            data = b'{"runtime":null,' + data[1:]
        if fault == "truncated":
            data = data[:-1]
        result = execute(root, original, env, data=data)
        answer = json.loads(result.stdout)
        assert (
            result.returncode == 1
            and answer["diagnostics"]
            and "execution" not in answer
        ), fault
        assert not (root / "ran").exists()


def test_same_tree_is_not_the_candidate(
    git_worktree: Path, tmp_path: Path, eng_assembly: Path
):
    from scopes.eng.tests.test_impact import git

    root = git_worktree
    workspace(root)
    git(root, "add", ".")
    tree = git(root, "write-tree")
    first = git(root, "commit-tree", tree, "-m", "first")
    second = git(root, "commit-tree", tree, "-m", "second")
    git(root, "update-ref", "HEAD", second)
    order, env = collect(root, tmp_path / "job", eng_assembly)
    order["candidate"] = first
    rejected = execute(root, order, env)
    assert rejected.returncode == 1 and not (root / "ran").exists()
    assert json.loads(rejected.stdout)["diagnostics"][0]["code"] == "invalid-execution"
    order["candidate"] = second
    assert execute(root, order, env).returncode == 0


def test_collection_must_match_before_running(
    git_worktree: Path, tmp_path: Path, eng_assembly: Path
):
    root = git_worktree
    workspace(root)
    order, env = collect(root, tmp_path / "job", eng_assembly)
    with (root / "repo/tests/test_ownership.py").open("a") as stream:
        stream.write("\ndef test_added(): Path('extra').touch()\n")
    result = execute(root, order, env)
    assert result.returncode == 1
    assert not (root / "extra").exists()
    assert sorted((root / "ran").read_text().splitlines()) == ["independent", "models"]
    first = json.loads(result.stdout)["execution"]["workers"][0]
    assert first["exit"] == 4 and "collection" in first["gaps"]


def test_unavailable_launch_and_failed_log(
    eng_assembly: Path, git_worktree: Path, tmp_path: Path
):
    root = git_worktree
    workspace(root)
    work = tmp_path / "job"
    order, env = collect(root, work, eng_assembly)
    (work / "independent").mkdir()
    with Path("/dev/full").open("wb") as full:
        result = execute(root, order, env, stderr=full.fileno())
    answer = json.loads(result.stdout)
    assert result.returncode == 1 and answer["status"] == "incomplete"
    assert "execution" in answer, answer
    first, blocked, last = answer["execution"]["workers"]
    assert "launch" in blocked["gaps"] and "exit" not in blocked
    assert first["exit"] == last["exit"] == 0
    assert "streams" in first["gaps"] and "streams" in last["gaps"]
    assert (root / "ran").read_text().splitlines() == ["repository", "models"]
