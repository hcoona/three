"""Keep renderer model bounds, witness and counterexamples distinct."""

import json
import tomllib
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
CASES = [
    ("CodeHighlighting", "CodeHighlighting", 9216, False),
    (
        "CodeHighlighting",
        "HljsCloseTagsCounterexample",
        "StrictNestedTokenClassOrder",
        True,
    ),
    (
        "CodeHighlighting",
        "InlineSubsTradeoffCounterexample",
        "UnconditionalInlineSubsOnHighlighted",
        True,
    ),
    (
        "IngestionAndScope",
        "AdditiveProcessorAssetRaceCounterexample",
        "IngestionAndAssetLaw",
        False,
    ),
    (
        "IngestionAndScope",
        "AsciiDocOnlyTaxonomyCounterexample",
        "IngestionAndAssetLaw",
        False,
    ),
    ("IngestionAndScope", "IngestionAndScope", 36864, False),
    (
        "IngestionAndScope",
        "MultiPostDomIdCounterexample",
        "StrictMultiPostDomIdUniqueness",
        True,
    ),
    (
        "IngestionAndScope",
        "MultiPostSectionXrefCounterexample",
        "MultiPostSectionXrefIntegrity",
        True,
    ),
    (
        "IngestionAndScope",
        "NaiveRelativeBaseDirCounterexample",
        "FilesystemIsolationLaw",
        True,
    ),
    ("IngestionAndScope", "UntrustedInputCounterexample", "UntrustedInputSafety", True),
    ("PostPipeline", "AnonPostRenderCounterexample", "LiteralAndStemFidelity", True),
    ("PostPipeline", "PostPipeline", 12222, False),
    ("PostPipeline", "PostPipelineRendererOnly", 1134, False),
    ("PostPipeline", "PostPipelineWitness", "NeverRendersPost", True),
    ("PostPipeline", "PostRawNunjucksCounterexample", "LiteralAndStemFidelity", True),
    (
        "PostPipeline",
        "PostTagTradeoffCounterexample",
        "HexoTagExpansionSupported",
        True,
    ),
    ("PostPipeline", "SyncRenderCounterexample", "SyncRenderSupported", True),
]


def test_model_inventory() -> None:
    configs = [config for _, config, _, _ in CASES]
    files = (OWNER / "verification").glob("*.cfg")
    assert sorted(configs) == sorted(path.stem for path in files)


def test_package_manager_matches_tool_lock() -> None:
    root = OWNER.parents[1]
    with (root / "mise.lock").open("rb") as stream:
        (pnpm,) = tomllib.load(stream)["tools"]["pnpm"]
    manifest = json.loads((root / "package.json").read_bytes())
    assert manifest["packageManager"] == f"pnpm@{pnpm['version']}"


@pytest.mark.tlc
@pytest.mark.parametrize(("model", "config", "expected", "initial"), CASES)
def test_semantics(
    tmp_path: Path, model: str, config: str, expected: int | str, initial: bool
) -> None:
    result = run_tlc(OWNER, tmp_path, model, config)
    if isinstance(expected, int):
        expect_states(result, expected)
    else:
        expect_invariant(result, expected, initial=initial)
