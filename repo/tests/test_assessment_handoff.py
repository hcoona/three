"""PLATFORM-009: exercise receipt validation and publication independently of judgment."""

import json
import shutil
from pathlib import Path

import pytest

from repo.scripts import assessment, ci
from repo.tests.attempt import sample, seal
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT
from scopes.eng.tests.test_impact import git


def request_for(root: Path):
    tree = git(root, "write-tree")
    base = git(root, "commit-tree", tree, "-m", "base")
    head = git(root, "commit-tree", tree, "-p", base, "-m", "head")
    merge = git(root, "commit-tree", tree, "-p", base, "-p", head, "-m", "merge")
    git(root, "update-ref", "HEAD", merge)
    return dict(base=base, head=head, candidate=merge, attempt="live")


@pytest.mark.tlc
def test_handoff_oracle(
    tmp_path: Path,
    git_worktree: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    output = tmp_path / "steps"
    expect_states(
        run_tlc(
            ROOT / "repo", tmp_path, "HandoffOracle", "HandoffOracle", trace=output
        ),
        110,
        branches=1,
    )
    kinds = set(
        "pass fail gap both noTool lost lostFailure wrongExit stale body order damaged retry candidate history commits payload publish".split()
    )
    remaining = {(s, 0) for s in kinds} | {
        (s, 1) for s in ("retry", "candidate", "history", "commits", "payload")
    }
    request = request_for(git_worktree)
    for row in output.read_text().splitlines():
        scenario, change, calls, passing, failure, gap = json.loads(
            "[" + row[2:-2] + "]"
        )
        remaining.remove((scenario, change))
        work = tmp_path / f"{scenario}-{change}"
        work.mkdir()
        with monkeypatch.context() as patch:
            check(
                work,
                git_worktree,
                eng_assembly,
                request.copy(),
                patch,
                scenario,
                change,
                calls,
                passing,
                failure,
                gap,
            )
    assert not remaining


def check(work, root, tool, request, patch, kind, change, calls, passed, failed, gap):
    entry = work / ci.ENG_ENTRY
    shutil.copytree(tool.parent, entry.parent)
    selected = ci.build_info(entry)
    request["attempt"] = work.name
    job = sample(entry, failure=bool(failed), root=root, request=request)
    if kind in ("gap", "both"):
        job.gaps.add("limited observation")
    seal(job)
    actual = []
    report = work / "evidence.json"
    original = assessment.deliver

    def send(directory, binding, body, record):
        actual.append(binding)
        answer = original(directory, binding, body, record)
        if change:
            if kind == "retry":
                request["attempt"] = "new attempt"
            if kind == "candidate":
                request["candidate"] = request["head"]
            if kind == "payload":
                entry.with_name("extra.dll").touch()
            if kind == "history":
                patch.setattr(ci, "incoming", lambda *_: ([request["head"]], False))
            if kind == "commits":
                patch.setattr(ci, "incoming", lambda *_: ([], True))
        if kind == "lost" or kind == "lostFailure":
            return b""
        if kind == "wrongExit":
            record["exit"] = 1
        if kind in ("body", "order", "stale"):
            doc = json.loads(answer)
            key = {"body": "evidenceHash", "order": "orderHash", "stale": "invocation"}[
                kind
            ]
            doc["assessment"][key] = "different"
            answer = assessment.encode(doc) + b"\n"
            (directory / "decision.json").write_bytes(answer[:-1])
        if kind.startswith("missing "):
            # A serialization fault can damage the stored decision
            # and stdout identically without changing the union.
            doc = json.loads(answer)
            del doc["assessment"]["checks"][kind.removeprefix("missing ")]
            answer = assessment.encode(doc) + b"\n"
            (directory / "decision.json").write_bytes(answer[:-1])
        if kind == "damaged":
            return answer[:-7]
        return answer

    patch.setattr(assessment, "deliver", send)
    if kind == "noTool":
        selected = None
    if kind == "publish":

        def corrupt(path, request, *, publication):
            path.write_bytes(publication[:-7])
            return path

        patch.setattr(job, "save", corrupt)
        with pytest.raises(ValueError, match="publication"):
            assessment.publish(root, work, job, selected, request, report)
        assert len(actual) == calls == 1 and not passed and gap
        return
    result = assessment.publish(root, work, job, selected, request, report)
    saved = json.loads(report.read_bytes())
    assert (len(actual), result == 0, bool(saved["failures"]), bool(saved["gaps"])) == (
        calls,
        bool(passed),
        bool(failed),
        bool(gap),
    ), (kind, change, saved["assessment"])
    assert saved["failures"] == (["files"] if failed else [])
    receipt = saved["assessment"]
    if change or kind not in (
        "pass",
        "fail",
        "gap",
        "both",
        "retry",
        "candidate",
        "history",
        "commits",
        "payload",
    ):
        assert (
            not receipt["admitted"]
            and "decision" not in receipt
            and "assessment" in saved["gaps"]
        )
    else:
        assert receipt["admitted"] and result == receipt["exit"]
        decision = receipt["decision"]
        assert decision["request"] == saved["request"] == request
        assert (
            assessment.digest(assessment.encode(receipt["order"]))
            == decision["orderHash"]
        )
        assert (
            assessment.digest(
                assessment.encode(
                    {
                        k: v
                        for k, v in saved.items()
                        if k not in ("assessment", "failures", "gaps")
                    }
                )
            )
            == decision["evidenceHash"]
        )
        assert decision["passed"] == bool(passed)


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault", ["StaleDecision", "ReplyAlone", "SkipPublication", "ResendOrder"]
)
def test_handoff_mutant(tmp_path: Path, fault: str):
    expect_invariant(
        run_tlc(ROOT / "repo", tmp_path, "HandoffOracle", fault),
        "SingleUse" if fault == "ResendOrder" else "ExactUse",
    )


def test_failed_message_in_incomplete_history(
    git_worktree: Path,
    eng_assembly: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    request = request_for(git_worktree)
    entry = tmp_path / ci.ENG_ENTRY
    shutil.copytree(eng_assembly.parent, entry.parent)
    job = sample(entry, root=git_worktree, request=request)
    job.ledger.full_history = False
    label = "message " + request["head"]
    job.exits[label] = 3
    job.ledger.codes[label] = [3]
    seal(job)
    monkeypatch.setattr(ci, "incoming", lambda *_: ([request["head"]], False))
    file = tmp_path / "result.json"
    assert (
        assessment.publish(
            git_worktree, tmp_path, job, ci.build_info(entry), request, file
        )
        == 1
    )
    result = json.loads(file.read_bytes())
    assert (
        result["assessment"]["admitted"]
        and not result["assessment"]["decision"]["scopeKnown"]
    )
    assert result["failures"] == [label] and "message scope" in result["gaps"]


@pytest.mark.parametrize("summary", ["files", "repository"])
@pytest.mark.parametrize("failure", [False, True])
def test_missing_summary(
    eng_assembly: Path,
    git_worktree: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    summary: str,
    failure: bool,
):
    check(
        tmp_path,
        git_worktree,
        eng_assembly,
        request_for(git_worktree),
        monkeypatch,
        "missing " + summary,
        0,
        1,
        False,
        failure,
        True,
    )
