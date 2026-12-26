"""PLATFORM-006/007: one sealed attempt, native observations and bounded details."""

import json
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from repo.scripts import (
    __main__,
    assessment,
    ci,
    node,
    node_diagnostics,
    node_execution,
)
from repo.tests.test_node import commit_workspace
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT, copy_working_files
from scopes.eng.tests.test_node_execution import (
    FILE,
    ITEM,
    VERSION,
    calls,
    execute,
    git,
    member,
    programs,
    setup,
)

PREFIX = "node " + VERSION + " reader"
TEST = PREFIX + " test"
BUILD = PREFIX + " build"


@pytest.mark.tlc
def test_node_delivery_oracle(
    eng_assembly: Path,
    tmp_path: Path,
    git_worktree: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    trace = tmp_path / "rows"
    expect_states(
        run_tlc(
            ROOT / "repo",
            tmp_path,
            "NodeDeliveryOracle",
            "NodeDeliveryOracle",
            trace=trace,
        ),
        105,
        branches=1,
    )
    expected = {
        "ok",
        "failed",
        "stale",
        "candidate",
        "runtime",
        "member",
        "operation",
        "selection",
        "duplicate",
        "missing",
        "lost",
        "wrongExit",
        "changed",
        "both",
        "noTool",
    }
    # Drive the production workflow through closure for each delivery.
    # Only the boundary under test changes after a real native answer.
    member(git_worktree, ["typecheck", "test", "build"])
    request = {"candidate": commit_workspace(git_worktree), "attempt": "bound"}
    tool = (eng_assembly, ci.build_info(eng_assembly))
    receive = node_execution.receive
    monkeypatch.setattr(node, "versions", lambda _: [VERSION])
    for line in trace.read_text().splitlines():
        kind, passed, failure, gap = json.loads("[" + line[2:-2] + "]")
        expected.remove(kind)
        work = tmp_path / kind
        work.mkdir()
        env = programs(work, fault="failed" if kind in ("failed", "both") else "")
        monkeypatch.setattr(node, "environment", lambda *_, env=env: env)

        def deliver(job, label, record, answer, output, kind=kind):
            reply = json.loads(answer)
            receipt = reply["nodeExecution"]
            actual = receipt["order"]
            if label == TEST:
                if kind == "stale":
                    actual["runtime"]["attempt"] = "previous"
                if kind == "candidate":
                    actual["runtime"]["candidate"] = "other"
                if kind == "runtime":
                    actual["runtime"]["node"]["version"] = "22.0.0"
                if kind == "member":
                    actual["member"] = "other"
                if kind == "operation":
                    actual["step"] = "lint"
                if kind == "selection":
                    actual["cases"] = ["different"]
                if kind == "missing":
                    del receipt["nativeExit"]
                if kind == "lost":
                    reply.clear()
                if kind == "wrongExit":
                    record["exit"] = 1
                if kind in ("changed", "both"):
                    output = b"changed"
                if kind == "noTool":
                    del actual["tool"]
                    del record["order"]["tool"]
            data = json.dumps(reply).encode()
            receive(job, label, record, data, output)
            if label == TEST and kind == "duplicate":
                receive(job, label, record, data, output)

        monkeypatch.setattr(node_execution, "receive", deliver)
        job = ci.Verdict(tools={"pnpm": "12.0.0"})
        ci.node_suites(git_worktree, work / "job", job, tool=tool, request=request)
        assert [args[1] for _, _, _, args in calls(work) if args[0] == "run"] == [
            "typecheck",
            "test",
            "build",
        ]
        assert job.exits[BUILD] == 0 and job.node_executions[BUILD]["admitted"]
        assert (not job.finish(), bool(job.failures), bool(job.gaps)) == (
            bool(passed),
            bool(failure),
            bool(gap),
        ), line
    assert not expected


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault", ["TrustNodeSubject", "IgnoreNodeBytes", "RetryStep", "StopOnFailure"]
)
def test_node_delivery_fault(tmp_path: Path, fault: str):
    result = run_tlc(ROOT / "repo", tmp_path, "NodeDeliveryOracle", fault)
    if fault == "StopOnFailure":
        assert (
            result.returncode == 13
            and "Temporal properties were violated" in result.stdout
        )
        assert "Stuttering" in result.stdout
    else:
        expect_invariant(
            result, "NoReplay" if fault == "RetryStep" else "ExactDelivery"
        )


