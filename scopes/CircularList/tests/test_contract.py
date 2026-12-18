"""Acceptance checks for CircularList's published shape and model bounds."""

import json
import subprocess
from itertools import product
from pathlib import Path

import pytest
from repo.tests.library import check_package
from repo.tests.tlc import expect_states, run_tlc
from scopes.CircularList.specs.arithmetic import PROOF_CASES, run_proofs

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


@pytest.mark.tlc
def test_append_oracle(tmp_path: Path) -> None:
    """RING-001: compare every bounded history with the packaged DLL."""
    trace = tmp_path / "expected.txt"
    result = run_tlc(
        OWNER, tmp_path, "AppendOracle", "AppendOracle", trace=trace
    )
    expect_states(result, 161)
    expected = {}
    for line in trace.read_text().splitlines():
        assert line.startswith("<<") and line.endswith(">>")
        capacity, size, count, *data = map(int, line[2:-2].split(", "))
        assert 0 <= count <= size and len(data) == 2 * size
        key = (capacity, *data[:size])
        assert key not in expected
        contents = data[size : size + count]
        evicted = data[size + count :]
        expected[key] = [contents, evicted, contents if evicted else []]

    # Do not derive the required calls from the trace we happen to receive.
    inputs = [
        (capacity, *history)
        for capacity in range(1, 4)
        for length in range(5)
        for history in product((1, 2), repeat=length)
    ]
    assert set(expected) == set(inputs)
    check_package(
        OWNER,
        tmp_path,
        "CircularList",
        "IO.Github.Hcoona.Collections.CircularList",
    )
    output = subprocess.check_output(
        ["dotnet", "bin/Release/net11.0/Consumer.dll", "--observe"],
        cwd=tmp_path / "consumer",
        input=json.dumps(inputs),
        text=True,
    )
    for key, row in zip(inputs, output.splitlines(), strict=True):
        assert json.loads(row) == expected[key], key


@pytest.mark.tlc
def test_reversed_view_breaks_refinement(tmp_path: Path) -> None:
    result = run_tlc(OWNER, tmp_path, "AppendOracle", "ReverseView")
    assert result.returncode == 13, result.stdout
    assert "Action property Refines is violated." in result.stdout, (
        result.stdout
    )
