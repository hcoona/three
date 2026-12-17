"""Verify WebHDFS package boundaries and the finite provider models."""

from pathlib import Path

import pytest

from tests.library import check_package
from tests.tlc import expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
CASES = [
    ("PathAndProjectionDecisions", "PathAndProjectionDecisions", 560),
    (
        "SnapshotAndStreamConsistency",
        "SnapshotAndStreamConsistency",
        219260,
    ),
    ("PollingChangeToken", "PollingChangeToken", 432896),
    ("PollingChangeToken", "PollingChangeTokenLiveness", 93192),
    (
        "PathAndProjectionDecisions",
        "StructuredExceptionOnlyCounterexample",
        "StructuredExceptionFieldsAloneSuffice",
    ),
    (
        "PathAndProjectionDecisions",
        "NaiveListStatusCounterexample",
        "Http200ListMeansDirectoryExists",
    ),
    (
        "SnapshotAndStreamConsistency",
        "TrustSnapshotLengthCounterexample",
        "SnapshotLengthMatchesStreamBytes",
    ),
    (
        "SnapshotAndStreamConsistency",
        "TwoStepDirEnumerationCounterexample",
        "UncachedTwoStepDirectoryCoherent",
    ),
    (
        "SnapshotAndStreamConsistency",
        "ConcurrentReplaceTornStreamCounterexample",
        "UntornEvenUnderMidStreamReplacement",
    ),
    (
        "SnapshotAndStreamConsistency",
        "HttpFsListFileToDirRaceCounterexample",
        "HttpFsListNeverFabricatesChild",
    ),
    (
        "PollingChangeToken",
        "MtimeOnlyBlindSpotCounterexample",
        "MtimeOnlyDetectsSameMsReplace",
    ),
    (
        "PollingChangeToken",
        "ParentDirMtimeOnlyCounterexample",
        "ParentDirectoryMtimeDetectsChildModify",
    ),
    (
        "PollingChangeToken",
        "PollingAbaBoundaryCounterexample",
        "PollingDetectsTransientAbaMutation",
    ),
]


def test_public_package(tmp_path: Path) -> None:
    check_package(
        OWNER,
        tmp_path,
        "WebHdfs.Extensions.FileProviders",
        "WebHdfs.Extensions.FileProviders",
    )


def test_model_inventory() -> None:
    configs = [config for _, config, _ in CASES]
    files = (OWNER / "verification").glob("*.cfg")
    assert sorted(configs) == sorted(path.stem for path in files)


@pytest.mark.tlc
@pytest.mark.parametrize(("model", "config", "expected"), CASES)
def test_provider_semantics(
    tmp_path: Path, model: str, config: str, expected: int | str
) -> None:
    result = run_tlc(OWNER, tmp_path, model, config)
    if isinstance(expected, int):
        expect_states(result, expected)
    else:
        assert result.returncode == 12, result.stdout
        violation = f"Invariant {expected} is violated"
        if model == "PathAndProjectionDecisions":
            violation += " by the initial state:"
        else:
            violation += "."
        assert violation in result.stdout, result.stdout