def test_diagnostic_projection(tmp_path: Path):
    owner = tmp_path / "runtime" / "member"
    path = owner / FILE
    detail = node_diagnostics.describe(
        owner,
        FILE.removeprefix("tests/"),
        [
            "",
            f"\x1b[31mError: failure in {owner}\x1b[0m\n    at {tmp_path}/ignored:33:44\n    at {path}:13:7\n    at other",
        ],
    )
    assert detail == {
        "detail": "summary",
        "message": "Error: failure in <member>",
        "line": 13,
        "column": 7,
    }
    for msg in [
        "Error: token=do-not-record",
        "Cookie: data",
        "Authorization: test",
        "https://example.invalid/a",
        "Error: " + str(tmp_path / "elsewhere"),
        "::warning::not a command",
        "a\x00b",
        "x\u202ey",
        "\x1b]8;;bad\x07foo",
        "a" * 70000,
    ]:
        assert node_diagnostics.describe(owner, FILE, [msg]) == {"detail": "withheld"}
    for msgs in [None, [None], [], [123], ["  "], ["at /some/stack:1:1"]]:
        assert node_diagnostics.describe(owner, FILE, msgs) == {"detail": "unavailable"}
    long = "word " * 180
    assert node_diagnostics.describe(owner, FILE, [long]) == {
        "detail": "shortened",
        "message": long[:512],
    }
    job = ci.Verdict()
    for i in range(25):
        node_diagnostics.record(job, TEST, "assertion", f"case {i}", detail)
    assert len(job.node_diagnostics[TEST]["items"]) == 20
    assert job.node_diagnostics[TEST]["omitted"] == 5


def test_file_and_case_findings_survive_cleanup(tmp_path: Path):
    owner = tmp_path / "package"
    owner.mkdir()
    test = str(owner / FILE)
    listing = [{"name": "first", "file": test}]
    case: dict = {
        "title": "first",
        "ancestorTitles": [],
        "status": "failed",
        "failureMessages": ["Error: example\n    at " + test + ":8:2"],
    }
    file = {
        "name": test,
        "status": "failed",
        "message": "Error: module failure",
        "assertionResults": [case, case],
    }
    result = {
        "testResults": [file, None],
        "success": False,
        "snapshot": {"raw": "not retained"},
    }
    job = ci.Verdict(node_versions=[VERSION])
    job.select(TEST, [ITEM])
    node.compare(owner, listing, result, job, TEST)
    shutil.rmtree(owner)
    report = job.save(tmp_path / "after.json", {"attempt": "test"})
    stored = json.loads(report.read_bytes())
    assert (
        "not retained" not in report.read_text()
        and str(owner) not in report.read_text()
    )
    assert stored["nodeDiagnostics"] == {
        TEST: {
            "items": [
                {
                    "kind": "file",
                    "item": "example.test.ts",
                    "message": "Error: module failure",
                    "detail": "summary",
                },
                {
                    "kind": "assertion",
                    "item": ITEM,
                    "message": "Error: example",
                    "detail": "summary",
                    "line": 8,
                    "column": 2,
                },
            ],
            "omitted": 0,
        }
    }
    assert stored["outcomes"][TEST] == {ITEM: ["failed"]}
    assert set(stored["failures"]) == {
        TEST,
        TEST + " " + ITEM,
        TEST + " example.test.ts",
    }
    assert stored["gaps"] == [TEST + " invalid Vitest result"]
    for messages in (None, [], [None], ["secret=withheld"]):
        new = ci.Verdict()
        new.select(TEST, [ITEM])
        case["failureMessages"] = messages
        node.compare(owner, listing, result, new, TEST)
        assert TEST + " " + ITEM in new.failures
        assert "message" not in new.node_diagnostics[TEST]["items"][1]
    file["assertionResults"] = []
    file["message"] = ""
    other = ci.Verdict()
    other.select(TEST, [ITEM])
    node.compare(owner, listing, result, other, TEST)
    assert other.node_diagnostics[TEST]["items"] == [
        {"kind": "file", "item": "example.test.ts", "detail": "unavailable"}
    ]


def run_workspace(
    root: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    tool: tuple[Path, str] | None,
    fault: str = "",
    versions: tuple[str, ...] = (VERSION,),
):
    member(root)
    request = {"candidate": commit_workspace(root), "attempt": "bound"}
    monkeypatch.setattr(node, "versions", lambda _: list(versions))
    monkeypatch.setattr(
        node,
        "environment",
        lambda _, v: programs(tmp_path, v, fault if v == versions[0] else ""),
    )
    job = ci.Verdict(tools={"pnpm": "12.0.0"})
    ci.node_suites(root, tmp_path / "job", job, tool=tool, request=request)
    return job, request


