"""Exhaust the original scopes and check admission, recovery and command faults."""

import re
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc

from .lite_workspace.evidence import (
    MODELS,
    OWNER,
    diagnostic,
    report,
    root,
    verify_model,
    verify_temporal,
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
    verify_temporal(config, result.stdout.splitlines())
    report(folder, {config: "passed"})
    verify_model(folder, config, publish=True)


@pytest.mark.tlc
def test_admission(tmp_path: Path) -> None:
    expect_states(
        run_tlc(OWNER, tmp_path, "RunAdmission", "RunAdmission"), 12, branches=1
    )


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


@pytest.mark.tlc
def test_command_settlement(tmp_path: Path) -> None:
    trace = tmp_path / "observations"
    result = run_tlc(
        OWNER, tmp_path, "CommandSettlement", "CommandSettlement", trace=trace
    )
    expect_states(result, 29)
    assert re.search(
        r"Checking temporal properties for the complete state space with 29 total distinct states at .*\n"
        r"Finished checking temporal properties in .*\n"
        r"Model checking completed\. No error has been found\.",
        result.stdout,
    ), result.stdout
    rows = sorted(trace.read_text().splitlines())
    assert rows == [
        '<<"blocked", FALSE, "TimedOut", FALSE, "Failed">>',
        '<<"clear", TRUE, "Passed", TRUE, "Passed">>',
        '<<"late", FALSE, "TimedOut", FALSE, "Failed">>',
        '<<"writer", FALSE, "TimedOut", FALSE, "Failed">>',
    ]


@pytest.mark.tlc
@pytest.mark.parametrize(
    ("config", "violation", "result", "drained", "child", "held"),
    [
        ("ParentWithoutDrain", "NoEarlySuccess", "Passed", False, True, True),
        ("DrainWithoutStop", "SafeAdmission", "Passed", True, True, True),
        ("LeaseWithoutStop", "SafeAdmission", "Passed", True, True, False),
        ("ContinueExpired", "SafeAdmission", "TimedOut", False, False, False),
    ],
)
def test_command_fault(
    tmp_path: Path,
    config: str,
    violation: str,
    result: str,
    drained: bool,
    child: bool,
    held: bool,
) -> None:
    run = run_tlc(OWNER, tmp_path, "CommandSettlement", config)
    expect_invariant(run, violation)
    advanced = violation == "SafeAdmission"
    last = run.stdout.rsplit("State ", 1)[-1]
    assert ("<Continue " if advanced else "<Finish ") in last
    assert f'result = "{result}"' in last
    for name, flag in {
        "parent": False,
        "drained": drained,
        "child": child,
        "held": held,
        "advanced": advanced,
    }.items():
        assert f"{name} = {str(flag).upper()}" in last


@pytest.mark.tlc
def test_local_handoff(tmp_path: Path) -> None:
    trace = tmp_path / "handoff"
    run = run_tlc(OWNER, tmp_path, "LocalHandoff", "LocalHandoff", trace=trace)
    expect_states(run, 121, branches=1)
    assert re.search(
        r"Checking temporal properties for the complete state space with 121 total distinct states at .*\n"
        r"Finished checking temporal properties in .*\n"
        r"Model checking completed\. No error has been found\.",
        run.stdout,
    ), run.stdout
    expected = []
    for role, count in (("run", 1), ("root", 3)):
        for held in range(count):
            expected.append(
                f'<<"{role}", {held}, TRUE, FALSE, FALSE, FALSE, "none", FALSE>>'
            )
        expected.append(
            f'<<"{role}", {count}, FALSE, FALSE, FALSE, FALSE, "none", FALSE>>'
        )
        # Only a peer decision sees a fence. All admitted runs end fenced.
        outcomes = ['FALSE, "none"']
        if role == "run":
            outcomes += ['FALSE, "commit"', 'TRUE, "stale"']
        for again in ("FALSE", "TRUE"):
            for decision in outcomes:
                expected.append(
                    f'<<"{role}", {count}, TRUE, {again}, TRUE, {decision}, TRUE>>'
                )
    assert sorted(trace.read_text().splitlines()) == sorted(expected)


@pytest.mark.tlc
@pytest.mark.parametrize(
    ("config", "violation", "step", "fields"),
    [
        ("EarlyListener", "BoundFirst", "Ready", ['role = "run"', "held = 0"]),
        (
            "UnboundEpoch",
            "Admitted",
            "Admit",
            ['role = "run"', "held = 0", "admitted = TRUE"],
        ),
        (
            "UnboundLaunch",
            "Admitted",
            "Admit",
            ['role = "root"', "held = 2", "capacity = 2", "admitted = TRUE"],
        ),
        (
            "ServeBeforeFence",
            "Authorized",
            "Accept",
            ['phase = "bound"', "admitted = FALSE", 'clients = {"'],
        ),
        (
            "StaleForward",
            "Fenced",
            "Decide",
            ["fenced = TRUE", "atDecision = TRUE", 'answer = "commit"'],
        ),
        ("DropClient", "Drained", "Release", ["held = 0", 'clients = {"']),
        ("LeakChannel", "Released", "Release", ['role = "root"', "held = 1"]),
    ],
)
def test_handoff_fault(
    tmp_path: Path, config: str, violation: str, step: str, fields: list[str]
) -> None:
    run = run_tlc(OWNER, tmp_path, "LocalHandoff", config)
    expect_invariant(run, violation)
    last = run.stdout.rsplit("State ", 1)[-1]
    assert f"<{step} " in last
    assert all(field in last for field in fields), last


def test_model_inventory() -> None:
    assert {p.stem for p in (OWNER / "verification").glob("*.cfg")} == set(MODELS) | {
        "RunAdmission",
        "UnboundWorktrees",
        "PartialRun",
        "WorkspaceTrace",
        "UseTip",
        "AbandonPending",
        "CommandSettlement",
        "ParentWithoutDrain",
        "DrainWithoutStop",
        "LeaseWithoutStop",
        "ContinueExpired",
        "LocalHandoff",
        "EarlyListener",
        "UnboundEpoch",
        "UnboundLaunch",
        "ServeBeforeFence",
        "StaleForward",
        "DropClient",
        "LeakChannel",
    }
