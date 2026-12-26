"""PLATFORM-008: check target identity and completion via real CLI processes."""

import json
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from repo.scripts import (
    assessment,
    ci,
    dotnet_execution,
    dotnet_setup,
    process_receipt,
    trx,
)
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT, copy_working_files
from scopes.eng.tests.test_dotnet_execution import calls, environment, git

FIRST = f"native {ci.ENG_TESTS} [net10.0]"
SECOND = f"native {ci.ENG_TESTS} [net11.0]"
SUPPORT = "tests/Support/Support.csproj"
HELPER = f"native {SUPPORT} [net11.0]"
CASE = "Prices.Read"


def workspace(root):
    for path in (ci.ENG_TESTS, SUPPORT):
        project = root / path
        project.parent.mkdir(parents=True)
        project.write_text("<Project />\n")
        project.with_suffix(".cs").write_text("class Test {}\n")


def exercise(root, base, entry, kind, patch):
    base.mkdir()
    env = environment(
        base, "failed" if kind in ("duplicateFailed", "lostFailed") else kind
    )
    for key in ("NET_LOG", "NET_FAULT", "REAL_HOST", "PATH"):
        patch.setenv(key, env[key])
    patch.setenv("NET_MULTIPLE", "1")
    original = process_receipt.receive

    def deliver(job, name, record, reply, output, **kwargs):
        if name == FIRST and kind != "occupied":
            if kind in ("lost", "lostFailed"):
                reply = b""
            else:
                doc = json.loads(reply)
                receipt = doc["dotnetExecution"]
                if kind == "missing":
                    del receipt["nativeExit"]
                if kind == "other":
                    receipt["order"]["framework"] = "net11.0"
                if kind == "prior":
                    receipt["order"]["attempt"] = "old"
                if kind == "selection":
                    receipt["order"]["cases"] = ["Prices.Different"]
                if kind == "wrongExit":
                    record["exit"] = 1
                if kind == "bytes":
                    receipt["outputHash"] = "0" * 64
                if kind == "lostCommand":
                    del receipt["command"]
                if kind == "damagedCommand":
                    receipt["command"] = 1
                if kind == "wrongCommand":
                    receipt["command"][2] = "another assembly"
                reply = json.dumps(doc).encode()
                if kind in ("duplicateFailed", "duplicateStatus"):
                    reply = b'{"status":"ok",' + reply[1:]
        original(job, name, record, reply, output, **kwargs)

    patch.setattr(process_receipt, "receive", deliver)
    job = ci.Verdict()
    tool = None if kind == "noTool" else (entry, ci.build_info(entry))
    ci.native(root, base / "job", job, tool)
    return job


def launched(base):
    return [
        cmd
        for _, cmd in calls(base)
        if any(x.startswith("--Logger:") or x == "--report-trx" for x in cmd)
    ]


@pytest.mark.tlc
def test_dotnet_delivery_oracle(
    git_worktree: Path,
    eng_assembly: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workspace(git_worktree)
    output = tmp_path / "observations"
    expect_states(
        run_tlc(
            ROOT / "repo",
            tmp_path,
            "DotnetDeliveryOracle",
            "DotnetDeliveryOracle",
            trace=output,
        ),
        240,
        branches=1,
    )
    remaining = set(
        "ok failed build discovery helper lost missing other wrongExit prior selection bytes foreign partial both noTool".split()
    )
    for line in output.read_text().splitlines():
        kind, passed, failed, gap, first = json.loads("[" + line[2:-2] + "]")
        remaining.remove(kind)
        base = tmp_path / kind
        with monkeypatch.context() as patch:
            job = exercise(git_worktree, base, eng_assembly, kind, patch)
        commands = launched(base)
        assert (
            not job.finish(),
            bool(job.failures),
            bool(job.gaps),
            len(commands),
        ) == (bool(passed), bool(failed), bool(gap), 1 + first), line
        assert job.outcomes[SECOND] == {CASE: ["passed"]} and job.exits[SECOND] == 0
        assert [Path(cmd[2]).parent.name for cmd in commands] == (
            ["net10.0"] if first else []
        ) + ["net11.0"]
        assert HELPER not in job.exits and HELPER not in job.selections
        if kind != "helper":
            assert job.expansion.builds[HELPER] == "helper"
        if kind in ("build", "discovery"):
            assert FIRST not in job.exits and FIRST not in job.selections
        if kind in ("failed", "both"):
            assert (
                job.outcomes[FIRST] == {CASE: ["failed"]}
                and FIRST + " " + CASE in job.failures
            )
        if kind == "lost":
            assert FIRST not in job.exits and job.exits["eng " + FIRST] == 0
        if kind == "noTool":
            assert not any(name.startswith("eng ") for name in job.exits)
            assert not any(row["admitted"] for row in job.dotnet_executions.values())
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault,prop",
    [
        ("RetryTarget", "OneDispatch"),
        ("TrustTargetExit", "ExactDelivery"),
        ("TrustTrxRows", "ExactDelivery"),
        ("StopAfterFailure", "Eventual"),
    ],
)
def test_dotnet_delivery_fault(fault: str, prop: str, tmp_path: Path):
    result = run_tlc(ROOT / "repo", tmp_path, "DotnetDeliveryOracle", fault)
    if prop == "Eventual":
        assert (
            result.returncode == 13
            and "Temporal properties were violated" in result.stdout
        )
        assert "Stuttering" in result.stdout
    else:
        expect_invariant(result, prop)


