"""Exhaust the original scopes and check admission and recovery faults."""

import re
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc

from .lite_workspace.evidence import (
    MODELS,
    OWNER,
    SUMMARY,
    diagnostic,
    report,
    root,
    verify_model,
)


@pytest.mark.tlc
@pytest.mark.parametrize("config", list(MODELS))
def test_exhaustive(tmp_path: Path, config: str) -> None:
    # Each case owns just this exclusive output directory, even in CI.
    folder = root(tmp_path) / "models" / config
    folder.mkdir(parents=True)
    result = run_tlc(
        OWNER, tmp_path, config.removesuffix("Workspace"), config, workers=4
    )
    diagnostic(folder / "model.stdout", result)
    expect_states(result, MODELS[config])
    assert SUMMARY in result.stdout.splitlines()
    assert re.search(
        r"Checking .*temporal properties for the complete state space", result.stdout
    )
    report(folder, {config: "passed"})
    verify_model(folder, config, publish=True)


@pytest.mark.tlc
def test_admission(tmp_path: Path) -> None:
    expect_states(run_tlc(OWNER, tmp_path, "RunAdmission", "RunAdmission"), 12)


@pytest.mark.tlc
@pytest.mark.parametrize(
    ("config", "property_name"),
    [("PartialRun", "ReadyOnlyAfterSetup"), ("UnboundWorktrees", "SnapshotFirst")],
)
def test_admission_fault(tmp_path: Path, config: str, property_name: str) -> None:
    expect_invariant(run_tlc(OWNER, tmp_path, "RunAdmission", config), property_name)


@pytest.mark.tlc
def test_merge_is_not_tip(tmp_path: Path) -> None:
    result = run_tlc(OWNER, tmp_path, "RecoveryControls", "UseTip")
    assert result.returncode == 13, result.stdout
    # TLC reports the source range of the instantiated action property.
    high = (OWNER / "specs/AtomicOrganization.tla").read_text().splitlines()
    line = next(
        i for i, v in enumerate(high, 1) if v.startswith("WorkspaceSafetySpec ==")
    )
    assert re.search(
        rf"Error: Action property line {line}, col \d+ to line {line}, col \d+ of module AtomicOrganization is violated\.",
        result.stdout,
    ), result.stdout
    assert (
        "<ExecuteArtifactCas " in result.stdout and "<CrashController " in result.stdout
    )
    assert "<ByTip " in result.stdout and "{1, 2, 3, 4}" in result.stdout


@pytest.mark.tlc
def test_abandoned_request(tmp_path: Path) -> None:
    cfg = "AbandonPending"
    properties = (OWNER / "verification" / (cfg + ".cfg")).read_text().splitlines()
    assert [line for line in properties if line.startswith("PROPERTY")] == [
        "PROPERTY RequestResolutionLiveness"
    ]
    result = run_tlc(OWNER, tmp_path, "RecoveryControls", cfg)
    assert (
        result.returncode == 13 and "Temporal properties were violated" in result.stdout
    ), result.stdout
    assert "<InterruptPending " in result.stdout
    last = result.stdout.split("<InterruptPending ")[-1]
    assert 'status |-> "committing"' in last and "Stuttering" in last


def test_model_inventory() -> None:
    assert {p.stem for p in (OWNER / "verification").glob("*.cfg")} == set(MODELS) | {
        "RunAdmission",
        "UnboundWorktrees",
        "PartialRun",
        "WorkspaceTrace",
        "UseTip",
        "AbandonPending",
    }
