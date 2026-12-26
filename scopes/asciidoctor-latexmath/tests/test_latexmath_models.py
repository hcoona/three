"""Run the original preset and compare complete terminal tables with the gem fixtures."""

import json
from pathlib import Path

import pytest

from repo.tests.sany import modules, sany
from repo.tests.tlc import expect_invariant, expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
INPUTS = OWNER / "verification"
ORIGINAL = [
    ("OutputProjection", "AutomaticFirstTargets", 3),
    (
        "OutputProjection",
        "AutomaticTargetCollisionCounterexample",
        "OutputMatchesSelection",
    ),
    ("RenderDecisionsCheck", "CacheOptionCounterexample", "CacheOptionPrecedence"),
    ("CacheProtocol", "CacheProtocolBypass", 620),
    ("CacheProtocol", "CacheProtocolCommandOverride", 1860),
    ("CacheProtocol", "CacheProtocolEngine", 1860),
    ("CacheProtocol", "CacheProtocolShared", 2697),
    ("CacheProtocol", "CrossCommandReuseCounterexample", "HitUsesConfiguredEngine"),
    ("CacheProtocol", "CrossEngineReuseCounterexample", "HitUsesConfiguredEngine"),
    (
        "OutputProjection",
        "EnginePartitionStaleOutputCounterexample",
        "OutputMatchesSelection",
    ),
    ("OutputProjection", "ExplicitFirstTargets", 3),
    ("CacheProtocol", "MalformedMetadataCounterexample", "HitRequiresCompleteEntry"),
    (
        "CacheProtocol",
        "MalformedMetadataRepairWitness",
        "NeverRepairsMalformedMetadata",
    ),
    (
        "RenderDecisionsCheck",
        "MissingConverterCounterexample",
        "ConverterUsesInstalledTool",
    ),
    (
        "OutputProjection",
        "MixedTargetCollisionCounterexample",
        "OutputMatchesSelection",
    ),
    ("CacheProtocol", "OrphanRecoveryWitness", "NeverRepairsOrphan"),
    ("OutputProjection", "OutputProjection", 4),
    ("OutputProjection", "OutputProjectionDistinctTargets", 3),
    ("RenderDecisionsCheck", "RenderDecisionsCheck", 721),
    ("CacheProtocol", "SameEngineHitWitness", "NeverHits"),
    ("OutputProjection", "StaleOutputCounterexample", "OutputMatchesSelection"),
    ("CacheProtocol", "UnverifiedEntryCounterexample", "HitRequiresCompleteEntry"),
]
FAULTS = {
    "RecoveryOracle": [
        "TrustArtifact",
        "IgnoreCommand",
        "CacheFailure",
        "SkipCopy",
        "LastWord",
    ],
    "StageOracle": ["StageRenew", "StageContinue", "StageLeak", "StageDiscard"],
    "GemDelivery": [
        "FromObserved",
        "AllowSource",
        "AcceptCopy",
        "GroupOnly",
        "SuiteOnly",
        "ExitOnly",
    ],
    "LogOracle": ["CountError", "CarryStats", "RepeatTools"],
    "AssetOracle": [
        "UseSourceDirectory",
        "DiscardMissing",
        "DebugInPlace",
        "PublishMissing",
    ],
}


def test_render_inventory() -> None:
    names = [config for _, config, _ in ORIGINAL]
    assert len(names) == 22
    names.extend(FAULTS)
    for faults in FAULTS.values():
        names.extend(faults)
    assert len(names) == len(set(names))
    assert set(names) == {path.stem for path in INPUTS.glob("*.cfg")}


@pytest.mark.tlc
def test_render_modules(tmp_path: Path) -> None:
    files = modules(OWNER, tmp_path / "modules")
    assert len(files) == 13
    result = sany(tmp_path, files)
    assert result.returncode == 0, result.stdout
    processed = set(result.stdout.splitlines())
    for module in files:
        assert f"Semantic processing of module {module.stem}" in processed, (
            result.stdout
        )


@pytest.mark.tlc
@pytest.mark.parametrize(("model", "config", "expected"), ORIGINAL)
def test_render_model(
    tmp_path: Path, model: str, config: str, expected: int | str
) -> None:
    result = run_tlc(OWNER, tmp_path, model, config, fingerprint=0)
    if isinstance(expected, int):
        expect_states(result, expected)
    else:
        expect_invariant(
            result,
            expected,
            initial=config
            in {"CacheOptionCounterexample", "MissingConverterCounterexample"},
        )


@pytest.mark.tlc
@pytest.mark.parametrize(
    ("model", "states", "fixture", "count"),
    [
        ("RecoveryOracle", 144, "recovery", 36),
        ("StageOracle", 104, "stages", 43),
        ("AssetOracle", 120, "assets", 24),
        ("LogOracle", 135, "logs", 25),
        ("GemDelivery", 106, "", 0),
    ],
)
def test_product_oracle(
    tmp_path: Path, model: str, states: int, fixture: str, count: int
) -> None:
    trace = tmp_path / "histories" if fixture else None
    result = run_tlc(OWNER, tmp_path, model, model, trace=trace, fingerprint=0)
    expect_states(result, states, branches=1)
    assert (
        f"Checking temporal properties for the complete state space with {states} total distinct states"
        in result.stdout
    )
    assert "Finished checking temporal properties" in result.stdout
    if trace:
        # Emit uses only fixed ASCII labels and integer observations.
        seen = [
            json.loads(line.replace("<<", "[").replace(">>", "]"))
            for line in trace.read_text().splitlines()
        ]
        expected = json.loads((INPUTS / f"{fixture}.json").read_bytes())
        assert len(seen) == count and sorted(seen) == sorted(expected)


@pytest.mark.tlc
@pytest.mark.parametrize(
    ("model", "case"), [(m, f) for m, fs in FAULTS.items() for f in fs]
)
def test_render_fault(tmp_path: Path, model: str, case: str) -> None:
    expect_invariant(run_tlc(OWNER, tmp_path, model, case, fingerprint=0), "Exact")