@pytest.mark.parametrize(
    "fault",
    ["restore", "methods", "absentFailed", "interrupted", "wrongCommand", "mtpFailure"],
)
def test_target_continuity(
    fault: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workspace(git_worktree)
    job = exercise(git_worktree, tmp_path / "run", eng_assembly, fault, monkeypatch)
    assert job.finish() == 1 and job.expansion.builds[HELPER] == "helper"
    if fault in ("restore", "methods"):
        assert FIRST not in job.exits
        assert job.failures == {
            ("native " + ci.ENG_TESTS + " restore")
            if fault == "restore"
            else FIRST + " methods"
        }
    if fault != "restore":
        assert job.exits[SECOND] == 0 and job.dotnet_executions[SECOND]["admitted"]
    if fault == "wrongCommand":
        assert "eng " + FIRST in job.gaps and FIRST not in job.outcomes
    if fault in ("absentFailed", "interrupted"):
        assert FIRST in job.failures and "eng " + FIRST in job.gaps
        assert job.exits[FIRST] == (143 if fault == "interrupted" else 1)
    if fault == "mtpFailure":
        assert job.failures == {"eng " + FIRST, FIRST, FIRST + " id"} and not job.gaps
        assert job.outcomes[FIRST] == {"id": ["failed"]}


def test_unbound_discovery(
    monkeypatch: pytest.MonkeyPatch,
    git_worktree: Path,
    eng_assembly: Path,
    tmp_path: Path,
):
    workspace(git_worktree)
    original = subprocess.run

    def substitute(args, *pos, **options):
        if "--ListTests" in args and "net11.0" in args[2]:
            args[2] = args[2].replace("net11.0", "net10.0")
        return original(args, *pos, **options)

    monkeypatch.setattr(subprocess, "run", substitute)
    work = tmp_path / "test"
    job = exercise(git_worktree, work, eng_assembly, "ok", monkeypatch)
    assert job.gaps and not job.failures
    assert job.exits[FIRST] == 0 and SECOND not in job.exits
    assert len(launched(work)) == 1
    lists = [cmd for _, cmd in calls(work) if "--ListTests" in cmd]
    assert len(lists) == 2 and lists[0] == lists[1]


def test_target_closure(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workspace(git_worktree)
    job = exercise(git_worktree, tmp_path / "run", eng_assembly, "ok", monkeypatch)
    assert not job.finish()
    request = {
        "candidate": "worktree",
        "attempt": job.dotnet_setup[ci.ENG_TESTS]["attempt"],
    }
    # No driver checkpoint has run. A later stage must not be able
    # to substitute a sibling receipt, even for the same display ID.
    assert job.ledger.deliveries == {
        name: assessment.digest(assessment.encode(record))
        for name, record in job.dotnet_executions.items()
    }
    projects = {ci.ENG_TESTS, SUPPORT}
    assert set(job.ledger.setups) == {"native " + path for path in projects} | {
        FIRST,
        SECOND,
        HELPER,
    }
    helper = job.dotnet_setup[SUPPORT]["targets"]["net11.0"]
    assert job.ledger.setups[HELPER]["inputs"] == assessment.digest(
        assessment.encode(helper["inputs"])
    )
    for kind in (
        "missing",
        "exit",
        "extra",
        "tool",
        "subject",
        "runtime",
        "cases",
        "items",
        "helper",
        "hash",
        "helperEvidence",
        "listInput",
        "setup",
        "build",
    ):
        v = deepcopy(job)
        record = v.dotnet_executions[FIRST]
        if kind == "missing":
            del v.dotnet_executions[FIRST]
        if kind == "exit":
            del v.exits[FIRST]
        if kind == "extra":
            v.dotnet_executions[HELPER] = record
        if kind == "tool":
            v.inputs["eng " + FIRST].pop()
        if kind == "subject":
            record["order"]["attempt"] = "another"
        if kind == "runtime":
            record["order"]["framework"] = "net11.0"
        if kind == "cases":
            v.selections[FIRST] = ["Other"]
        if kind == "items":
            v.outcomes[FIRST].clear()
        if kind == "helper":
            del v.expansion.builds[HELPER]
        if kind == "hash":
            record["receipt"]["outputHash"] = "1" * 64
        if kind == "helperEvidence":
            del v.dotnet_setup[SUPPORT]["targets"]["net11.0"]["build"]["hash"]
        if kind == "listInput":
            record["order"]["listCommand"][2] = "sibling.dll"
        if kind == "setup":
            v.dotnet_setup[ci.ENG_TESTS]["restore"]["exit"] = 1
        if kind == "build":
            v.dotnet_setup[ci.ENG_TESTS]["targets"]["net10.0"]["build"]["hash"] = (
                "0" * 64
            )
        dotnet_execution.close(
            v,
            git_worktree,
            request,
            (eng_assembly, ci.build_info(eng_assembly)),
            projects,
        )
        assert v.gaps and v.finish() == 1, kind


@pytest.mark.parametrize("lost", [False, True])
def test_dotnet_refused_slot(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
    lost: bool,
):
    workspace(git_worktree)
    communicate = subprocess.Popen.communicate

    def occupy(process, *args, **kwargs):
        if (
            process.args[-2:] != ["execute", "dotnet"]
            or json.loads(args[0])["framework"] != "net10.0"
        ):
            return communicate(process, *args, **kwargs)
        order = json.loads(args[0])
        work = Path(order["directory"])
        assert work.resolve().is_relative_to(base)
        marker = assessment.digest(b"prior" if lost else args[0])
        (work / "test.started").write_text(marker)
        (work / "tests.trx").write_text(
            f'<TestRun xmlns="{trx.NS[1:-1]}"><Results>'
            f'<UnitTestResult testName="{CASE}" testId="1" executionId="a" outcome="Failed"/>'
            f'</Results><TestDefinitions><UnitTest id="1" name="{CASE}"><Execution id="a"/>'
            f'<TestMethod codeBase="{order["assembly"]}"/></UnitTest></TestDefinitions>'
            '<ResultSummary outcome="Failed"><Counters total="1" executed="1" passed="0" failed="1"/></ResultSummary></TestRun>'
        )
        out, err = communicate(process, *args, **kwargs)
        assert b"fresh report" in out and "dotnetExecution" not in json.loads(out)
        return (b"" if lost else out), err

    monkeypatch.setattr(subprocess.Popen, "communicate", occupy)
    base = tmp_path / "occupied"
    job = exercise(git_worktree, base, eng_assembly, "occupied", monkeypatch)
    assert [Path(cmd[2]).parent.name for cmd in launched(base)] == ["net11.0"]
    assert job.exits["eng " + FIRST] == 1 and "eng " + FIRST in job.gaps
    assert FIRST not in job.exits and job.outcomes[SECOND] == {CASE: ["passed"]}
    assert FIRST + " " + CASE not in job.failures and FIRST not in job.outcomes


def test_lost_reply_keeps_target_failure(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workspace(git_worktree)
    base = tmp_path / "lost"
    job = exercise(git_worktree, base, eng_assembly, "lostFailed", monkeypatch)
    assert "eng " + FIRST in job.gaps and FIRST not in job.exits
    assert FIRST + " " + CASE in job.failures
    assert job.outcomes[FIRST] == {CASE: ["failed"]}
    assert job.exits[SECOND] == 0 and len(launched(base)) == 2


def test_duplicate_status_keeps_target_failure(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workspace(git_worktree)
    base = tmp_path / "duplicate"
    job = exercise(git_worktree, base, eng_assembly, "duplicateFailed", monkeypatch)
    assert "eng " + FIRST in job.gaps and not job.dotnet_executions[FIRST]["admitted"]
    assert job.exits[FIRST] == 1 and FIRST in job.failures
    assert (
        job.outcomes[FIRST] == {CASE: ["failed"]} and FIRST + " " + CASE in job.failures
    )
    assert job.dotnet_executions[SECOND]["admitted"] and len(launched(base)) == 2


@pytest.mark.parametrize(
    "fault", ["ok", "lostCommand", "damagedCommand", "duplicateStatus"]
)
def test_lost_target_does_not_repeat_or_replace(
    fault: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workspace(git_worktree)
    read = dotnet_setup.read_output

    def replace(file):
        data = read(file)
        if file.name == "tests.trx":
            file.write_bytes(b"later")
            if file.parent.name == "0":
                return data.replace(b"Passed", b"Failed")
        return data

    monkeypatch.setattr(dotnet_setup, "read_output", replace)
    base = tmp_path / "run"
    job = exercise(git_worktree, base, eng_assembly, fault, monkeypatch)
    assert "eng " + FIRST in job.gaps and FIRST not in job.outcomes
    assert job.dotnet_executions[FIRST]["rejectedOutput"]
    assert not job.failures and job.outcomes[SECOND] == {CASE: ["passed"]}
    assert len(launched(base)) == 2


@pytest.mark.parametrize("runner,item", [("mtp", "1"), ("vstest", "A")])
@pytest.mark.parametrize("scenario", ["otherRun", "failedSummary", "deep"])
def test_inner_failure_scope(runner: str, item: str, scenario: str) -> None:
    fields = 'testName="A" testId="1" executionId="a"'
    failure = f'<UnitTestResult {fields} outcome="Failed"/>'
    definition = (
        '<UnitTest id="1" name="A"><Execution id="a"/>'
        '<TestMethod codeBase="/tmp/A.dll"/></UnitTest>'
    )
    summary = "Completed"
    if scenario == "otherRun":
        foreign = definition.replace("/tmp/A.dll", "/tmp/B.dll")
        child = (
            f"<TestRun><Results>{failure}</Results>"
            f"<TestDefinitions>{foreign}</TestDefinitions></TestRun>"
        )
    elif scenario == "failedSummary":
        child = failure.replace('executionId="a"', 'executionId="unrelated"')
        summary = "Failed"
    else:
        child = (
            f'<UnitTestResult {fields} outcome="Passed">'
            f"<InnerResults>{failure}</InnerResults></UnitTestResult>"
        )
    xml = (
        f'<TestRun xmlns="{trx.NS[1:-1]}"><Results>'
        f'<UnitTestResult {fields} outcome="Passed"><InnerResults>{child}</InnerResults>'
        f"</UnitTestResult></Results><TestDefinitions>{definition}</TestDefinitions>"
        f'<ResultSummary outcome="{summary}"><Counters total="1" executed="1"'
        ' passed="1" failed="0"/></ResultSummary></TestRun>'
    )
    job = ci.Verdict()
    job.select(FIRST, [item])
    trx.project(job, FIRST, Path("/tmp/A.dll"), runner, [item], xml.encode())
    assert FIRST + " structure" in job.gaps
    if scenario == "deep":
        assert job.outcomes[FIRST] == {item: ["failed", "passed"]}
        assert job.failures == {FIRST + " " + item}
    else:
        assert job.outcomes[FIRST] == {item: ["passed"]}
        assert job.failures == (
            {FIRST + " summary"} if scenario == "failedSummary" else set()
        )


@pytest.mark.parametrize("fault,item", [("nested", CASE), ("mtpNested", "id")])
def test_conflicting_inner_result(
    fault: str,
    item: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The real supervisor seals the conflict; this is not a late edit.
    workspace(git_worktree)
    base = tmp_path / "mixed"
    job = exercise(git_worktree, base, eng_assembly, fault, monkeypatch)
    assert job.dotnet_executions[FIRST]["admitted"]
    assert job.exits[FIRST] == job.exits["eng " + FIRST] == 0
    assert job.outcomes[SECOND] == {item: ["passed"]} and len(launched(base)) == 2
    assert job.finish() == 1 and job.failures == {FIRST + " " + item}
    assert job.outcomes[FIRST] == {item: ["failed", "passed"]}
    assert {FIRST + " structure", FIRST + " " + item} <= job.gaps


@pytest.mark.parametrize(
    "fault",
    [
        "nestedPass",
        "nestedOnly",
        "unboundFailure",
        "foreignElement",
        "unexpectedKind",
        "hiddenDefinition",
        "hiddenSummary",
        "hiddenCounters",
    ],
)
def test_nonflat_report(fault: str) -> None:
    good = '<UnitTestResult testName="A" testId="1" executionId="a" outcome="Passed"/>'
    definition = (
        '<UnitTest id="1" name="A"><Execution id="a"/>'
        '<TestMethod codeBase="/tmp/A.dll"/></UnitTest>'
    )
    counters = '<Counters total="1" executed="1" passed="1" failed="0"/>'
    rows = good
    extra = ""
    if fault == "nestedPass":
        rows = good[:-2] + f"><InnerResults>{good}</InnerResults></UnitTestResult>"
    elif fault == "nestedOnly":
        rows = f"<InnerResults>{good}</InnerResults>"
    elif fault == "unboundFailure":
        bad = good.replace('executionId="a"', 'executionId="b"').replace(
            "Passed", "Failed"
        )
        rows += f"<InnerResults>{bad}</InnerResults>"
    elif fault == "foreignElement":
        extra = '<UnitTestResult xmlns="" outcome="Failed"/>'
    elif fault == "unexpectedKind":
        rows += '<TestResultAggregation outcome="Failed"/>'
    elif fault == "hiddenDefinition":
        extra = f"<Extra>{definition}</Extra>"
    elif fault == "hiddenSummary":
        extra = '<Extra><ResultSummary outcome="Failed"/></Extra>'
    elif fault == "hiddenCounters":
        extra = f"<Extra>{counters}</Extra>"
    xml = (
        f'<TestRun xmlns="{trx.NS[1:-1]}"><Results>{rows}</Results>'
        f"<TestDefinitions>{definition}</TestDefinitions>{extra}"
        f'<ResultSummary outcome="Completed">{counters}</ResultSummary></TestRun>'
    )
    job = ci.Verdict()
    job.select(FIRST, ["A"])
    trx.project(job, FIRST, Path("/tmp/A.dll"), "vstest", ["A"], xml.encode())
    assert FIRST + " structure" in job.gaps and not job.failures
    assert job.outcomes[FIRST] == ({} if fault == "nestedOnly" else {"A": ["passed"]})


@pytest.mark.parametrize(
    "issue", ["foreign", "swap", "aborted", "counters", "doctype", "repeated"]
)
def test_native_definitions(issue: str):
    path = Path("/tmp/Prices.dll")
    source = str(path) if issue != "foreign" else "/tmp/Other.dll"
    identifier = "2" if issue != "swap" else "1"
    second = f'<UnitTestResult testName="B" testId="{identifier}" executionId="b" outcome="Passed"/>'
    xml = (
        ("<!DOCTYPE TestRun>" if issue == "doctype" else "")
        + f'<TestRun xmlns="{trx.NS[1:-1]}"><Results>'
        '<UnitTestResult testName="A" testId="1" executionId="a" outcome="Failed"/>'
        + second
        * (2 if issue == "repeated" else 1)
        + f'</Results><TestDefinitions><UnitTest id="1" name="A"><Execution id="a"/><TestMethod codeBase="{path}"/></UnitTest>'
        f'<UnitTest id="2" name="B"><Execution id="b"/><TestMethod codeBase="{source}"/></UnitTest></TestDefinitions>'
        '<ResultSummary outcome="Failed"><Counters total="2" passed="1" failed="1" executed="2"/></ResultSummary></TestRun>'
    )
    if issue == "counters":
        xml = xml.replace('total="2"', 'total="1"')
    if issue == "aborted":
        xml = xml.replace(
            'ResultSummary outcome="Failed"', 'ResultSummary outcome="Aborted"'
        )
    job = ci.Verdict()
    job.select(FIRST, ["A", "B"])
    with job.checking(FIRST):
        trx.project(job, FIRST, path, "vstest", ["A", "B"], xml.encode())
    if issue == "doctype":
        assert job.gaps == {FIRST} and not job.outcomes
        return
    assert job.failures == {FIRST + " A"}
    assert bool(job.gaps) == (issue != "repeated")
    if issue in ("foreign", "swap"):
        assert FIRST + " B" in job.gaps and "B" not in job.outcomes[FIRST]


def test_worktree_test_dotnet(git_worktree: Path, tmp_path: Path):
    root = git_worktree
    copy_working_files(
        ROOT,
        root,
        "global.json",
        "repo/__init__.py",
        "repo/scripts",
        "scopes/eng/src",
        ci.ENG_TESTS,
        "scopes/eng/tests/Eng.Tests/packages.lock.json",
    )
    file = (root / ci.ENG_TESTS).with_name("Example.cs")
    file.write_text(
        "using Microsoft.VisualStudio.TestTools.UnitTesting;\n[TestClass] public sealed class Example {\n[TestMethod] public void Check()=>Assert.IsTrue(true);\n}\n"
    )
    git(root, "add", ".")
    git(root, "commit", "-qm", "test: Prepare Suite")
    head = git(root, "rev-parse", "HEAD")
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("PYTHONPATH", None)
    args = [sys.executable, "-m", "repo.scripts", "test-dotnet"]
    subprocess.run(args, cwd=root, env=env, check=True)
    file.write_text(file.read_text().replace("true", "false"))
    loose = file.parents[1] / "Loose.cs"
    loose.write_text("class Loose {}\n")
    report = tmp_path / "local.json"
    command = [*args, "--report", report]
    assert subprocess.run(command, cwd=root, env=env).returncode == 1
    assert git(root, "rev-parse", "HEAD") == head
    data = report.read_bytes()
    result = json.loads(data)
    assert result["request"]["candidate"] == "worktree" and "plan" not in result
    assert result["gaps"] == ["C# test input " + str(loose.relative_to(root))]
    assert result["exits"][SECOND] != 0 and result["exits"]["eng " + SECOND] == 1
    (case,) = result["selected"][SECOND]
    assert result["outcomes"][SECOND] == {case: ["failed"]}
    assert SECOND + " " + case in result["failures"]
    assert (
        subprocess.run(command, cwd=root, env=env).returncode == 1
        and report.read_bytes() == data
    )
    assert (
        subprocess.run(
            [*args, "--report", root / "out.json"], cwd=root, env=env
        ).returncode
        == 1
    )
    assert not (root / "out.json").exists()


@pytest.mark.parametrize("failed", [False, True])
def test_swapped_definitions(failed: bool):
    # Exchange *both* IDs. Every key remains valid and all rows refer to one DLL.
    status = "Failed" if failed else "Passed"
    summary = "Failed" if failed else "Completed"
    xml = (
        f'<TestRun xmlns="{trx.NS[1:-1]}"><Results>'
        f'<UnitTestResult testName="A" testId="2" executionId="b" outcome="{status}"/>'
        '<UnitTestResult testName="B" testId="1" executionId="a" outcome="Passed"/>'
        '</Results><TestDefinitions><UnitTest id="1" name="A"><Execution id="a"/><TestMethod codeBase="/tmp/A.dll"/></UnitTest>'
        '<UnitTest id="2" name="B"><Execution id="b"/><TestMethod codeBase="/tmp/A.dll"/></UnitTest></TestDefinitions>'
        f'<ResultSummary outcome="{summary}"><Counters total="2" executed="2" passed="{2 - int(failed)}" failed="{int(failed)}"/></ResultSummary></TestRun>'
    )
    job = ci.Verdict()
    job.select(FIRST, ["A", "B"])
    trx.project(job, FIRST, Path("/tmp/A.dll"), "vstest", ["A", "B"], xml.encode())
    assert FIRST + " definition" in job.gaps
    assert not job.outcomes[FIRST] and not job.failures
