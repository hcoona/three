"""DDNS-001: compare TLC terminal observations with the xUnit input table."""

import json
from itertools import product
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]


@pytest.mark.tlc
def test_cycle_projection(tmp_path: Path) -> None:
    trace = tmp_path / "cycles"
    result = run_tlc(OWNER, tmp_path, "CycleOracle", "CycleOracle", trace=trace)
    expect_states(result, 2017, branches=1)
    assert "Checking temporal properties for the complete state space" in result.stdout
    rows = []
    for line in trace.read_text().splitlines():
        assert line.startswith("<<") and line.endswith(">>")
        rows.append(json.loads("[" + line[2:-2] + "]"))
    profiles = {
        "missing",
        "stale",
        "current",
        "alias",
        "duplicate",
        "proxy",
        "pageError",
        "writeError",
        "zoneError",
    }
    assert sorted((x, y) for x, y, _, _, _ in rows) == sorted(
        product(profiles, repeat=2)
    )
    table = json.loads((OWNER / "verification/cycles.json").read_bytes())
    assert sorted(rows) == table


@pytest.mark.tlc
@pytest.mark.parametrize(
    "config,prop",
    [
        ("KeepPrefix", "Conservative"),
        ("SkipPeer", "Complete"),
        ("LoseFailure", "ExactExit"),
    ],
)
def test_broken_cycle(tmp_path: Path, config: str, prop: str) -> None:
    expect_invariant(run_tlc(OWNER, tmp_path, "CycleOracle", config), prop)
