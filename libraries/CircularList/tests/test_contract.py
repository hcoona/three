"""Acceptance checks for CircularList's published shape and model bounds."""

from pathlib import Path

import pytest

from libraries.CircularList.specs.arithmetic import PROOF_CASES, run_proofs
from tests.library import check_package
from tests.tlc import expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]


def test_public_package(tmp_path: Path) -> None:
    check_package(
        OWNER,
        tmp_path,
        "CircularList",
        "IO.Github.Hcoona.Collections.CircularList",
    )


def test_arithmetic() -> None:
    results = list(run_proofs())
    assert tuple(case for case, _, _ in results) == PROOF_CASES
    for case, expected, observed in results:
        assert observed == expected, case


@pytest.mark.tlc
def test_ring_transitions(tmp_path: Path) -> None:
    result = run_tlc(OWNER, tmp_path, "CircularList", "CircularList")
    expect_states(result, 11539)
