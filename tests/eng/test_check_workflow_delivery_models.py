"""Unit tests for eng/scripts/check_workflow_delivery_models.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "eng/scripts/check_workflow_delivery_models.py"
MODELS = ROOT / "src/private/app/workflow-delivery/docs/design/models"

DOCUMENTED_COMPONENT_CONTROLS = {
    "CiAdoptedAdvisoryGroupCounterexample",
    "CiAdoptedMissingReceiptCounterexample",
    "CiAdoptedModelInputCounterexample",
    "CiAdoptedNativeInputCounterexample",
    "CiBridgeClosureCounterexample",
    "CiFlatJoinCounterexample",
    "ConflatedReadWriteTraitCounterexample",
    "DroppedSessionRefreshCounterexample",
    "GatedZeroWriteWitness",
    "BlindOwnerCheckedRecoveryWitness",
    "ContainerRebuildConflictWitness",
    "AnchorPostGateSatisfiedWitness",
    "AnchorIndependentLossWitness",
    "AnchorReadableRecoveryWitness",
    "AnchorBlindPostReceiptWitness",
    "AnchorAvailabilityWaitWitness",
    "AnchorVersionOnlyRecoveryWitness",
}


def _load_checker() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "check_workflow_delivery_models", SCRIPT
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_configured_models_and_documented_controls_exist():
    """Configured checks and oracles resolve to committed TLA+ files."""
    checker = _load_checker()
    configured_controls = set()
    for module, config, rejected in checker.CHECKS:
        assert (MODELS / f"{module}.tla").is_file()
        assert (MODELS / f"{config}.cfg").is_file()
        if rejected is not None:
            configured_controls.add(config)

    assert configured_controls >= DOCUMENTED_COMPONENT_CONTROLS

    for oracle in checker.ORACLES:
        assert (MODELS / f"{oracle.module or oracle.config}.tla").is_file()
        assert (MODELS / f"{oracle.config}.cfg").is_file()
        assert oracle.minimum_cases > 0


def test_run_tlc_forwards_explicit_timeout(monkeypatch: pytest.MonkeyPatch):
    """run_tlc starts an isolated session and forwards timeout to Popen."""
    checker = _load_checker()
    recorded: dict[str, object] = {}

    class FakePopen:
        pid = 4242
        returncode = 0

        def __init__(self, cmd, **kwargs):
            recorded["cmd"] = cmd
            recorded["cwd"] = kwargs["cwd"]
            recorded["start_new_session"] = kwargs["start_new_session"]

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def communicate(self, timeout=None):
            recorded["timeout"] = timeout
            return ("Verified.", None)

    monkeypatch.setattr(checker.subprocess, "Popen", FakePopen)
    result = checker.run_tlc("ReleaseComponentProtocol", "Release", 42.5)
    assert result.returncode == 0
    assert result.stdout == "Verified."
    assert recorded["cwd"] == MODELS
    assert recorded["timeout"] == 42.5


def test_run_tlc_terminates_and_reaps_process_tree_on_timeout(
    monkeypatch: pytest.MonkeyPatch,
):
    """run_tlc kills the process group and reaps child output on timeout."""
    checker = _load_checker()
    events: list[tuple[object, ...]] = []

    class FakePopen:
        pid = 9876
        returncode = -9

        def __init__(self, cmd, **_kwargs):
            self.cmd = cmd

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def communicate(self, timeout=None):
            events.append(("communicate", timeout))
            if timeout is not None:
                raise subprocess.TimeoutExpired(self.cmd, timeout)
            return ("", None)

        def kill(self):
            events.append(("kill",))

    monkeypatch.setattr(checker.subprocess, "Popen", FakePopen)
    if checker.os.name == "posix":
        monkeypatch.setattr(
            checker.os,
            "killpg",
            lambda pid, sig: events.append(("killpg", pid, sig)),
        )

    with pytest.raises(subprocess.TimeoutExpired):
        checker.run_tlc("ReleaseComponentProtocol", "Release", 1.5)

    assert events[0] == ("communicate", 1.5)
    if checker.os.name == "posix":
        assert events[1] == ("killpg", 9876, checker.signal.SIGKILL)
    else:
        assert events[1] == ("kill",)
    assert events[2] == ("communicate", None)


def test_check_models_accepts_positive_and_named_negative_controls(
    monkeypatch: pytest.MonkeyPatch,
):
    """check_models passes on rc=0 positive and named rc=12 negative."""
    checker = _load_checker()
    monkeypatch.setattr(
        checker,
        "CHECKS",
        (
            ("PosMod", "PosCfg", None),
            ("NegMod", "NegCfg", "ExpectedBrokenInvariant"),
        ),
    )

    def fake_tlc(_module: str, config: str, timeout_seconds: float):
        assert timeout_seconds == 15.0
        if config == "PosCfg":
            return subprocess.CompletedProcess([], 0, stdout="Verified.")
        return subprocess.CompletedProcess(
            [],
            checker.TLC_INVARIANT_VIOLATED,
            stdout="Error: Invariant ExpectedBrokenInvariant is violated.",
        )

    monkeypatch.setattr(checker, "run_tlc", fake_tlc)
    assert checker.check_models(timeout_seconds=15.0, jobs=2) is True


@pytest.mark.parametrize(
    "config", ["CiAdoptedSelectionOracle", "CiAdoptedJoinOracle"]
)
def test_handoff_rejects_silent_tlc_success(
    monkeypatch: pytest.MonkeyPatch, config: str
):
    """Removing the export invariant must fail even when TLC succeeds."""
    checker = _load_checker()
    check = next(item for item in checker.CHECKS if item[1] == config)
    monkeypatch.setattr(checker, "CHECKS", (check,))
    monkeypatch.setattr(
        checker,
        "run_tlc",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(
            [], 0, stdout="Model checking completed."
        ),
    )
    assert checker.check_models(jobs=1) is False


@pytest.mark.parametrize(
    ("config", "final_row", "accepted"),
    [
        ("CiAdoptedJoinOracle", "advisory:passed|pass", True),
        ("CiAdoptedJoinOracle", "required:passed|pass", False),
        ("CiAdoptedJoinOracle", "other:passed|pass", False),
        ("CiAdoptedJoinOracle", "advisory:passed", False),
        ("CiAdoptedJoinOracle", "advisory:passed|", False),
        ("CiAdoptedJoinOracle", "advisory:passed|selective", False),
        ("CiAdoptedSelectionOracle", "selective:none:inert|selective|||", True),
        ("CiAdoptedSelectionOracle", "selective:none:inert||||", False),
        ("CiAdoptedSelectionOracle", "selective:none:inert|pass|||", False),
    ],
    ids=[
        "complete",
        "repeated",
        "substituted",
        "missing-column",
        "empty-verdict",
        "invalid-verdict",
        "empty-work",
        "empty-scope",
        "invalid-scope",
    ],
)
def test_handoff_requires_exact_case_ids_and_fields(
    monkeypatch: pytest.MonkeyPatch, config: str, final_row: str, accepted: bool
):
    """Each registered case has one row with a recognized observation."""
    checker = _load_checker()
    check = next(item for item in checker.CHECKS if item[1] == config)
    monkeypatch.setattr(checker, "CHECKS", (check,))
    prefix, _width, _observations, cases = checker.HANDOFF_PROJECTIONS[config]
    if config == "CiAdoptedJoinOracle":
        replaced, suffix = "advisory:passed", "|pass"
    else:
        replaced, suffix = "selective:none:inert", "|unresolved|||"
    rows = [case + suffix for case in cases if case != replaced]
    rows.append(final_row)
    output = "\n".join(json.dumps(f"{prefix}|{row}") for row in rows)
    monkeypatch.setattr(
        checker,
        "run_tlc",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(
            [], 0, stdout=output
        ),
    )
    assert checker.check_models(jobs=1) is accepted


@pytest.mark.parametrize(
    ("returncode", "stdout"),
    [
        (0, "Model checking completed."),
        (12, "Error: Invariant SomeOtherInvariant is violated."),
        (1, "TLC internal error"),
    ],
)
def test_check_models_rejects_unexpected_negative_control_outcome(
    monkeypatch: pytest.MonkeyPatch, returncode: int, stdout: str
):
    """check_models rejects passing, wrong-invariant, or failing controls."""
    checker = _load_checker()
    monkeypatch.setattr(
        checker,
        "CHECKS",
        (("NegMod", "NegCfg", "ExpectedBrokenInvariant"),),
    )
    monkeypatch.setattr(
        checker,
        "run_tlc",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(
            [], returncode, stdout=stdout
        ),
    )
    assert checker.check_models(jobs=1) is False


def test_check_models_rejects_timeout_even_in_parallel_batch(
    monkeypatch: pytest.MonkeyPatch,
):
    """check_models returns False cleanly when a parallel check times out."""
    checker = _load_checker()
    monkeypatch.setattr(
        checker,
        "CHECKS",
        (
            ("PosMod", "PosCfg", None),
            ("SlowMod", "SlowCfg", None),
        ),
    )

    def fake_tlc(_module: str, config: str, **_kwargs):
        if config == "SlowCfg":
            raise subprocess.TimeoutExpired(cmd=["tla.py"], timeout=5.0)
        return subprocess.CompletedProcess([], 0, stdout="Verified.")

    monkeypatch.setattr(checker, "run_tlc", fake_tlc)
    assert checker.check_models(timeout_seconds=5.0, jobs=2) is False


@pytest.mark.parametrize(
    ("returncode", "stdout"),
    [
        (1, "TLC error"),
        (0, '"WD-TEST|case1|a"\n'),
        (0, '"WD-TEST|case1|a"\n"WD-TEST|case1|b"\n'),
    ],
)
def test_compare_callers_rejects_failed_truncated_or_duplicate_oracles(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    returncode: int,
    stdout: str,
):
    """compare_callers fails on TLC error, too few rows, or duplicates."""
    checker = _load_checker()
    monkeypatch.setattr(
        checker, "ORACLES", (checker.Oracle("TestOracle", "WD-TEST", 2),)
    )
    monkeypatch.setattr(
        checker,
        "run_tlc",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(
            [], returncode, stdout=stdout
        ),
    )
    dotnet_calls: list[list[str]] = []
    monkeypatch.setattr(
        checker.subprocess,
        "run",
        lambda cmd, **_kwargs: (
            dotnet_calls.append(list(cmd))
            or subprocess.CompletedProcess(cmd, 0)
        ),
    )

    assert checker.compare_callers(tmp_path, timeout_seconds=10.0, jobs=2) == 1
    assert dotnet_calls == []


def test_compiled_selection_requires_every_projected_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """A different case with the same row count must not reach C#."""
    checker = _load_checker()
    name = "CiAdoptedSelectionOracle"
    oracle = next(item for item in checker.ORACLES if item.config == name)
    monkeypatch.setattr(checker, "ORACLES", (oracle,))
    prefix, _width, _observations, cases = checker.HANDOFF_PROJECTIONS[name]
    changed_cases = (cases - {"selective:adopted:module"}) | {"bogus"}
    rows = "\n".join(
        json.dumps(f"{prefix}|{case}|selective|||") for case in changed_cases
    )

    def run_tlc(module: str, config: str, _timeout_seconds: float):
        assert (module, config) == ("CiSelectionOracle", name)
        return subprocess.CompletedProcess([], 0, stdout=rows)

    monkeypatch.setattr(checker, "run_tlc", run_tlc)
    assert checker.compare_callers(tmp_path, jobs=1) == 1
    assert not (tmp_path / f"{name}.txt").exists()