@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "mixed",
        "truncated",
        "failedMissing",
        "foreign",
        "build",
        "install",
        "members",
        "prerequisite",
        "unicode-list",
        "delimiter",
        "duplicate",
        "empty",
        "discovery",
    ],
)
def test_step_progress(
    fault: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    versions = (VERSION, "22.0.0")
    job, request = run_workspace(
        git_worktree,
        tmp_path,
        monkeypatch,
        (eng_assembly, ci.build_info(eng_assembly)),
        fault,
        versions,
    )
    saved = json.loads(job.save(tmp_path / "job.json", request).read_bytes())
    if fault == "ok":
        # References exist before the host can checkpoint the whole stage.
        assert job.ledger.deliveries == {
            label: assessment.digest(assessment.encode(record))
            for label, record in job.node_executions.items()
        }
        assert job.ledger.node_runtimes == {
            v: assessment.digest(assessment.encode(job.node_setup[v]["runtime"]))
            for v in versions
        }
        assert job.ledger.node_listings == {
            label: record["order"]["listingHash"]
            for label, record in job.node_executions.items()
            if label.endswith(" test")
        }
    assert saved["exits"]["node 22.0.0 reader test:delivery"] == 0
    assert saved["selected"]["node 22.0.0 reader test"] == [ITEM]
    assert not any("22.0.0" in x for x in saved["failures"] + saved["gaps"])
    issued = [
        args[1]
        for version, _, _, args in calls(tmp_path)
        if version == VERSION and args[0] == "run"
    ]
    expected = ["lint", "typecheck", "test", "build", "test:delivery"]
    if fault in ("install", "members", "prerequisite"):
        expected = []
        assert saved["nodeSetup"][VERSION][fault + "Exit"] == 1
        assert not any("unexpected" in gap for gap in saved["gaps"])
        assert saved["failures"] == ["node " + VERSION + " " + fault]
        assert TEST not in saved["exits"]
    if fault == "discovery":
        expected.remove("test")
    assert issued == expected
    assert (job.finish() == 0) == (fault == "ok")
    if fault in ("duplicate", "empty", "unicode-list", "delimiter"):
        if fault in ("unicode-list", "delimiter"):
            assert job.selections[TEST] == [ITEM]
        if fault == "delimiter":
            path = "ambiguous::name.test.ts"
            assert TEST + " " + path in job.failures
            assert any(
                item["kind"] == "file"
                and item["item"] == path
                and item["message"] == "Error: ambiguous file failed"
                for item in job.node_diagnostics[TEST]["items"]
            )
        assert TEST + " selection" in job.gaps and job.exits[TEST] == 1
        assert TEST + " " + ITEM in job.failures
        assert job.outcomes[TEST][ITEM] == ["failed"]
        assert not job.node_executions[TEST]["admitted"]
        assert job.exits[BUILD] == 0
    if fault == "build":
        assert (
            job.exits[BUILD] == 17 and job.exits["eng " + BUILD] == 1 and not job.gaps
        )
        assert job.node_diagnostics[BUILD]["items"] == [
            {"kind": "process", "detail": "job-log"}
        ]
    if fault == "mixed":
        assert TEST + " " + ITEM in job.failures and job.gaps
        assert (
            job.node_diagnostics[TEST]["items"][0]["message"] == "Error: missing detail"
        )
    if fault in ("failedMissing", "truncated"):
        assert job.exits[TEST] == 1 and TEST in job.failures and job.gaps
    if fault == "foreign":
        assert job.gaps and not job.outcomes[TEST]
        assert not job.failures and not job.node_diagnostics
    if fault == "discovery":
        assert TEST not in job.selections and job.gaps
        assert TEST not in job.exits and "eng " + TEST not in job.exits
        assert saved["nodeSetup"][VERSION]["discovery"]["reader"] == 1
        assert TEST + " discovery" in job.failures and TEST not in job.node_diagnostics
        assert job.exits[BUILD] == 0 and job.exits[PREFIX + " test:delivery"] == 0


@pytest.mark.parametrize("absent", [True, False])
def test_diagnostic_only_node(
    absent: bool,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    tool = None if absent else (eng_assembly, ci.build_info(eng_assembly) + "!")
    job, _ = run_workspace(git_worktree, tmp_path, monkeypatch, tool, "failed")
    assert not any(r["admitted"] for r in job.node_executions.values())
    assert not any(k.startswith("eng ") for k in job.exits)
    assert "eng " + TEST in job.gaps and TEST + " " + ITEM in job.failures
    assert job.exits[BUILD] == 0 and job.finish() == 1


@pytest.mark.parametrize("lost", [False, True])
def test_node_refused_slot(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
    lost: bool,
):
    communicate = subprocess.Popen.communicate

    def occupy(process, *args, **kwargs):
        if (
            process.args[-2:] != ["execute", "node"]
            or json.loads(args[0])["step"] != "test"
        ):
            return communicate(process, *args, **kwargs)
        checkout = Path(json.loads(args[0])["runtime"]["checkout"])
        work = checkout.parent / "reports/0"
        assert work.resolve().is_relative_to(tmp_path)
        marker = assessment.digest(b"prior" if lost else args[0])
        (work / "test.started").write_text(marker)
        row = dict(
            title="first", ancestorTitles=[], status="failed", failureMessages=["old"]
        )
        file = dict(
            name=str(checkout / "reader" / FILE),
            assertionResults=[row],
            status="failed",
        )
        (work / "results.json").write_text(
            json.dumps(dict(success=False, testResults=[file]))
        )
        out, err = communicate(process, *args, **kwargs)
        assert b"fresh report" in out and "nodeExecution" not in json.loads(out)
        return (b"" if lost else out), err

    monkeypatch.setattr(subprocess.Popen, "communicate", occupy)
    job, _ = run_workspace(
        git_worktree, tmp_path, monkeypatch, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert not any(cmd[:2] == ["run", "test"] for _, _, _, cmd in calls(tmp_path))
    assert job.exits["eng " + TEST] == 1 and "eng " + TEST in job.gaps
    assert TEST not in job.exits and job.exits[BUILD] == 0
    assert TEST + " " + ITEM not in job.failures and TEST not in job.outcomes
    assert TEST not in job.node_diagnostics


def test_node_lost_reply_and_immutable_projection(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    communicate = subprocess.Popen.communicate

    def lost(process, *args, **kwargs):
        out, err = communicate(process, *args, **kwargs)
        if (
            process.args[-2:] == ["execute", "node"]
            and json.loads(args[0])["step"] == "test"
        ):
            return out[:-7], err
        return out, err

    monkeypatch.setattr(subprocess.Popen, "communicate", lost)
    job, _ = run_workspace(
        git_worktree,
        tmp_path,
        monkeypatch,
        (eng_assembly, ci.build_info(eng_assembly)),
        "failed",
    )
    assert "eng " + TEST in job.gaps and TEST + " " + ITEM in job.failures
    assert job.node_diagnostics[TEST]["items"][0]["message"] == "Error: missing detail"
    assert TEST not in job.exits and job.exits[BUILD] == 0
    assert sum(args[:2] == ["run", "test"] for _, _, _, args in calls(tmp_path)) == 1


@pytest.mark.parametrize(
    "script,direct",
    [
        ("node tests/consumer.mjs", True),
        ("node ./tests/consumer.mjs", True),
        ("node tests/missing.mjs", False),
        ("node tests/neighbor.mjs || node tests/consumer.mjs", False),
        ("node tests/neighbor.mjs tests/consumer.mjs", False),
        ("node tests/neighbor.mjs # tests/consumer.mjs", False),
    ],
)
def test_delivery_witness_not_a_script_mention(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
    script: str,
    direct: bool,
):
    root = git_worktree
    owner = member(root)
    (owner / "tests/neighbor.mjs").touch()
    package = owner / "package.json"
    manifest = json.loads(package.read_bytes())
    manifest["scripts"]["test:delivery"] = script
    package.write_text(json.dumps(manifest))
    request = {"attempt": "bound", "candidate": commit_workspace(root)}
    env = programs(tmp_path)
    monkeypatch.setattr(node, "versions", lambda _: [VERSION])
    monkeypatch.setattr(node, "environment", lambda *_: env)
    file = "reader/tests/consumer.mjs"
    route = dict(owner="reader", id="CHECK-001", test=file, witness="test:delivery")
    job = ci.Verdict(tools={"pnpm": "12.0.0"}, routes=[route])
    ci.node_suites(
        root,
        tmp_path / "job",
        job,
        request=request,
        tool=(eng_assembly, ci.build_info(eng_assembly)),
    )
    label = PREFIX + " test:delivery"
    assert [args[1] for _, _, _, args in calls(tmp_path) if args[0] == "run"].count(
        "test:delivery"
    ) == 1
    assert not job.gaps and not job.failures and job.exits[label] == 0
    job.bind()
    assert job.inputs[label] == ([file] if direct else [])
    assert job.requirements[0]["checks"] == ({label: []} if direct else {})
    assert (job.finish() == 0) == direct


def test_current_receipt_only(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    job, request = run_workspace(
        git_worktree, tmp_path, monkeypatch, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert not job.finish()
    for fault in (
        "missing",
        "prior",
        "foreign",
        "unexpected",
        "dropped",
        "exit",
        "outcomes",
        "types",
        "title",
        "delivery",
        "invalid-file",
        "order",
        "payload",
    ):
        bad = deepcopy(job)
        subject = request.copy()
        if fault == "missing":
            bad.node_executions.pop(TEST)
        elif fault == "prior":
            subject["attempt"] = "prior"
        elif fault == "foreign":
            subject["candidate"] = "other"
        elif fault == "unexpected":
            bad.node_executions[BUILD + " again"] = bad.node_executions[BUILD]
        elif fault == "dropped":
            bad.selections.pop(TEST)
        elif fault == "outcomes":
            bad.outcomes.pop(TEST)
        elif fault == "types":
            bad.inputs.pop(PREFIX + " typecheck")
        elif fault == "title":
            bad.node_titles[TEST][ITEM] = "different"
        elif fault == "delivery":
            bad.inputs[PREFIX + " test:delivery"] = ["reader/tests/another.mjs"]
        elif fault == "invalid-file":
            bad.node_executions[PREFIX + " test:delivery"]["order"]["deliveryFile"] = (
                None
            )
        elif fault == "order":
            bad.node_executions[BUILD]["order"]["tool"] += "changed"
        elif fault == "payload":
            bad.inputs["eng " + BUILD].pop()
        else:
            bad.exits.pop("eng " + BUILD)
        node_execution.close(bad, subject, (eng_assembly, ci.build_info(eng_assembly)))
        assert bad.gaps and bad.finish() == 1


def test_local_report_is_retained_and_exclusive(git_worktree: Path, tmp_path: Path):
    root = git_worktree
    copy_working_files(ROOT, root, "repo/scripts", "scopes/eng/src", "global.json")
    # A rejected catalog cannot replace native execution or prevent it.
    (root / "repo/repoCatalog.pkl").write_text("invalid")
    member(root)
    revision = commit_workspace(root)
    env = programs(tmp_path, fault="failed")
    tools = tmp_path / "native programs"
    shutil.copy2(tools / "pnpm", tools / "mise")
    report = tmp_path / "node.json"
    command = [sys.executable, "-B", "-m", "repo.scripts", "test-node"]
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(root))
    initial = None
    for path in (root / "in-tree", report, report):
        result = subprocess.run(
            [*command, "--report", path], cwd=root, env=env, capture_output=True
        )
        assert result.returncode == 1, (result.stdout, result.stderr)
        if path.parent == root or b"Use a fresh report path" in result.stderr:
            assert b"Use a fresh report path" in result.stderr
            assert not (root / "in-tree").exists()
            continue
        assert b"Error: missing detail" in result.stdout
        saved = json.loads(report.read_bytes())
        assert saved["request"]["candidate"] == revision
        assert saved["exits"][TEST] == 1 and not saved["gaps"]
        assert saved["exits"][PREFIX + " test:delivery"] == 0
        assert not Path(saved["nodeSetup"][VERSION]["runtime"]["checkout"]).exists()
        assert saved["nodeDiagnostics"][TEST]["items"] == [
            {
                "kind": "assertion",
                "detail": "summary",
                "item": ITEM,
                "line": 5,
                "column": 13,
                "message": "Error: missing detail",
            }
        ]
        initial = report.read_bytes()
    assert initial and report.read_bytes() == initial
    assert [args[1] for _, _, _, args in calls(tmp_path) if args[0] == "run"] == list(
        node.STEPS
    )


@pytest.mark.parametrize(
    "damage",
    [
        "conflict",
        "duplicate",
        "truncated",
        "extra",
        "status",
        "wrong-input",
        "outer",
        "outer-and-bytes",
        "duplicate-status",
        "duplicate-status-and-bytes",
        "duplicate-diagnostic",
        "duplicate-exit",
        "duplicate-subject",
        "bad-diagnostics",
    ],
)
def test_unusable_reply_cannot_mask_an_exit(
    eng_assembly: Path, tmp_path: Path, damage: str
):
    order, env = setup(tmp_path, eng_assembly)
    actual = execute(order, {**env, "FAULT": "failed"})
    data = (tmp_path / "reports/0/results.json").read_bytes()
    record = {"order": order, "exit": 1, "admitted": False}
    job = ci.Verdict()
    reply = json.loads(actual.stdout)
    if damage == "conflict":
        job.exit(TEST, 0)
    if damage == "extra":
        reply["nodeExecution"]["commands"] = ["extra"]
    if damage in ("outer", "outer-and-bytes"):
        reply["other"] = "unrelated"
    if damage == "bad-diagnostics":
        reply["diagnostics"] = None
    if damage == "status":
        reply["status"] = "ok"
    if damage in ("wrong-input", "outer-and-bytes", "duplicate-status-and-bytes"):
        data += b" "
    raw = json.dumps(reply).encode()
    if damage == "truncated":
        raw = raw[:-1]
    if damage == "duplicate":
        raw = b'{"nodeExecution":{},' + raw[1:]
    if damage in ("duplicate-status", "duplicate-status-and-bytes"):
        raw = b'{"status":"ok",' + raw[1:]
    if damage == "duplicate-diagnostic":
        raw = raw.replace(b'"message":', b'"message":"other","message":', 1)
    if damage == "duplicate-exit":
        raw = raw.replace(b'"nativeExit":', b'"nativeExit":0,"nativeExit":', 1)
    if damage == "duplicate-subject":
        raw = raw.replace(b'"candidate":', b'"candidate":"prior","candidate":', 1)
    with job.checking("eng " + TEST):
        node_execution.receive(job, TEST, record, raw, data)
    assert job.gaps and job.finish() == 1
    if damage == "conflict":
        assert record["admitted"] and TEST in job.failures
        assert job.exits[TEST] == 0 and job.conflicting_exits[TEST] == [0, 1]
        return
    assert not record["admitted"]
    if damage in ("truncated", "duplicate", "duplicate-exit", "duplicate-subject"):
        assert TEST not in job.exits
    else:
        assert job.exits[TEST] == 1 and TEST in job.failures
    if damage in ("outer", "outer-and-bytes", "bad-diagnostics"):
        assert job.exits[TEST] == 1 and record["admitted"] is False
    if damage in ("outer-and-bytes", "duplicate-status-and-bytes"):
        assert record["rejectedOutput"]


def test_cancelled_command_cannot_supply_closure(eng_assembly: Path, tmp_path: Path):
    order, env = setup(tmp_path, eng_assembly)
    result = execute(order, {**env, "FAULT": "cancel"})
    assert result.returncode == 1
    response = json.loads(result.stdout)
    assert response["nodeExecution"]["nativeExit"] == 143
    assert response["status"] == "incomplete"
    assert {d["code"] for d in response["diagnostics"]} == {
        "node-failed",
        "node-incomplete",
    }


def test_malformed_tail_preserves_failure(tmp_path: Path):
    file = str(tmp_path / "tests" / "a.test.ts")
    listing = [{"file": file, "name": "first"}]
    item = "a.test.ts::first"
    case = {
        "status": "failed",
        "ancestorTitles": [],
        "title": "first",
        "failureMessages": ["problem"],
    }
    row = {"name": file, "assertionResults": [case], "status": "failed"}
    for invalid in [
        None,
        {},
        {"name": file},
        {"name": file, "assertionResults": [{}, None], "status": "passed"},
    ]:
        for files in [[invalid, row], [row, invalid]]:
            job = ci.Verdict()
            job.select(TEST, [item])
            node.compare(
                tmp_path, listing, {"testResults": files, "success": False}, job, TEST
            )
            assert TEST + " " + item in job.failures and job.gaps
            assert job.node_diagnostics[TEST]["items"][-1]["message"] == "problem"
    for field in ("success", "testResults"):
        job = ci.Verdict()
        parsed = node.report_data(
            json.dumps({"success": True, "testResults": []}).encode()[:-1]
            + b', "'
            + field.encode()
            + b'": true}',
            job,
            TEST,
        )
        assert job.gaps and isinstance(parsed, dict) and parsed[field] is None


@pytest.mark.parametrize("first", [True, False])
def test_bad_unicode_cannot_erase_failure(tmp_path: Path, first: bool):
    test = str(tmp_path / "tests/example.test.ts")
    listing = [{"file": test, "name": "first"}]
    child = {
        "ancestorTitles": [],
        "title": "first",
        "status": "failed",
        "failureMessages": ["Expected failure"],
    }
    bad = {**child, "title": "x" * 513 + "\ud800"}
    results = {
        "success": False,
        "testResults": [
            {
                "name": test,
                "status": "failed",
                "assertionResults": [bad, child] if first else [child, bad],
            }
        ],
    }
    job = ci.Verdict()
    job.select(TEST, [ITEM])
    with job.checking(TEST):
        node.compare(
            tmp_path,
            listing,
            node.report_data(json.dumps(results).encode(), job, TEST),
            job,
            TEST,
        )
    assert job.gaps and TEST + " " + ITEM in job.failures
    assert job.outcomes[TEST] == {ITEM: ["failed"]}
    assert job.node_diagnostics[TEST]["items"][0]["message"] == "Expected failure"


def test_rejected_bytes_do_not_supply_a_failure(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    read = node_execution.observe

    def substitute(path):
        raw = read(path)
        if path and path.name == "results.json":
            assert raw is not None
            report = json.loads(raw)
            report["success"] = False
            file = report["testResults"][0]
            file["status"] = "failed"
            file["assertionResults"][0].update(
                status="failed", failureMessages=["not from here"]
            )
            return json.dumps(report).encode()
        return raw

    monkeypatch.setattr(node_execution, "observe", substitute)
    job, _ = run_workspace(
        git_worktree, tmp_path, monkeypatch, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert not job.node_executions[TEST]["admitted"] and job.gaps
    assert not job.node_diagnostics and not job.failures and not job.outcomes.get(TEST)
    assert job.exits[TEST] == 0 and job.exits[BUILD] == 0


def test_diagnostic_path_screen(tmp_path: Path):
    checked = node_diagnostics.describe(
        tmp_path, "a.ts", ["Error: redirected ->/tmp/private/file"]
    )
    assert checked == {"detail": "withheld"}
    own = node_diagnostics.describe(
        tmp_path, "a.ts", [f"Error: redirected to {tmp_path}/tests/a.ts"]
    )
    assert own == {
        "detail": "summary",
        "message": "Error: redirected to <member>/tests/a.ts",
    }


def test_local_caller_needs_project_pnpm(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    member(git_worktree)
    commit_workspace(git_worktree)
    env = programs(tmp_path, fault="wrong-manager")
    tools = tmp_path / "native programs"
    shutil.copy2(tools / "pnpm", tools / "mise")
    for key in ("PATH", "VERSION", "CALLS", "FAULT"):
        monkeypatch.setenv(key, env[key])

    def selected(root, work, verdict):
        entry = work / ci.ENG_ENTRY
        shutil.copytree(eng_assembly.parent, entry.parent)
        return ci.build_info(entry)

    monkeypatch.setattr(ci, "prepare_eng", selected)
    report = tmp_path / "mismatch.json"
    assert ci.check_node(git_worktree, report) == 1
    result = json.loads(report.read_bytes())
    assert result["tools"]["pnpm"] == "12.0.0" and result["gaps"]
    assert not [cmd for _, _, _, cmd in calls(tmp_path) if cmd[0] in ("install", "run")]


@pytest.mark.parametrize("command", ["test-node", "ci"])
def test_caller_rejects_a_missing_receipt(
    command: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """Use the public dispatchers. In CI a failed plan cannot cancel Node."""
    root = git_worktree
    member(root)
    base = commit_workspace(root)
    tree = git(root, "rev-parse", "HEAD^{tree}")
    head = git(root, "commit-tree", tree, "-p", base, "-m", "test: Exercise Delivery")
    merge = git(root, "commit-tree", tree, "-p", base, "-p", head, "-m", "candidate")
    git(root, "update-ref", "HEAD", merge)
    env = programs(tmp_path)
    tools = tmp_path / "native programs"
    for executable in ("mise", "hk"):
        shutil.copy2(tools / "pnpm", tools / executable)
    for key in ("PATH", "VERSION", "CALLS", "FAULT"):
        monkeypatch.setenv(key, env[key])

    # Select the already built fixture tool. Keep the real trace and plan
    # failures (no catalog) and isolate non-Node workers from this fixture.
    def select(root, work, verdict):
        entry = work / ci.ENG_ENTRY
        shutil.copytree(eng_assembly.parent, entry.parent)
        verdict.exit("eng build", 0)
        return ci.build_info(entry)

    monkeypatch.setattr(ci, "prepare_eng", select)
    monkeypatch.setattr(ci, "python_workers", lambda *args: None)
    monkeypatch.setattr(__main__, "__file__", str(root / "repo/scripts/__main__.py"))
    original = node_execution.close

    def drop(job, request, tool):
        assert job.node_executions.pop(TEST)["admitted"]
        original(job, request, tool)

    monkeypatch.setattr(node_execution, "close", drop)
    report = tmp_path / "probe.json"
    argv = ["repo.scripts", command, "--report", str(report)]
    if command == "ci":
        argv += [
            "--candidate",
            merge,
            "--base",
            base,
            "--head",
            head,
            "--attempt",
            "fixture",
        ]
    monkeypatch.setattr(sys, "argv", argv)
    assert __main__.main() == 1
    record = json.loads(report.read_bytes())
    assert record["request"]["candidate"] == merge
    assert record["outcomes"][TEST] == {ITEM: ["passed"]}
    assert record["exits"][TEST] == record["exits"]["eng " + TEST] == 0
    assert "eng " + TEST in record["gaps"]
    assert record["exits"][BUILD] == record["exits"][PREFIX + " test:delivery"] == 0
    if command == "ci":
        assert "plan" in record["gaps"] and "plan" not in record
        assert record["exits"]["plan"] == 1
    else:
        assert record["gaps"] == ["eng " + TEST] and not record["failures"]


@pytest.mark.parametrize(
    "unusable",
    ["x" * 65537, "Authorization: not-public"],
    ids=["oversized", "screened"],
)
def test_first_safe_message_is_retained(tmp_path: Path, unusable: str):
    record = node_diagnostics.describe(
        tmp_path,
        "a.ts",
        [unusable, f"Error: cleanup failed\n    at {tmp_path}/tests/a.ts:23:14"],
    )
    assert record == {
        "detail": "summary",
        "message": "Error: cleanup failed",
        "line": 23,
        "column": 14,
    }
    assert unusable not in json.dumps(record)
    assert node_diagnostics.describe(tmp_path, "a.ts", [unusable, None, "  "]) == {
        "detail": "withheld"
    }


@pytest.mark.parametrize("invalid", [None, {}])
def test_failed_file_without_assertions(tmp_path: Path, invalid):
    path = str(tmp_path / FILE)
    listing = [{"file": path, "name": "first"}]
    file: dict = {"name": path, "message": "", "status": "failed"}
    if invalid is not None:
        file["assertionResults"] = invalid
    job = ci.Verdict()
    job.select(TEST, [ITEM])
    node.compare(
        tmp_path, listing, {"testResults": [file], "success": False}, job, TEST
    )
    assert TEST + " example.test.ts" in job.failures
    assert TEST + " invalid Vitest result" in job.gaps
    assert job.node_diagnostics[TEST]["items"] == [
        {"kind": "file", "item": "example.test.ts", "detail": "unavailable"}
    ]


@pytest.mark.parametrize("value", [None, "truncated"])
def test_missing_digest_does_not_erase_findings(
    value,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    receive = node_execution.receive

    def remove(job, label, record, reply, output):
        if label == TEST:
            document = json.loads(reply)
            receipt = document["nodeExecution"]
            del receipt["outputHash"]
            if value is not None:
                receipt["outputHash"] = value
            reply = json.dumps(document).encode()
        receive(job, label, record, reply, output)

    monkeypatch.setattr(node_execution, "receive", remove)
    job, _ = run_workspace(
        git_worktree,
        tmp_path,
        monkeypatch,
        (eng_assembly, ci.build_info(eng_assembly)),
        "failed",
    )
    assert not job.node_executions[TEST]["admitted"] and "eng " + TEST in job.gaps
    assert job.exits[TEST] == 1 and TEST in job.failures
    assert TEST + " " + ITEM in job.failures
    assert job.outcomes[TEST][ITEM] == ["failed"]
    assert job.node_diagnostics[TEST]["items"][0]["message"] == "Error: missing detail"
    assert job.exits[BUILD] == 0
    assert sum(args[:2] == ["run", "test"] for _, _, _, args in calls(tmp_path)) == 1


def test_async_location_is_not_a_dependency_frame(tmp_path: Path):
    path = tmp_path / FILE
    detail = node_diagnostics.describe(
        tmp_path,
        "example.test.ts",
        [
            f"Error: cleanup failed\n    at async file://{tmp_path}/node_modules/{FILE}:9:1\n    at async file://{path}:13:7"
        ],
    )
    assert detail == {
        "detail": "summary",
        "message": "Error: cleanup failed",
        "line": 13,
        "column": 7,
    }
