"""CSV-001: check the bounded protocol and its distinguishing fault."""

import json
from itertools import permutations
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
MODEL = "ExportButton"


@pytest.mark.tlc
def test_protocol(tmp_path: Path) -> None:
    """Verify safety and completion with the documented bounds."""
    expect_states(run_tlc(OWNER, tmp_path, MODEL, MODEL), 7, branches=1)


@pytest.mark.tlc
def test_counterexample(tmp_path: Path) -> None:
    """A different violation or a failed model run is not evidence."""
    result = run_tlc(OWNER, tmp_path, MODEL, "DuplicateControl")
    expect_invariant(result, "OneControl")


@pytest.mark.tlc
def test_activation_examples(tmp_path: Path) -> None:
    """Compare the exact Vitest input with fresh observations, not only totals."""
    trace = tmp_path / "events.txt"
    result = run_tlc(
        OWNER, tmp_path, "ActivationOracle", "ActivationOracle", trace=trace
    )
    expect_states(result, 10, branches=1)
    prefixes = {
        "".join(events[:step])
        for events in permutations("IICC")
        if events[0] == "I"
        for step in range(len(events) + 1)
    }
    rows = []
    for line in trace.read_text().splitlines():
        assert line.startswith("<<") and line.endswith(">>")
        *events, controls, downloads = json.loads("[" + line[2:-2] + "]")
        prefix = "".join(events)
        assert prefix in prefixes, line
        prefixes.remove(prefix)
        rows.append([prefix, controls, downloads])
    assert not prefixes
    examples = OWNER / "tests/fixtures/activation.json"
    assert sorted(rows) == sorted(json.loads(examples.read_bytes()))
