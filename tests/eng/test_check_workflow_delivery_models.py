"""Unit tests for eng/scripts/check_workflow_delivery_models.py."""

from __future__ import annotations

import importlib.util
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

    for module, _prefix, minimum_cases in checker.ORACLES:
        assert (MODELS / f"{module}.tla").is_file()
        assert (MODELS / f"{module}.cfg").is_file()
        assert minimum_cases > 0


def test_run_tlc_forwards_explicit_timeout(monkeypatch: pytest.MonkeyPatch):
    """run_tlc passes timeout=timeout_seconds to subprocess.run."""
    checker = _load_checker()
    recorded: dict[str, object] = {}

    def fake_run(cmd, **kwargs):
        recorded["cmd"] = cmd
        recorded["cwd"] = kwargs["cwd"]
        recorded["timeout"] = kwargs["timeout"]
        return subprocess.CompletedProcess(cmd, 0, stdout="")

    monkeypatch.setattr(checker.subprocess, "run", fake_run)
    result = checker.run_tlc("ReleaseComponentProtocol", "Release", 42.5)
    assert result.returncode == 0
    assert recorded["cwd"] == MODELS
    assert recorded["timeout"] == 42.5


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
    monkeypatch.setattr(checker, "ORACLES", (("TestOracle", "WD-TEST", 2),))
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
