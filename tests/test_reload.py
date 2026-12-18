"""RELOAD-001: one subscriber, two packaged components and a live file."""

import json
import subprocess
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import pytest

from tests.library import build_consumer, pack
from tests.tlc import expect_states, run_tlc

ROOT = Path(__file__).resolve().parents[1]
PARTICIPANTS = (
    ROOT / "libraries/WebHdfs.Extensions.FileProviders",
    ROOT / "libraries/MicrosoftExtensions.Options.DedupChangeExtensions",
)

pytestmark = pytest.mark.tlc


def test_service(tmp_path: Path) -> None:
    result = run_tlc(ROOT, tmp_path, "ConfigReload", "ConfigReload")
    expect_states(result, 32)


@pytest.mark.parametrize(
    ("config", "states"), [("ReloadProtocol", 498), ("LocalReload", 1510)]
)
def test_composition(tmp_path: Path, config: str, states: int) -> None:
    """Even the two broken compositions must pass the local contracts."""
    result = run_tlc(
        ROOT, tmp_path, "ReloadProtocol", config, participants=PARTICIPANTS
    )
    expect_states(result, states)


def test_stale_open(tmp_path: Path) -> None:
    result = run_tlc(
        ROOT, tmp_path, "ReloadProtocol", "StaleOpen", participants=PARTICIPANTS
    )
    assert result.returncode == 13, result.stdout
    assert "Error: Action property Refines is violated." in result.stdout


def test_late_watch(tmp_path: Path) -> None:
    """The successor can quietly start at the revision missed by the reader."""
    result = run_tlc(
        ROOT, tmp_path, "ReloadProtocol", "LateWatch", participants=PARTICIPANTS
    )
    assert result.returncode == 13, result.stdout
    assert "Error: Temporal properties were violated." in result.stdout
    assert "Stuttering" in result.stdout
    # Converges is the only property in this run. Inspect the stuck
    # subscriber, not just the undifferentiated TLC liveness failure.
    final = result.stdout.rsplit("\nState ", 2)[-2]
    assert 'phase = "watch"' in final
    assert 'fault = "none"' in final
    assert "opened = <<1>>" in final
    assert ('edits = <<"A", "B">>' in final and "calls = <<>>" in final) or (
        'edits = <<"B", "A">>' in final and "calls = <<1>>" in final
    )


def reload_client(tmp_path: Path) -> Path:
    """Resolve both candidate packages in one fresh .NET 11 consumer."""
    archives = {
        root.name: pack(root, tmp_path / root.name, root.name) for root in PARTICIPANTS
    }
    output = build_consumer(
        tmp_path,
        ROOT / "tests/fixtures/Reload.cs.in",
        archives,
        # Only the isolated process with the fixed trusted graph opts in.
        "-p:EnableUnsafeBinaryFormatterSerialization=true",
    )
    for name, archive in archives.items():
        dll = f"{name}.dll"
        with ZipFile(archive) as package:
            assert (output / dll).read_bytes() == package.read(f"lib/net11.0/{dll}")
    return output / "Consumer.dll"


def test_watched_options(tmp_path: Path, subtests: pytest.Subtests) -> None:
    """Compare every transport and subscriber event, not just the final value."""
    trace = tmp_path / "expected.txt"
    result = run_tlc(
        ROOT,
        tmp_path,
        "ReloadOracle",
        "ReloadOracle",
        trace=trace,
        participants=PARTICIPANTS,
    )
    expect_states(result, 872)
    plans = [
        (first, second, cut, outage)
        for first, second in product(("A", "B"), repeat=2)
        for cut in ("before", "poll", "lookup", "open")
        for outage in ("none", "poll", "arm", "both")
        if outage not in ("arm", "both") or cut in ("before", "poll")
    ]
    expected = {}
    for line in trace.read_text(encoding="utf-8").splitlines():
        assert line.startswith("<<") and line.endswith(">>")
        row = json.loads("[" + line[2:-2] + "]")
        key = tuple(row[:4])
        assert key not in expected, key
        expected[key] = row[4:]
    assert set(expected) == set(plans)

    # Send only the independently enumerated inputs, never the oracle.
    client = reload_client(tmp_path)
    actual = tmp_path / "observed.jsonl"
    with actual.open("x", encoding="utf-8") as output:
        subprocess.run(
            ["dotnet", client],
            input=json.dumps(plans),
            text=True,
            stdout=output,
            cwd=tmp_path,
            check=True,
            timeout=120,
        )
    for line in actual.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        key = tuple(record["plan"])
        assert key in expected, key
        events = expected.pop(key)
        with subtests.test(plan=key):
            assert record["events"] == events, key
    assert not expected
