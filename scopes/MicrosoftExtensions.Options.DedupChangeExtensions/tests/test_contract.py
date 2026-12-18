"""Compare options callbacks with the original finite and serial witnesses."""

import subprocess
from pathlib import Path

import pytest
from repo.tests.library import check_package
from repo.tests.tlc import expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
PROJECT = "MicrosoftExtensions.Options.DedupChangeExtensions"
SUBSCRIBER = OWNER / "tests/OptionsSubscriber/OptionsSubscriber.csproj"
DEFAULT = '<<"default", <<"A2", "B2", "A1">>, '
NAMED = '<<"Secondary", <<"default:B2", "B2", "B1">>, '


def test_public_package(tmp_path: Path) -> None:
    check_package(OWNER, tmp_path, PROJECT, PROJECT)


def histories(tmp_path: Path, model: str, states: int) -> Path:
    trace = tmp_path / "expected.txt"
    result = run_tlc(
        OWNER, tmp_path, model, model, timeout=90, fingerprint=0, trace=trace
    )
    expect_states(result, states)
    return trace


@pytest.mark.tlc
def test_policy_histories(tmp_path: Path) -> None:
    trace = histories(tmp_path, "NotificationHistory", 8520)
    expected = [
        DEFAULT + '"snapshot", <<2, 3>>, TRUE, TRUE>>',
        DEFAULT + '"identity", <<1, 3>>, FALSE, TRUE>>',
        DEFAULT + '"overlap", <<2, 3>>, TRUE, TRUE>>',
        DEFAULT + '"overlap", <<3, 2>>, TRUE, FALSE>>',
        NAMED + '"snapshot", <<2>>, TRUE, TRUE>>',
        NAMED + '"shared", <<>>, FALSE, TRUE>>',
    ]
    assert sorted(trace.read_text().splitlines()) == sorted(expected)


@pytest.mark.tlc
def test_serial_subscribers(tmp_path: Path) -> None:
    trace = histories(tmp_path, "SerialOracle", 1462)
    build = tmp_path / "build"
    # Only this private subscriber sees the original test-only opt-in.
    subprocess.run(
        [
            "dotnet",
            "build",
            SUBSCRIBER,
            "-c",
            "Release",
            "--artifacts-path",
            build,
            "-p:RestoreLockedMode=true",
            "-p:EnableUnsafeBinaryFormatterSerialization=true",
        ],
        check=True,
    )
    app = build / "bin/OptionsSubscriber/release/OptionsSubscriber.dll"
    output = subprocess.check_output(["dotnet", app, trace], text=True)
    rows = output.splitlines()
    assert len(rows) == len(set(rows)) == 8
    assert all(row.startswith("Matched 1170 serial histories:") for row in rows)

    partial = tmp_path / "incomplete.txt"
    partial.write_text("\n".join(trace.read_text().splitlines()[1:]))
    control = subprocess.run(
        ["dotnet", app, partial], capture_output=True, text=True
    )
    assert control.returncode == 1
    assert "Incomplete: expected one SerialOracle row" in control.stderr
