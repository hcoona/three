"""Check the Phi package, arithmetic, lifecycle and snapshot history."""

from pathlib import Path

import pytest
from repo.tests.library import check_package
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from scopes.PhiFailureDetector.specs.arithmetic import (
    PROOF_CASES,
    run_proofs,
)

OWNER = Path(__file__).resolve().parents[1]


def test_public_package(tmp_path: Path) -> None:
    check_package(OWNER, tmp_path, "PhiFailureDetector", "PhiFailureDetector")


def test_arithmetic() -> None:
    results = list(run_proofs())
    assert tuple(case for case, _, _ in results) == PROOF_CASES
    for case, expected, observed in results:
        assert observed == expected, case


@pytest.mark.tlc
@pytest.mark.parametrize(
    ("model", "count"),
    [("PhiAccrualFailureDetector", 202552), ("PhiSnapshotHistory", 22107)],
)
def test_state_space(tmp_path: Path, model: str, count: int) -> None:
    expect_states(
        run_tlc(OWNER, tmp_path, model, model),
        count,
        branches=3 if model == "PhiAccrualFailureDetector" else 0,
    )


@pytest.mark.tlc
@pytest.mark.parametrize("fault", ["SplitClock", "LeakyReset"])
def test_illegal_snapshot(tmp_path: Path, fault: str) -> None:
    model = "PhiSnapshotHistory"
    result = run_tlc(OWNER, tmp_path, model, f"{model}.{fault}")
    expect_invariant(result, "LegalSnapshot")
