"""PLATFORM-005: worker log hints cannot substitute for phase or closure evidence."""

import hashlib
import json
from collections import Counter
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

from repo.tests import ci_pytest
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT
from scopes.eng.tests.test_companion import assignment, enable
from scopes.eng.tests.test_enrollment import sample
from scopes.eng.tests.test_execution import collect, execute

INVOCATION = "a" * 32
TICKET = INVOCATION + ":repository"


def message(ticket, phase, index, nodes):
    node = nodes[index - 1].encode("utf-8", "surrogatepass")
    return (
        f"\npytest hint {ticket} {phase} {index}/{len(nodes)} "
        f"sha256={hashlib.sha256(node).hexdigest()}\n"
    ).encode("ascii")


def worker(tmp_path, nodes, ticket=TICKET):
    log = tmp_path / "phases.jsonl"
    (tmp_path / "assigned.json").write_text(json.dumps(nodes))
    plugin = ci_pytest.Execution(ticket, log)
    items = [SimpleNamespace(nodeid=n, path=tmp_path) for n in reversed(nodes)]
    session = Mock(spec=pytest.Session, items=items)
    plugin.pytest_runtestloop(session)
    return plugin


def event(node, phase, *, child=False, outcome="passed"):
    return Mock(
        spec=pytest.SubtestReport if child else pytest.TestReport,
        nodeid=node,
        when=phase,
        outcome=outcome,
    )


@pytest.mark.parametrize("sink", ["ok", "short", "error"])
def test_hint_boundary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sink: str):
    # Only odd one-based ranks are marked for 127 unique items.
    nodes = [f"case-{i}" for i in range(127)]
    nodes[0] = "private\n::error::\N{SNOWMAN}\ud800"
    plugin = worker(tmp_path, nodes)
    emitted = []
    expected = bytearray()

    def write(fd, data):
        assert fd == 2
        assert plugin.report.read_bytes() == expected
        assert plugin.digest.hexdigest() == hashlib.sha256(expected).hexdigest()
        emitted.append(data)
        if sink == "error":
            raise BrokenPipeError
        return 1 if sink == "short" else len(data)

    monkeypatch.setattr(ci_pytest, "os", SimpleNamespace(write=write))

    def record(node, phase, child=False, outcome="passed"):
        row = dict(ticket=TICKET, node=node, phase=phase, status=outcome, child=child)
        expected.extend((json.dumps(row) + "\n").encode())
        plugin.pytest_runtest_logreport(
            event(node, phase, child=child, outcome=outcome)
        )
        assert plugin.report.read_bytes() == expected

    record(nodes[0], "setup", child=True)
    record("foreign", "teardown")
    record(nodes[1], "setup")
    record(nodes[0], "call", outcome="failed")
    assert not emitted
    wanted = []
    for index in range(127, 0, -2):
        for phase in ("setup", "teardown"):
            node = nodes[index - 1]
            record(node, phase, outcome="failed" if phase == "setup" else "passed")
            wanted.append(message(TICKET, phase, index, nodes))
            assert emitted == wanted
            record(node, phase)
            assert emitted == wanted
    assert len(emitted) == 128
    assert all(len(data) <= 192 and b"private" not in data for data in emitted)
    plugin.publish(1)
    session = json.loads((tmp_path / "session.json").read_bytes())
    assert session["phaseHash"] == hashlib.sha256(expected).hexdigest()
    assert session["finish"] is None and session["returned"] == 1


