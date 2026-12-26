"""ENG-016: compare the real CLI and driver with the RubySuite terminal states."""

import json
from pathlib import Path

import pytest

from repo.tests.attempt import assess
from repo.tests.ruby_case import FIRST, SUITE, collect, prepare
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT

ENG = ROOT / "scopes/eng"


@pytest.mark.tlc
def test_ruby_oracle(eng_assembly: Path, tmp_path: Path, git_worktree: Path):
    request = prepare(git_worktree)
    trace = tmp_path / "histories"
    result = run_tlc(
        ENG,
        tmp_path,
        "RubyOracle",
        "RubyOracle",
        trace=trace,
        participants=(ROOT / "repo",),
    )
    expect_states(result, 176, branches=1)
    assert (
        "Checking temporal properties for the complete state space with 176 total distinct states"
        in result.stdout
    )
    assert "Finished checking temporal properties" in result.stdout
    remaining = set(
        "occupied candidate tool ruby listing lock launch good failure dry repeat partial pending outside filtered missing both interrupted lost name stream".split()
    )
    for row in trace.read_text().splitlines():
        profile, ran, failed, whole = json.loads("[" + row[2:-2] + "]")
        remaining.remove(profile)
        tmp = tmp_path / profile
        with pytest.MonkeyPatch.context() as patch:
            job = collect(git_worktree, tmp, eng_assembly, request, profile, patch)
        decision = assess(job, eng_assembly, tmp, root=git_worktree, request=request)
        record = job.ruby_executions[SUITE]
        starts = (
            (tmp / "starts").read_text().splitlines()
            if (tmp / "starts").exists()
            else []
        )
        assert starts == [record["order"]["invocation"]] * ran, profile
        failures = decision["failures"]
        assert (SUITE in failures or SUITE + " " + FIRST in failures) == bool(failed), (
            profile
        )
        assert (not decision["gaps"]) == bool(whole), (profile, decision["gaps"])
        assert decision["passed"] == (profile == "good"), profile
        if profile == "occupied":
            assert SUITE not in job.outcomes and SUITE not in job.exits
            assert not any(f.startswith(SUITE + " ") for f in failures)
        if profile == "lost":
            assert SUITE + " " + FIRST in failures and SUITE not in job.exits
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize(
    "config", ["TrustRSpecRows", "ReopenRubySlot", "RepeatRSpecCase", "LoseRubyFailure"]
)
def test_ruby_fault(tmp_path: Path, config: str):
    expect_invariant(
        run_tlc(ENG, tmp_path, "RubyOracle", config, participants=(ROOT / "repo",)),
        "Exact",
    )
