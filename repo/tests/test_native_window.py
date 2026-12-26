"""PLATFORM-013: exercise the full caller and replay the bounded stage histories."""

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from repo.scripts import __main__, assessment, ci, node_execution, pytest_execution
from repo.tests import ruby_case
from repo.tests.test_node import commit_workspace
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT, copy_working_files
from scopes.eng.tests.test_execution import ASSIGNED, REGULAR, workspace
from scopes.eng.tests.test_node_execution import VERSION, git, member, programs


def run_ci(
    root: Path,
    tmp_path: Path,
    eng_assembly: Path | None,
    monkeypatch: pytest.MonkeyPatch,
) -> dict:
    """Real merge, public entry, and supervision. Control host tools and use a copy of the selected CLI."""
    (root / ".gitignore").write_text("ran\n__pycache__/\n.pytest_cache/\n")
    base = commit_workspace(root)
    tree = git(root, "rev-parse", "HEAD^{tree}")
    head = git(root, "commit-tree", tree, "-p", base, "-m", "test: Run Checks")
    merge = git(root, "commit-tree", tree, "-p", base, "-p", head, "-m", "merge")
    git(root, "update-ref", "HEAD", merge)
    env = programs(tmp_path)
    tools = tmp_path / "native programs"
    if (root / ruby_case.GEM).is_file():
        ruby_case.install_peer(tools, "failure")
    for name in ("mise", "hk"):
        shutil.copy2(tools / "pnpm", tools / name)
    for key in ("PATH", "VERSION", "CALLS", "FAULT"):
        monkeypatch.setenv(key, env[key])
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    monkeypatch.setattr(__main__, "__file__", str(root / "repo/scripts/__main__.py"))

    def build(root, work, job):
        if eng_assembly is None:
            raise OSError("No selected CLI")
        entry = work / ci.ENG_ENTRY
        shutil.copytree(eng_assembly.parent, entry.parent)
        job.exit("eng build", 0)
        return entry

    monkeypatch.setattr(ci, "build_eng", build)
    report = tmp_path / "report.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "repo.scripts",
            "ci",
            "--base",
            base,
            "--head",
            head,
            "--candidate",
            merge,
            "--attempt",
            "probe",
            "--report",
            str(report),
        ],
    )
    # Missing catalog in this fixture. The failed plan cannot cancel work.
    assert __main__.main() == 1
    return json.loads(report.read_bytes())


@pytest.mark.tlc
def test_window_oracle(tmp_path: Path, git_worktree: Path, eng_assembly: Path):
    trace = tmp_path / "schedules"
    result = run_tlc(
        ROOT / "repo", tmp_path, "WindowOracle", "WindowOracle", trace=trace
    )
    expect_states(result, 131, branches=1)
    assert "Checking temporal properties for the complete state space" in result.stdout
    remaining = {
        "ready",
        "nativeFailure",
        "lost",
        "both",
        "collection",
        "unavailable",
        "diagnostic",
        "noThread",
        "solo",
        "loose",
        "rubyFailure",
        "rubyGap",
    }
    for line in trace.read_text().splitlines():
        profile, calls, *findings = json.loads(
            line.replace("<<", "[").replace(">>", "]")
        )
        remaining.remove(profile)
        root = git_worktree / profile
        git(git_worktree, "init", "-q", str(root))
        with pytest.MonkeyPatch.context() as patch:
            actual = exercise(root, tmp_path / profile, eng_assembly, patch)
        assert actual == (calls, findings), profile
    assert not remaining


LOCKED = "renderer/tests"