def test_hint_sample_rounds_down(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # At size 65 the first 63 samples stay on ranks 1..63. Only the
    # last step spans two ranks, skipping 64 instead of a middle rank.
    nodes = [f"case-{i}" for i in range(65)]
    plugin = worker(tmp_path, nodes)
    write = Mock()
    monkeypatch.setattr(ci_pytest, "os", SimpleNamespace(write=write))
    for node in nodes:
        for phase in ("setup", "teardown"):
            plugin.pytest_runtest_logreport(event(node, phase))
    assert write.call_count == 128
    assert [call.args for call in write.call_args_list] == [
        (2, message(TICKET, phase, rank, nodes))
        for rank in [*range(1, 64), 65]
        for phase in ("setup", "teardown")
    ]


def test_hint_requires_assignment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    plugin = ci_pytest.Execution(TICKET, tmp_path / "phases.jsonl")
    write = Mock()
    monkeypatch.setattr(ci_pytest, "os", SimpleNamespace(write=write))
    session = Mock(
        spec=pytest.Session, items=[SimpleNamespace(nodeid="a", path=tmp_path)]
    )
    assigned = tmp_path / "assigned.json"
    assigned.write_text('["b"]')
    with pytest.raises(pytest.exit.Exception, match="differs from selection"):
        plugin.pytest_runtestloop(session)
    plugin.pytest_runtest_logreport(event("a", "setup"))
    write.assert_not_called()
    assigned.write_text('["a"]')
    for _ in range(2):
        plugin.pytest_runtestloop(session)
        plugin.pytest_runtest_logreport(event("a", "setup"))
        write.assert_called_once_with(2, message(TICKET, "setup", 1, ["a"]))


def test_bad_journal_does_not_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    plugin = worker(tmp_path, ["first"])
    write = Mock()
    monkeypatch.setattr(ci_pytest, "os", SimpleNamespace(write=write))
    plugin.report.mkdir()
    with pytest.raises(IsADirectoryError):
        plugin.pytest_runtest_logreport(event("first", "setup"))
    plugin.report.rmdir()
    with monkeypatch.context() as patch:
        journal = MagicMock()
        journal.__enter__.return_value.write.return_value = 1
        patch.setattr(Path, "open", lambda *_: journal)
        plugin.pytest_runtest_logreport(event("first", "setup"))
        journal.__exit__.side_effect = OSError("cannot close")
        with pytest.raises(OSError, match="cannot close"):
            plugin.pytest_runtest_logreport(event("first", "teardown"))
    digest = Mock()
    digest.update.side_effect = OSError("digest unavailable")
    monkeypatch.setattr(plugin, "digest", digest)
    with pytest.raises(OSError, match="digest unavailable"):
        plugin.pytest_runtest_logreport(event("first", "setup"))
    write.assert_not_called()


@pytest.mark.parametrize(
    "ticket",
    [
        "local:repository",
        TICKET + "\n",
        INVOCATION + ":isolated",
        INVOCATION + ":shared",
        INVOCATION + ":other",
    ],
)
def test_no_shared_hint(ticket: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    plugin = worker(tmp_path, ["name"], ticket)
    write = Mock()
    monkeypatch.setattr(ci_pytest, "os", SimpleNamespace(write=write))
    plugin.pytest_runtest_logreport(event("name", "setup"))
    write.assert_not_called()
    assert json.loads(plugin.report.read_bytes())["ticket"] == ticket


def test_capture_and_missing_finish(
    git_worktree: Path, eng_assembly: Path, tmp_path: Path
):
    root = git_worktree
    sample(root)
    enable(root)
    (root / "pytest.ini").write_text("[pytest]\nmarkers = tlc\n")
    (root / "fault").write_text("early")
    # Log text alone cannot fill even a clean exit with no session finish.
    with (root / "conftest.py").open("a") as stream:
        stream.write(
            "\ndef pytest_runtest_logfinish():\n"
            '    if SLOT == "independent":\n'
            '        os.write(2, b"\\npytest hint forged:independent teardown 1/1\\n")\n'
        )
    order, env = collect(root, tmp_path / "job", eng_assembly, expected=assignment())
    result = execute(root, order, env)
    assert result.returncode == 1 and b"pytest hint forged:" in result.stderr
    answer = json.loads(result.stdout)
    assert answer["status"] == "incomplete" and b"pytest hint" not in result.stdout
    rows = {w["slot"]: w for w in answer["execution"]["workers"]}
    assert rows["independent"]["exit"] == 0 and rows["independent"]["gaps"] == [
        "session"
    ]
    for slot, names in order["assignments"].items():
        ticket = order["invocation"] + ":" + slot
        for i in range(1, len(names) + 1):
            for phase in ("setup", "teardown"):
                assert result.stderr.count(message(ticket, phase, i, names)) == 1


@pytest.mark.tlc
def test_hint_oracle(tmp_path: Path):
    path = tmp_path / "rows"
    result = run_tlc(ROOT / "repo", tmp_path, "HintOracle", "HintOracle", trace=path)
    expect_states(result, 1984, branches=1)
    # Two setup-before-teardown pairs have six interleavings.
    expected = Counter()
    for loss, missing, failed in product([False, True], repeat=3):
        row = loss, missing, failed, 2 if loss else 4, not (missing or failed)
        expected["<<" + ", ".join(str(x).upper() for x in row) + ">>"] = 6
    assert Counter(path.read_text().splitlines()) == expected


@pytest.mark.tlc
@pytest.mark.parametrize(
    ("config", "prop", "step"),
    [
        ("EarlyHint", "Timely", "Row"),
        ("RepeatHint", "Bound", "Hint"),
        ("SwapHint", "AfterRow", "Hint"),
        ("TrustHint", "Exact", "Close"),
    ],
)
def test_hint_fault(tmp_path: Path, config: str, prop: str, step: str):
    result = run_tlc(ROOT / "repo", tmp_path, "HintOracle", config)
    expect_invariant(result, prop)
    final = result.stdout.rsplit("\nState ", 1)[-1]
    assert f": <{step} line " in final
    if config == "TrustHint":
        assert all(
            k in final for k in ("missing = TRUE", "loss = FALSE", "failed = FALSE")
        )
