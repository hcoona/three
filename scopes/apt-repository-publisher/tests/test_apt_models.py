"""Publication, delivery, recovery and observations from the native fixture."""

import json
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
ORIGIN = "AptPublicationMC"
DELIVERY = "ByHashDelivery"
# TLC reports the location of the instantiated [][Next]_vars in AptRepository.
REFINEMENT = "line 32, col 17 to line 32, col 29 of module AptRepository"
pytestmark = pytest.mark.tlc


@pytest.mark.parametrize(
    "module,config,states",
    [
        ("AptRepositoryMC", "Repository", 34),
        (ORIGIN, "Bootstrap", 5425),
        (ORIGIN, "Replace", 3680),
        (ORIGIN, "FairReplace", 258),
        (ORIGIN, "Replay", 327),
        (ORIGIN, "CrossSuite", 1148),
        (ORIGIN, "IdentityConflict", 214),
        (DELIVERY, "ByHash", 70),
        ("Batch", "Batch", 12),
    ],
)
def test_publication(tmp_path: Path, module: str, config: str, states: int) -> None:
    run = run_tlc(OWNER, tmp_path, module, config, fingerprint=0)
    expect_states(run, states, branches={"FairReplace": 1, "Batch": 2}.get(config, 0))
    if config in {"FairReplace", "Batch"}:
        assert "temporal properties for the complete state space" in run.stdout


@pytest.mark.parametrize(
    "module,config,prop,action",
    [
        (ORIGIN, "EarlyCommit", "HistoryReadable", "ResolveFor"),
        (ORIGIN, "OverwrittenPackage", "HistoryReadable", "OverwritePackage"),
        (ORIGIN, "PrunedIndex", "PinnedReadable", "PruneOldIndex"),
        (ORIGIN, "AmbiguousSuccess", "AcknowledgedPresent", "AssumeSuccess"),
        (DELIVERY, "CachedMiss", "PinnedFetchSucceeds", "Fetch"),
        (DELIVERY, "MutablePath", "PinnedFetchSucceeds", "Fetch"),
        (ORIGIN, "OldPinWitness", "NoOldPinAfterBothSucceed", "Confirm"),
        ("Batch", "SkipBlocked", "PrefixSafe", "SkipBlocked"),
        ("Batch", "ThirdFirst", "PrefixSafe", "ThirdFirst"),
    ],
)
def test_publication_invariant(
    tmp_path: Path, module: str, config: str, prop: str, action: str
) -> None:
    run = run_tlc(OWNER, tmp_path, module, config, fingerprint=0)
    expect_invariant(run, prop)
    assert f"<{action} line " in last_step(run.stdout)


def last_step(output: str) -> str:
    return [line for line in output.splitlines() if line.startswith("State ")][-1]


@pytest.mark.parametrize(
    "config,prop,action",
    [
        ("RacingCreate", REFINEMENT, "UncheckedCreate"),
        ("StaleReplace", REFINEMENT, "UncheckedReplace"),
        ("DelayedCommitWitness", "NoDelayedCommit", "ResolveFor"),
        ("RecoveryWitness", "NoSuccessOnReread", "ReadBase"),
        ("OrphanConflictWitness", "NoOrphanConflict", "PutPackage"),
    ],
)
def test_publication_action(
    tmp_path: Path, config: str, prop: str, action: str
) -> None:
    run = run_tlc(OWNER, tmp_path, ORIGIN, config, fingerprint=0)
    assert run.returncode == 13, run.stdout
    assert f"Error: Action property {prop} is violated." in run.stdout
    assert f"<{action} line " in last_step(run.stdout)


@pytest.mark.parametrize(
    "case,position",
    [
        ("complete", 13),
        ("unearned", 4),
        ("overwrite", 6),
        ("old-pin", 3),
        ("wrong-actor", 4),
        ("truncated", 12),
    ],
)
def test_publication_history(tmp_path: Path, case: str, position: int) -> None:
    """APT-001: replay the exact table compared with every observed native cut."""
    rows = json.loads((OWNER / "verification/history.json").read_bytes())
    assert len(rows) == 13
    if case == "unearned":
        del rows[3]  # No addition to contrib before confirming call three.
    elif case == "overwrite":
        rows[5]["slots"][2] = "B"
    elif case == "old-pin":
        rows[2]["slots"][1] = ""
    elif case == "wrong-actor":
        rows[3]["actor"] = 2
    elif case == "truncated":
        rows.pop()
    run = run_tlc(
        OWNER, tmp_path, "HistoryReplay", "HistoryReplay", fingerprint=0, replay=rows
    )
    if case == "complete":
        expect_states(run, position + 1)
        return
    if case == "truncated":
        expect_invariant(run, "AllConfirmed")
    else:
        assert run.returncode == 13, run.stdout
        prop = "ExactEvents" if case == "wrong-actor" else REFINEMENT
        assert f"Error: Action property {prop} is violated." in run.stdout
    assert last_step(run.stdout).startswith(f"State {position + 1}: <ReplayNext ")