def add_locked_project(
    root: Path, patch: pytest.MonkeyPatch, *, sibling: bool = False
) -> None:
    """Use a real offline lock and the caller's pytest in the fresh environment."""
    with (root / "pytest.ini").open("a") as config:
        config.write("testpaths = repo/tests\n")
    directory = root / LOCKED
    directory.mkdir(parents=True)
    testpaths = '[".", "../../bad/tests"]' if sibling else '["."]'
    (directory / "pyproject.toml").write_text(
        '[project]\nname = "isolated-tests"\nversion = "1"\nrequires-python = "==3.15.*"\n'
        f"[tool.pytest]\ntestpaths = {testpaths}\n"
    )
    subprocess.run(["uv", "lock", "--offline"], cwd=directory, check=True)
    (directory / "test_environment.py").write_text(
        """import os
import sys


def test_environment():
    assert sys.prefix == os.environ["UV_PROJECT_ENVIRONMENT"]
    assert os.environ["CI_PYTEST_TICKET"].endswith(":isolated")
    assert "CI_ENG_LOG" not in os.environ
"""
    )
    launch = subprocess.Popen

    def include_pytest(command, **kwargs):
        if kwargs.get("cwd") == directory:
            kwargs["env"]["PYTHONPATH"] += os.pathsep + str(
                Path(pytest.__file__).parents[1]
            )
        return launch(command, **kwargs)

    patch.setattr(subprocess, "Popen", include_pytest)


