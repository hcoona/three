"""PLATFORM-014: a Ruby receipt must close the actual plan, not merely agree with itself."""

import subprocess
from copy import deepcopy
from pathlib import Path

import pytest

from repo.scripts import assessment, ci, ruby
from repo.tests.attempt import assess, sample
from repo.tests.ruby_case import FIRST, SECOND, SUITE, TEST, collect, prepare


@pytest.mark.parametrize(
    "fault",
    [
        "good",
        "remove",
        "title",
        "style",
        "ticket",
        "drop",
        "same-count",
        "install",
        "bad-count",
        "checkout",
        "renamed",
        "name",
        "duplicate-summary",
        "ambiguous",
        "changed-bytes",
        "old-runner",
        "version",
    ],
)
def test_ruby_delivery(
    fault: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    request = prepare(git_worktree)
    repo = tmp_path / "peer"
    job = collect(git_worktree, repo, eng_assembly, request, fault, monkeypatch)
    assert job.trace
    # The earlier fixture bound only its other routes. Start this fixture's
    # declaration set before testing the link, even if both native lists agree.
    job.requirements.clear()
    job.ledger.sections.pop("requirements")
    row = dict(
        owner="scopes/Costs",
        id="GEM-003",
        test=TEST,
        witness="uses the installed gem",
        requirement="delivery.md",
    )
    job.routes.append(row)
    job.bases[row["requirement"]] = ["gem.md"]
    job.trace["requirements"].append(dict(declaration=row, bases=["gem.md"]))
    job.bind()
    decision = assess(job, eng_assembly, tmp_path, root=git_worktree, request=request)
    assert decision["passed"] == (fault == "good"), decision
    if fault == "good":
        assert job.requirements[-1]["checks"] == {SUITE: [SECOND]}
        assert job.exits[SUITE] == 0 and job.ruby_executions[SUITE]["admitted"]
        assert job.inputs[SUITE + " style"] == job.inputs[SUITE + " style observed"]
        # A repeated order cannot reuse the successful native output slot.
        data = job.ruby_executions[SUITE]["order"]
        checkout = Path(data["checkout"])
        member = checkout / Path(TEST).parents[1]
        home = checkout.parent / "home"
        env = ruby.environment(tmp_path, member)
        env.update(
            HOME=str(home),
            GEM_PATH=str(home.parent / "gems"),
            GEM_HOME=str(home.parent / "gems"),
            TMPDIR=str(home.parent),
        )
        replay = subprocess.run(
            ["dotnet", eng_assembly, "execute", "ruby"],
            cwd=member,
            input=assessment.encode(data),
            env=env,
            capture_output=True,
        )
        assert replay.returncode == 1 and b"fresh output" in replay.stdout
        assert len((repo / "starts").read_text().splitlines()) == 1
    elif fault == "install":
        assert SUITE + " install" in decision["failures"]
        assert not (repo / "starts").exists()
    else:
        assert len((repo / "starts").read_text().splitlines()) == 1
        assert decision["gaps"]
        if fault == "remove":
            assert (
                job.selections[SUITE] == [FIRST]
                and not decision["checks"]["scope"]["gaps"]
            )
            assert any(
                "GEM-003 test" in g for g in decision["checks"]["bindings"]["gaps"]
            )
        if fault == "bad-count":
            assert (
                SUITE + " " + FIRST in decision["failures"]
                and SUITE + " summary" in decision["gaps"]
            )
        if fault == "style":
            assert SUITE + " style inputs" in decision["gaps"]
        if fault == "duplicate-summary":
            assert SUITE + " " + FIRST in decision["failures"]
        if fault in {"ambiguous", "changed-bytes"}:
            assert (
                SUITE in decision["failures"]
                and SUITE + " " + FIRST not in decision["failures"]
            )
        if fault in {
            "ticket",
            "renamed",
            "old-runner",
            "version",
            "duplicate-summary",
            "name",
        }:
            assert not job.requirements[-1]["checks"]
            # A collector which blindly reuses the listed name must not be able
            # to establish an individual witness, even in a rejected job.
            job.requirements[-1]["checks"] = {SUITE: [SECOND]}
            job.ledger.sections.pop("requirements")
            altered = assess(
                job, eng_assembly, tmp_path, root=git_worktree, request=request
            )
            assert any(
                "GEM-003 test" in g for g in altered["checks"]["bindings"]["gaps"]
            )


@pytest.mark.parametrize(
    "fault",
    [
        "stale",
        "occupied",
        "occupied-session",
        "occupied-current",
        "occupied-lost",
        "symlink-rspec.started",
        "symlink-session.json",
        "symlink-examples.json",
        "list-count",
        "list-row",
        "list-version",
        "major",
        "wrong-runtime",
    ],
)
def test_refusal(
    fault: str,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    request = prepare(git_worktree)
    peer = tmp_path / "refuse"
    job = collect(git_worktree, peer, eng_assembly, request, fault, monkeypatch)
    assert not (peer / "starts").exists()
    assert SUITE + " " + FIRST not in job.failures and SUITE not in job.outcomes
    sent = fault.startswith("occupied")
    assert (peer / "sent").exists() == sent
    if sent:
        assert job.exits["eng " + SUITE] == 1 and "eng " + SUITE in job.gaps
        assert SUITE + " failure_count" not in job.failures
        assert "report" not in job.ruby_executions[SUITE]
    if fault == "wrong-runtime":
        assert not (peer / "installed").exists()
    assert SUITE not in job.exits and job.gaps


def test_ruby_seals(
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request = prepare(git_worktree)
    job = collect(
        git_worktree, tmp_path / "ready", eng_assembly, request, "good", monkeypatch
    )
    # The final stage snapshot has not yet been taken. The admitted order and
    # delivery must still distinguish a different handoff or runtime.
    for fault in ("receipt", "listing", "attendance", "scope", "order", "unexpected"):
        changed = deepcopy(job)
        record = changed.ruby_executions[SUITE]
        assert changed.plan
        if fault == "receipt":
            record["receipt"]["command"].insert(4, "--dry-run")
        if fault == "listing":
            record["order"]["examples"][0]["description"] = "new test"
        if fault == "attendance":
            record["session"]["invocation"] = "previous"
        if fault == "scope":
            changed.plan["plan"]["inputs"]["rubyTests"].append(
                "scopes/Costs/tests/extra_spec.rb"
            )
        if fault == "order":
            changed.inputs[SUITE + " order"] = ["e" * 64]
        if fault == "unexpected":
            changed.ruby_executions[SUITE + "-other"] = record
        result = assess(
            changed, eng_assembly, tmp_path, root=git_worktree, request=request
        )
        assert not result["passed"] and result["gaps"]
        if fault in ("scope", "unexpected"):
            assert not result["scopeKnown"]
        else:
            assert SUITE + " execution" in result["gaps"]


def test_orphan_spec(git_worktree: Path, tmp_path: Path, eng_assembly: Path):
    (git_worktree / "loose_spec.rb").touch()
    files = ci.discovery_inputs(git_worktree)
    assert files["rubyTests"] == ["loose_spec.rb"] and files["rubyProjects"] == []
    job = sample(eng_assembly)
    assert job.plan
    job.plan["plan"]["inputs"]["rubyTests"] = files["rubyTests"]
    decision = assess(job, eng_assembly, tmp_path)
    assert (
        not decision["scopeKnown"] and "Ruby projects or test files" in decision["gaps"]
    )
