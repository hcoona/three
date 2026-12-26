"""Finite searches, distinguishing failures and the two native input tables."""

import json
from itertools import permutations
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
VERIFICATION = OWNER / "verification"
HOST = "HarnessEvidence"
SESSION = "SessionLifecycle"
SPOOL = "SpoolDelivery"
INSTALL = "Installation"
INTENT = "line 26, col 17 to line 26, col 47 of module NotificationIntent"
SEARCHES = {HOST: 2353, SESSION: 100653, SPOOL: 111, INSTALL: 523}
VIOLATIONS = [
    (HOST, "NoOriginCounterexample", "Sufficient", "Action"),
    (HOST, "StopOnlyCounterexample", "Sufficient", "Action"),
    (HOST, "NoRequestIdCounterexample", "Sufficient", "Action"),
    (HOST, "NoTurnIdCounterexample", "Sufficient", "Action"),
    (HOST, "UnscopedCounterexample", "Sufficient", "Action"),
    (HOST, "PerChannelCounterexample", INTENT, "Action"),
    (HOST, "CrossChannelWitness", "NoCrossChannelReplay", "Action"),
    (SESSION, "ChildCounterexample", INTENT, "Next"),
    (SESSION, "QueueCounterexample", INTENT, "Next"),
    (SESSION, "AutopilotCounterexample", INTENT, "Next"),
    (SESSION, "NonceCounterexample", "Assigned", "Next"),
    (SESSION, "PendingCounterexample", "NoPrematureFallback", "Next"),
    (SESSION, "TwoTurnsWitness", "NoSecondResult", "Next"),
    (SPOOL, "AgeOnlyCounterexample", "OneInFlight", "Dispatch"),
    (SPOOL, "LostReceiptWitness", "NeverDuplicate", "Accept"),
    (SPOOL, "RecoveryWitness", "NoRetrySuccess", "Settle"),
    (INSTALL, "LostEditCounterexample", "Preserved", "Write"),
    (INSTALL, "EarlyDeleteCounterexample", "UsableReferences", "Fail"),
    (INSTALL, "EarlyReplaceCounterexample", "UsableReferences", "Prepare"),
    (INSTALL, "PurgedQueueCounterexample", "KeepQueue", "UpdateBinary"),
    (INSTALL, "PartialUninstallWitness", "NoPartialUninstall", "Fail"),
    (INSTALL, "RetryUninstallWitness", "NoRecoveredUninstall", "UpdateBinary"),
    ("RequestOracle", "ClearKind", "ExactPending", "Advance"),
    ("RequestOracle", "ClearId", "ExactPending", "Advance"),
    ("RequestOracle", "PrematureIdle", "RootReady", "Advance"),
    ("RequestOracle", "IgnoreAbort", "ExactPending", "Advance"),
    ("PartOracle", "RestorePartial", "Outcome", "Settle"),
    ("PartOracle", "DropRetry", "Outcome", "Settle"),
]


def test_notifier_inventory() -> None:
    configs = (
        SEARCHES.keys()
        | {config for _, config, _, _ in VIOLATIONS}
        | {
            "PartOracle",
            "RequestOracle",
            "FallbackReplay",
            "WaitForSummary",
            "InstallationReplay",
            "SpoolReplay",
            "SpoolSafety",
        }
    )
    assert configs == {path.stem for path in VERIFICATION.glob("*.cfg")}


@pytest.mark.tlc
@pytest.mark.parametrize("config", ["FallbackReplay", "WaitForSummary"])
def test_eligible_idle_without_summary(tmp_path: Path, config: str) -> None:
    run = run_tlc(OWNER, tmp_path, "FallbackReplay", config, fingerprint=0)
    if config == "FallbackReplay":
        expect_states(run, 5, branches=1)
        assert "Checking temporal properties for the complete state space" in run.stdout
    else:
        assert run.returncode == 13, run.stdout
        assert "Error: Temporal properties were violated." in run.stdout
        assert "State 4: <Drive " in run.stdout
        last = run.stdout.split("State 4: <Drive ")[-1]
        assert "turn |-> 2," in last and "decisions = <<TRUE>>" in last
        assert 'result |-> "none"' in last and "State 5: Stuttering" in last


@pytest.mark.tlc
@pytest.mark.parametrize("module", SEARCHES)
def test_notifier_search(tmp_path: Path, module: str) -> None:
    run = run_tlc(OWNER, tmp_path, module, module, fingerprint=0, timeout=90)
    expect_states(run, SEARCHES[module])


@pytest.mark.tlc
@pytest.mark.parametrize("module,config,prop,action", VIOLATIONS)
def test_notifier_boundary(
    tmp_path: Path, module: str, config: str, prop: str, action: str
) -> None:
    run = run_tlc(OWNER, tmp_path, module, config, fingerprint=0, timeout=90)
    if prop == INTENT:
        assert run.returncode == 13, run.stdout
        assert f"Error: Action property {INTENT} is violated." in run.stdout
    else:
        expect_invariant(run, prop)
    last = [line for line in run.stdout.splitlines() if line.startswith("State ")][-1]
    assert f"<{action} line " in last
    if config in {"ClearKind", "ClearId"}:
        assert "answers = <<1>>" in run.stdout
        remaining = "{3}" if config == "ClearKind" else "{2}"
        assert f"pending = {remaining}" in run.stdout


@pytest.mark.tlc
@pytest.mark.parametrize(
    "module,table,states",
    [("RequestOracle", "requests", 48), ("PartOracle", "parts", 14)],
)
def test_notifier_decisions(
    tmp_path: Path, module: str, table: str, states: int
) -> None:
    """Compare all terminal rows, including order prefixes without answers."""
    trace = tmp_path / "rows"
    run = run_tlc(OWNER, tmp_path, module, module, trace=trace, fingerprint=0)
    expect_states(run, states, branches=1)
    assert "Checking temporal properties for the complete state space" in run.stdout
    rows = []
    for line in trace.read_text().splitlines():
        assert line.startswith("<<") and line.endswith(">>")
        rows.append(json.loads("[" + line[2:-2] + "]"))
    if table == "requests":
        assert sorted((row[0], row[1]) for row in rows) == sorted(
            (int("".join(order) or "0"), abort)
            for count in range(4)
            for order in permutations("123", count)
            for abort in (0, 1)
        )
    else:
        assert sorted(row[0] for row in rows) == [0, 1, 2]
    # Preserve scalar types too: JSON true and 1 compare equal in Python.
    actual = json.loads((VERIFICATION / f"{table}.json").read_bytes())
    assert json.dumps(sorted(rows)) == json.dumps(actual)