def test_unavailable_manifest_keeps_other_projects(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    check_unresolved(git_worktree, tmp_path, eng_assembly, monkeypatch, "", "error")


@pytest.mark.parametrize(
    ("target", "fault"),
    [
        ("bad/tests", "error"),
        ("bad/tests", "collectible"),
        ("bad/tests/test_unresolved.py", "collectible"),
        ("bad", "conftest"),
        ("*/tests", "error"),
        ("locked-sibling", "error"),
        ("locked-sibling", "collectible"),
        ("locked-sibling", "conftest"),
    ],
)
def test_unresolved_project_is_not_shared(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
    target: str,
    fault: str,
):
    check_unresolved(git_worktree, tmp_path, eng_assembly, monkeypatch, target, fault)


def check_unresolved(
    root: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
    target: str,
    fault: str,
):
    workspace(root)
    (root / "fault").write_text("failure")
    sibling = target == "locked-sibling"
    add_locked_project(root, monkeypatch, sibling=sibling)
    if target and not sibling:
        config = root / "pytest.ini"
        config.write_text(
            config.read_text().replace(
                "testpaths = repo/tests", "testpaths = repo/tests " + target
            )
        )
    broken = root / "bad/tests"
    broken.mkdir(parents=True)
    (broken / "pyproject.toml").write_text("[project\n")
    module = broken / "test_unresolved.py"
    fail = "raise AssertionError('unexpected collection')\n"
    if fault == "conftest":
        (broken / "conftest.py").write_text(fail)
    module.write_text(
        fail
        if fault == "error"
        else (
            "from pathlib import Path\nPath('imported-bad').touch()\n"
            "def test_unresolved(): Path('ran-bad').touch()\n"
        )
    )

    result = run_ci(root, tmp_path, eng_assembly, monkeypatch)
    for directory in (root, root / LOCKED):
        assert not (directory / "imported-bad").exists()
        assert not (directory / "ran-bad").exists()
    assert result["outcomes"]["python " + LOCKED][
        "test_environment.py::test_environment call"
    ] == ["passed"]
    assert not any(
        "test_unresolved" in case
        for cases in result["selected"].values()
        for case in cases
    )
    assert "repository " + REGULAR + " call" in result["failures"]
    assert result["exits"]["models"] == result["exits"]["independent"] == 0
    assert result["pytestExecutions"][LOCKED]["admitted"]
    assert result["exits"]["python " + LOCKED] == 0
    assert result["expansion"]["python"]["bad/tests"] == [
        "bad/tests/test_unresolved.py"
    ]
    assert "pytest selection bad/tests/pyproject.toml" in result["gaps"]
    assert "bad/tests" not in result["pytestExecutions"]
    assert "pytest selection bad/tests" not in result["exits"]


def test_prerequisite_does_not_supply_a_leaf_exit(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    real = ci.git
    job = ci.Verdict()
    label = "message " + "1" * 40

    def missing(root, *args):
        if args[0] in {"cat-file", "ls-files"}:
            raise subprocess.CalledProcessError(7, ["git", *args])
        return real(root, *args)

    monkeypatch.setattr(ci, "git", missing)
    ci.messages(git_worktree, tmp_path / "message", ["1" * 40], job)
    with job.checking("plan"):
        ci.verify_plan(git_worktree, tmp_path, "unreached", job, {}, {})
    assert job.gaps == {label, "plan"}
    assert not job.exits and not job.ledger.codes
    assert job.failures == {
        label + " prerequisite exited 7",
        "plan prerequisite exited 7",
    }


def test_failed_build_has_its_own_exit(git_worktree: Path, tmp_path: Path):
    job = ci.Verdict()
    assert ci.prepare_eng(git_worktree, tmp_path, job) is None
    assert job.exits["eng build"] != 0
    assert job.failures == job.gaps == {"eng build"}


def exercise(root: Path, work: Path, entry: Path, patch: pytest.MonkeyPatch):
    """Use real shared children and diagnostic paths; control adjacent producers."""
    profile = root.name
    workspace(root)
    serial = profile in ("solo", "loose")
    if not serial:
        member(root)
    elif profile == "loose":
        (root / "orphan.test.js").touch()
    # The shared test double has two CLI consumers. Exercise their actual
    # job-tool checks. A missing isolated lock marks the next boundary.
    with (root / "conftest.py").open("a") as f:
        f.write("""
def pytest_sessionstart():
    if "CI_ENG_LOG" in os.environ:
        from repo.scripts import ci
        ci.worker_eng(Path(os.environ["CI_ENG_LOG"]))
""")
    isolated = root / "other/tests"
    isolated.mkdir(parents=True)
    (isolated / "pyproject.toml").write_text("[project]\n[tool.pytest]\n")
    if profile == "unavailable":
        add_locked_project(root, patch)
    if profile == "collection":
        (root / "repo/tests/test_broken.py").write_text("raise ValueError()\n")
    if profile in ("diagnostic", "unavailable"):
        (root / "diagnose").touch()
    if profile in ("diagnostic", "both"):
        (root / "fault").write_text("failure")
    work.mkdir()
    caller = threading.current_thread()
    calls = []
    started = threading.Event()
    returned = threading.Event()
    children = []
    attempts = []
    isolated_windows = []
    senders = []
    required = ci.node.required
    spawn = pytest_execution.start
    project = ci.pytest_project

    def start(root, directory, order, env):
        if order["project"] == LOCKED:
            return spawn(root, directory, order, env)
        attempts.append(order["invocation"])
        assert len(attempts) == 1
        if profile == "unavailable":
            env = env | {"PATH": ""}
        child = spawn(root, directory, order, env)
        if child is None:
            assert profile == "unavailable"
            return None
        children.append(child)
        calls.append("start")
        send = child.communicate

        def exchange(packet):
            senders.append(threading.current_thread())
            assert json.loads(packet) == order and not started.is_set()
            calls.append("send")
            started.set()
            answer = send(packet)
            returned.set()
            if profile in ("lost", "rubyFailure"):
                raise OSError("Lost after dispatch")
            if profile == "both":
                return b"{}", None
            return answer

        patch.setattr(child, "communicate", exchange)
        return child

    def no_thread(thread):
        assert children and not started.is_set()
        raise RuntimeError("No transport thread")

    def observe(checkout, root, directory, job, label, *args):
        if label:
            if not isolated_windows:
                calls.append("isolated")
            # No isolated project may receive the final during_wait callback.
            isolated_windows.append((label, args[-1]))
            return project(checkout, root, directory, job, label, *args)
        project(checkout, root, directory, job, label, *args)
        for child in children:
            assert child.returncode == job.exits["pytest execution"]
            assert child.stdin is not None and child.stdout is not None
            assert child.stdin.closed and child.stdout.closed
            if profile == "noThread":
                assert not started.is_set()
                calls.append("reap")
            else:
                assert returned.is_set()
        calls.append("shared")

    def native(root, work, job, *args):
        assert threading.current_thread() is caller
        if children and profile != "noThread":
            assert started.wait(30)
        if profile == "unavailable":
            # No shared child: the fallback must wait through the locked exchange.
            assert job.pytest_executions[LOCKED]["admitted"]
            assert job.exits["pytest execution " + LOCKED] == 0
            assert job.exits["python " + LOCKED] == 0
            assert job.outcomes["python " + LOCKED][
                "test_environment.py::test_environment call"
            ] == ["passed"]
            assert "pytestExecutions" in job.ledger.sections
        if profile == "ready":
            assert returned.wait(30)  # shared finishes first
        calls.append("dotnet")
        if profile == "both":
            raise OSError("Missing native observation")
        job.exit("target", int(profile in ("nativeFailure", "diagnostic")))

    def required_node(root):
        assert "dotnet" in calls
        needed = required(root)
        assert needed == (profile != "solo")
        if not needed:
            calls.append("noNode")
        return needed

    def node(root, work, job, **kwargs):
        assert threading.current_thread() is caller
        assert "builds" in job.ledger.expansion
        calls.append("node")
        job.exit("member", int(profile in ("noThread", "both")))

    collect = ci.ruby.collect

    def gems(root, directory, job, request, tool):
        assert threading.current_thread() is caller
        assert "commands" in job.ledger.expansion
        calls.append("ruby")
        if profile == "rubyGap":
            raise OSError("Gem inventory unavailable")
        if profile == "rubyFailure":
            job.exit("gem", 1)
        collect(root, directory, job, request, tool)

    patch.setattr(ci.ruby, "collect", gems)
    patch.setattr(pytest_execution, "start", start)
    if profile == "noThread":
        patch.setattr(threading.Thread, "start", no_thread)
    patch.setattr(ci, "pytest_project", observe)
    patch.setattr(ci, "native", native)
    patch.setattr(ci.node, "required", required_node)
    patch.setattr(ci, "node_suites", node)
    jobs = []
    bind = ci.Verdict.bind

    def link(job):
        assert threading.current_thread() is caller
        assert {"python", "builds", "commands"} <= job.ledger.expansion.keys()
        assert "pytest selection other/tests" in job.gaps
        calls.append("bind")
        jobs.append(job)
        bind(job)

    patch.setattr(ci.Verdict, "bind", link)
    result = run_ci(root, work, None if profile == "diagnostic" else entry, patch)
    (job,) = jobs
    assert len(attempts) == int(profile not in ("collection", "diagnostic"))
    projects = ["other/tests", LOCKED] if profile == "unavailable" else ["other/tests"]
    assert isolated_windows == [(label, None) for label in projects]
    if started.is_set():
        (sender,) = senders
        assert (sender is caller) == serial
    assert result["assessment"]["admitted"] == (profile != "diagnostic")
    ran = root / "ran"
    if profile in ("noThread", "collection"):
        assert not ran.exists()
    else:
        assert sorted(ran.read_text().splitlines()) == sorted(ASSIGNED)
    if profile in ("diagnostic", "both"):
        assert "repository " + REGULAR + " call" in job.failures
    if profile in ("ready", "nativeFailure", "solo", "loose"):
        assert job.pytest_executions["."]["admitted"]
        assert job.gaps - {"requirements", "trace", "plan"} == {
            "pytest selection other/tests"
        }
    shared = {"pytest selection", "pytest execution", "repository"}
    return calls, [
        bool(shared & job.failures),
        "target" in job.failures,
        "member" in job.failures,
        bool(shared & job.gaps),
        "native" in job.gaps,
        "gem" in job.failures,
        "Ruby projects" in job.gaps,
    ]


@pytest.mark.tlc
@pytest.mark.parametrize(
    ("fault", "action"),
    [
        ("ResendBatch", "Start"),
        ("ForgetDrain", "Join"),
        ("RaceIsolation", "Isolate"),
        ("LoseFallback", "Bind"),
        ("ForceWindow", "Dotnet"),
        ("HideLooseNode", "Node"),
        ("OmitRuby", "Node"),
    ],
)
def test_window_fault(tmp_path: Path, fault: str, action: str):
    result = run_tlc(ROOT / "repo", tmp_path, "WindowOracle", fault)
    expect_invariant(result, "ExactWindow")
    assert f": <{action} " in result.stdout.rsplit("\nState ", 1)[-1]


def test_large_exchange():
    # The peer can't exit unless the pump both writes and drains during the callback.
    with subprocess.Popen(
        ["tr", "x", "y"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as child:
        exits = []

        def observe():
            exits.append(child.wait(timeout=30))

        packet = b"x" * (4 << 20)
        assert pytest_execution.exchange(child, packet, observe) == b"y" * len(packet)
        assert exits == [0]


@pytest.mark.parametrize("missing", ["native", "pytest", "pytest-ruby"])
def test_shared_window(
    missing: str,
    tmp_path: Path,
    git_worktree: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A real pytest case cannot finish before all native stages return."""
    import fcntl

    root = git_worktree
    copy_working_files(
        ROOT,
        root,
        "global.json",
        "scopes/eng/src",
        "scopes/eng/tests/Eng.Tests/*.csproj",
        "scopes/eng/tests/Eng.Tests/packages.lock.json",
    )
    loose = "scopes/eng/tests/Loose.cs"
    if missing == "native":
        (root / loose).touch()
        (tmp_path / "fail-shared").touch()
    body = 'Assert.Fail("Known failure");' if missing == "pytest" else ""
    (root / ci.ENG_TESTS).with_suffix(".cs").write_text(
        "using Microsoft.VisualStudio.TestTools.UnitTesting;\n"
        "[TestClass] public sealed class Prices {\n"
        f"    [TestMethod] public void Read() {{ {body} }}\n"
        "}\n"
    )
    member(root)
    (root / "pytest.ini").write_text(
        "[pytest]\nmarkers = tlc\naddopts = -p repo.tests.worktrees\n"
    )
    path = root / "repo/tests/test_window.py"
    if missing == "pytest-ruby":
        ruby_case.add_gem(root)
    else:
        path.parent.mkdir(parents=True)
    path.write_text(
        """import fcntl
from pathlib import Path
import time
import pytest

def test_wait(eng_assembly):
    state = Path.cwd().parent
    (state / "started").touch()
    for stage in ("dotnet", "node", "ruby"):
        deadline = time.monotonic() + 30
        while not (state / (stage + ".entered")).exists():
            assert time.monotonic() < deadline, f"Missing {stage} entry"
            time.sleep(0.02)
        with (state / stage).open("rb") as lease:
            fcntl.flock(lease, fcntl.LOCK_SH)
    assert (state / "released").is_file()
    (state / "continued").touch(exist_ok=False)
    assert not (state / "fail-shared").exists()

@pytest.mark.tlc
def test_after(eng_assembly): pass
"""
    )
    target = f"native {ci.ENG_TESTS} [net11.0]"
    delivery = f"node {VERSION} reader test:delivery"
    close = node_execution.close
    receive = pytest_execution.receive
    bind = ci.Verdict.bind
    stages = []

    def gated(stage, run):
        def enter(*args, **kwargs):
            if stage == "dotnet":
                deadline = time.monotonic() + 30
                while not (tmp_path / "started").exists():
                    assert time.monotonic() < deadline, "Missing shared case entry"
                    time.sleep(0.02)
                stages.append(stage)
            # Bound the rendezvous, not the native command. Closing the
            # descriptor releases the case even if an adapter raises.
            with (tmp_path / stage).open("xb") as lease:
                fcntl.flock(lease, fcntl.LOCK_EX)
                (tmp_path / (stage + ".entered")).touch(exist_ok=False)
                run(*args, **kwargs)

        return enter

    def close_node(job, request, tool):
        close(job, request, tool)
        assert job.dotnet_executions[target]["admitted"]
        assert job.ledger.sections["dotnetExecutions"] == assessment.digest(
            assessment.encode(job.dotnet_executions)
        )
        assert job.node_executions[delivery]["admitted"]
        assert (tmp_path / "started").is_file()
        assert "pytest execution" not in job.exits
        stages.append("node")

    collect = ci.ruby.collect

    def gems(root, directory, job, request, tool):
        assert job.ledger.sections["nodeExecutions"] == assessment.digest(
            assessment.encode(job.node_executions)
        )
        collect(root, directory, job, request, tool)
        assert "pytest execution" not in job.exits
        if missing == "pytest-ruby":
            assert job.ruby_executions[ruby_case.SUITE]["admitted"]
        else:
            assert not job.ruby_executions
        stages.append("ruby")
        (tmp_path / "released").touch(exist_ok=False)

    def answer(job, work, record, data):
        stages.append("shared")
        assert job.ledger.sections["nodeExecutions"] == assessment.digest(
            assessment.encode(job.node_executions)
        )
        if missing == "pytest-ruby":
            assert job.ledger.sections["rubyExecutions"] == assessment.digest(
                assessment.encode(job.ruby_executions)
            )
        assert (tmp_path / "continued").exists()
        receive(job, work, record, data if missing == "native" else b"")

    def link(job):
        stages.append("bind")
        assert job.ledger.sections["pytestExecutions"] == assessment.digest(
            assessment.encode(job.pytest_executions)
        )
        bind(job)

    monkeypatch.setattr(ci, "native", gated("dotnet", ci.native))
    monkeypatch.setattr(ci, "node_suites", gated("node", ci.node_suites))
    monkeypatch.setattr(node_execution, "close", close_node)
    monkeypatch.setattr(ci.ruby, "collect", gated("ruby", gems))
    monkeypatch.setattr(pytest_execution, "receive", answer)
    monkeypatch.setattr(ci.Verdict, "bind", link)
    saved = run_ci(root, tmp_path, eng_assembly, monkeypatch)
    assert "plan" in saved["gaps"] and saved["assessment"]["admitted"]
    assert stages == ["dotnet", "node", "ruby", "shared", "bind"]
    assert saved["exits"][delivery] == 0
    assert saved["pytestExecutions"]["."]["admitted"] == (missing == "native")
    item = "repo/tests/test_window.py::test_wait call"
    (case,) = saved["selected"][target]
    if missing == "native":
        assert "C# test input " + loose in saved["gaps"]
        assert saved["outcomes"][target][case] == ["passed"]
        assert saved["outcomes"]["repository"][item] == ["failed"]
        assert "repository " + item in saved["failures"]
        assert saved["exits"]["pytest execution"] == 1
    else:
        assert "pytest execution" in saved["gaps"]
        assert saved["exits"]["pytest execution"] == 0
        assert saved["outcomes"]["repository"][item] == ["passed"]
        if missing == "pytest":
            assert saved["outcomes"][target][case] == ["failed"]
            assert target + " " + case in saved["failures"]
        else:
            suite = ruby_case.SUITE
            assert saved["outcomes"][target][case] == ["passed"]
            assert saved["exits"][suite] == saved["exits"]["eng " + suite] == 1
            assert saved["outcomes"][suite][ruby_case.FIRST] == ["failed"]
            assert suite + " " + ruby_case.FIRST in saved["failures"]
            record = saved["rubyExecutions"][suite]
            starts = tmp_path / "native programs/starts"
            assert starts.read_text().splitlines() == [record["order"]["invocation"]]
