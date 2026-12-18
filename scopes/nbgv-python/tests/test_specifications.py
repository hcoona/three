"""Exercise every migration baseline and every deliberate counterexample."""

from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
STATES = {
    "BuildLifecycle": 60800,
    "CommandExecution": 7560,
    "MetadataAndTemplates": 7560,
    "MetadataAndTemplatesV3": 7440,
    "VersionProjection": 2160,
    "VersionProjectionV3": 3216,
}
VIOLATIONS = [
    (
        "BuildLifecycle",
        "Pep660EditableDriftCounterexample",
        "EditableMetadataTracksCommitWithoutReinstall",
        False,
    ),
    (
        "CommandExecution",
        "CrossRepoLocalToolBoundaryCounterexample",
        "CrossRepoWithoutTargetManifestSucceeds",
        True,
    ),
    (
        "MetadataAndTemplatesV3",
        "AliasesLastCounterexample",
        "AliasesLastIsSafe",
        True,
    ),
    (
        "MetadataAndTemplatesV3",
        "CoreAloneCounterexample",
        "CoreAloneIsSafe",
        True,
    ),
    (
        "MetadataAndTemplatesV3",
        "DigitCoercionCounterexample",
        "DigitCoercionIsSafe",
        True,
    ),
    (
        "MetadataAndTemplatesV3",
        "SelectedPreCounterexample",
        "SelectedPreIsSafe",
        True,
    ),
    (
        "VersionProjection",
        "DevSlotSaturationCounterexample",
        "ExistsPep440SlotBelowDevH",
        True,
    ),
    (
        "VersionProjection",
        "PermissivePreFoldingCounterexample",
        "PermissiveFoldingPreservesSemVerOrder",
        True,
    ),
    (
        "VersionProjection",
        "PublicIndexParallelCommitCounterexample",
        "PublicIndexDistinguishesParallelCommits",
        True,
    ),
    (
        "VersionProjectionV3",
        "AliasCoexistenceCounterexample",
        "AliasCoexistencePreservesOrder",
        True,
    ),
    (
        "VersionProjectionV3",
        "CheckoutIdentityCounterexample",
        "CheckoutIdentifiesVersion",
        True,
    ),
    (
        "VersionProjectionV3",
        "PepFirstCounterexample",
        "PepFirstPreservesPolarity",
        True,
    ),
]


def test_model_inventory() -> None:
    """Require a single expectation for each verification configuration."""
    configs = [*STATES, *(config for _, config, _, _ in VIOLATIONS)]
    files = (OWNER / "verification").glob("*.cfg")
    assert sorted(configs) == sorted(path.stem for path in files)


@pytest.mark.tlc
@pytest.mark.parametrize("model", STATES)
def test_state_space(tmp_path: Path, model: str) -> None:
    """Check the same bounded search as the original model suite."""
    expect_states(run_tlc(OWNER, tmp_path, model, model), STATES[model])


@pytest.mark.tlc
@pytest.mark.parametrize(
    ("model", "config", "invariant", "initial"), VIOLATIONS
)
def test_counterexample(
    tmp_path: Path, model: str, config: str, invariant: str, *, initial: bool
) -> None:
    """Require the designated violation, not a parse or runtime failure."""
    result = run_tlc(OWNER, tmp_path, model, config)
    expect_invariant(result, invariant, initial=initial)
