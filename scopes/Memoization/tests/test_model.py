"""MEMO-001: check the bounded protocol and its distinguishing fault."""

import json
import shutil
import subprocess
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import pytest
from repo.tests.library import check_package
from repo.tests.tlc import expect_invariant, expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
MODEL = "SerialCache"


@pytest.mark.tlc
def test_protocol(tmp_path: Path) -> None:
    """Verify safety and completion with the documented bounds."""
    expect_states(run_tlc(OWNER, tmp_path, MODEL, MODEL), 10, branches=1)


@pytest.mark.tlc
def test_counterexample(tmp_path: Path) -> None:
    """A different violation or a failed model run is not evidence."""
    result = run_tlc(OWNER, tmp_path, MODEL, "CacheFailure")
    expect_invariant(result, "NoPoison")


def retry_consumer(tmp_path: Path) -> Path:
    """Extend the minimal package consumer with the same cache as MSTest."""
    archive = check_package(OWNER, tmp_path, "Memoization", "Memoization.Net")
    consumer = tmp_path / "consumer"
    project = consumer / "Consumer.csproj"
    tests = OWNER / "tests"
    lock = json.loads(
        (tests / "Memoization.Tests/packages.lock.json").read_bytes()
    )
    cache = "Microsoft.Extensions.Caching.Memory"
    version = lock["dependencies"]["net11.0"][cache]["resolved"]
    shutil.copyfile(tests / "fixtures/Retry.cs.in", consumer / "Program.cs")
    subprocess.run(
        [
            "dotnet",
            "package",
            "add",
            cache,
            "--version",
            f"[{version}]",
            "--project",
            project,
            "--no-restore",
        ],
        cwd=OWNER,
        check=True,
    )
    subprocess.run(
        [
            "dotnet",
            "build",
            project,
            "-c",
            "Release",
            f"-p:RestorePackagesPath={tmp_path / 'packages'}",
        ],
        cwd=OWNER,
        check=True,
    )
    output = consumer / "bin/Release/net11.0"
    with ZipFile(archive) as package:
        assert (output / "Memoization.dll").read_bytes() == package.read(
            "lib/net11.0/Memoization.dll"
        )
    return output / "Consumer.dll"


@pytest.mark.tlc
def test_packaged_retry_history(tmp_path: Path) -> None:
    """Every overload must agree with the oracle after every call, not only on return."""
    trace = tmp_path / "retry.txt"
    result = run_tlc(OWNER, tmp_path, "RetryOracle", "RetryOracle", trace=trace)
    expect_states(result, 15, branches=1)
    expected = {}
    for row in trace.read_text().splitlines():
        assert row.startswith("<<") and row.endswith(">>")
        *prefix, threw, value, calls, entries = map(int, row[2:-2].split(", "))
        assert tuple(prefix) not in expected, row
        expected[tuple(prefix)] = [threw, value, calls, entries]

    inputs = list(product((0, 1), repeat=3))
    assert set(expected) == {
        case[:step] for case in inputs for step in range(1, 4)
    }
    variants = ("explicit", "explicit-options", "default", "default-options")
    remaining = set(product(variants, inputs, range(1, 4)))
    report = subprocess.check_output(
        ["dotnet", retry_consumer(tmp_path)],
        cwd=tmp_path,
        input=json.dumps(inputs),
        text=True,
    )
    for line in report.splitlines():
        record = json.loads(line)
        case = tuple(record["inputs"])
        step = record["step"]
        key = record["variant"], case, step
        assert key in remaining, key
        remaining.remove(key)
        assert record["observation"] == expected[case[:step]], key
    assert not remaining
