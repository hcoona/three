"""RELOAD-001: one subscriber, two packaged components and a live file."""

import json
import subprocess
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import pytest

from repo.tests.library import build_consumer, pack
from repo.tests.tlc import expect_states, run_tlc

ROOT = Path(__file__).resolve().parents[1]
PARTICIPANTS = (
    ROOT.parent / "scopes/WebHdfs.Extensions.FileProviders",
    ROOT.parent / "scopes/MicrosoftExtensions.Options.DedupChangeExtensions",
)

pytestmark = pytest.mark.tlc


def test_service(tmp_path: Path) -> None:
    result = run_tlc(ROOT, tmp_path, "ConfigReload", "ConfigReload")
    expect_states(result, 32, branches=1)


@pytest.mark.parametrize(
    ("config", "states"), [("ReloadProtocol", 498), ("LocalReload", 1510)]
)
def test_composition(tmp_path: Path, config: str, states: int) -> None:
    """Even the two broken compositions must pass the local contracts."""
    result = run_tlc(
        ROOT, tmp_path, "ReloadProtocol", config, participants=PARTICIPANTS
    )
    expect_states(result, states, branches=7 if config == "LocalReload" else 1)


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


type View = tuple[tuple[str, ...], tuple[tuple[int, str], ...], tuple[str, ...]]
type Edges = dict[tuple[View, View], str]


def system_edges(work: Path) -> Edges:
    """Observe ConfigReload directly, independently of the concrete schedule."""
    work.mkdir()
    trace = work / "edges.txt"
    result = run_tlc(ROOT, work, "ReloadEdges", "ReloadEdges", trace=trace)
    expect_states(result, 32)

    def view(row: list) -> View:
        writes, reads, notices = row
        return tuple(writes), tuple((i, v) for i, v in reads), tuple(notices)

    edges: Edges = {}
    for line in trace.read_text(encoding="utf-8").splitlines():
        # These finite rows contain only tuples, integers and simple labels.
        before, after, position = json.loads(line.replace("<<", "[").replace(">>", "]"))
        edge = view(before), view(after)
        assert edge not in edges, line
        edges[edge] = position
    assert len(edges) == 65  # 33 steps and the 32 stutters
    return edges


def service_position(updates: tuple[str, ...], events: list[str], edges: Edges) -> str:
    """Replay only the public view. Do not infer a sample from the plan."""
    actions = [event.split(":", 1) for event in events]
    if tuple(v for op, v in actions if op == "write") != updates:
        return "incomplete schedule"
    samples = [v for op, v in actions if op == "sample"]
    pairing = [op for op, _ in actions if op in ("open", "sample")]
    if pairing != ["open", "sample"] * len(samples):
        return "unpaired open"

    state: View = ((), (), ())
    position = "initial"
    for op, value in actions:
        writes, reads, notices = state
        if op == "write":
            following = (*writes, value), reads, notices
        elif op == "open":
            # The immutable argument arrives later. Place it at capture,
            # even if a second write intervened before the raw callback.
            read = int(value), samples[len(reads)]
            following = writes, (*reads, read), notices
        elif op == "notify":
            following = writes, reads, (*notices, value)
        else:
            continue
        if (state, following) not in edges:
            return f"illegal {op}"
        position = edges[state, following]
        state = following
    return position


def test_missed_update_at_the_fence(tmp_path: Path) -> None:
    """A correct last value does not establish that revision two was read."""
    edges = system_edges(tmp_path / "system")
    first = ["write:B", "open:1"]
    entry = ["sample:B", "notify:B"]
    lost = first + ["write:A"] + entry
    assert service_position(("B", "A"), lost, edges) == "behind, wrong value"
    equal = first + ["write:B"] + entry
    assert service_position(("B", "B"), equal, edges) == "behind, same value"
    refreshed = equal + ["open:2", "sample:B"]
    assert service_position(("B", "B"), refreshed, edges) == "caught up"
    duplicate = refreshed + ["notify:B"]
    assert service_position(("B", "B"), duplicate, edges) == "illegal notify"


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
    expect_states(result, 872, branches=1)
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
    edges = system_edges(tmp_path / "system")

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
        position = service_position(key[:2], record["events"], edges)
        with subtests.test(plan=key, system=position):
            assert record["events"] == events, key
            assert position == "caught up", key
    assert not expected
