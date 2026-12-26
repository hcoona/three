"""DOC-001: check the bounded protocol and its distinguishing fault."""

from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
MODEL = "OutputCommit"


@pytest.mark.tlc
def test_protocol(tmp_path: Path) -> None:
    """Verify safety and completion with the documented bounds."""
    expect_states(run_tlc(OWNER, tmp_path, MODEL, MODEL), 17, branches=1)


@pytest.mark.tlc
def test_counterexample(tmp_path: Path) -> None:
    """A different violation or a failed model run is not evidence."""
    result = run_tlc(OWNER, tmp_path, MODEL, "ExposePartial")
    expect_invariant(result, "NoPartialOutput")
