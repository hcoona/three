"""PLATFORM-012: check the configuration used by the native TLC process."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc, tla_jar

pytestmark = pytest.mark.tlc

SAMPLE = """---- MODULE Sample ----
VARIABLE x
Init == x = 0
Next == x' = 1
Forbidden == x = 0
Domain == x \\in {0, 1}
Returns == []<>(x = 0)
====
"""
CONFIG = "INIT Init\nNEXT Next\nINVARIANT Forbidden\n"


@pytest.fixture
def owner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for key in ("JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS"):
        monkeypatch.delenv(key, raising=False)
    root = tmp_path / "Case"
    (root / "specs").mkdir(parents=True)
    (root / "verification").mkdir()
    (root / "specs/Sample.tla").write_text(SAMPLE)
    (root / "verification/Check.Case.cfg").write_text(CONFIG)
    monkeypatch.setenv("CI_TLC_REPORT", str(tmp_path / "observed"))
    monkeypatch.setenv("CI_PYTEST_TICKET", "local")
    return root


def uses(owner: Path) -> int:
    report = owner.parent / "observed"
    if not report.exists():
        return 0
    lines = report.read_text().splitlines()
    case = os.environ["PYTEST_CURRENT_TEST"].removesuffix(" (call)")
    expected = ["local", str(owner / "verification/Check.Case.cfg"), case]
    assert [json.loads(line) for line in lines] == [expected] * len(lines)
    return len(lines)


def check_profile(result: subprocess.CompletedProcess[str], workers: int = 1) -> None:
    args = result.args
    expected = ["-XX:CompileThresholdScaling=2.0"] if workers == 1 else []
    assert args[:3] == [
        "java",
        "-XX:+UseParallelGC",
        "-XX:UserThreadWaitAttemptsAtExit=0",
    ]
    assert args[3].startswith("-Djava.io.tmpdir=")
    assert args[4].startswith("-DTLA-Library=")
    assert args[5 : args.index("tlc2.TLC") + 1] == [
        *expected,
        "-cp",
        str(tla_jar()),
        "tlc2.TLC",
    ]
    assert not any(arg.startswith("-X") for arg in args[args.index("tlc2.TLC") + 1 :])
    for key in ("JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS"):
        assert key not in os.environ and f"Picked up {key}:" not in result.stdout


@pytest.mark.parametrize("workers", [1, 2, 3])
def test_final_scan(owner: Path, tmp_path: Path, workers: int) -> None:
    (owner / "specs/Sample.tla").write_text(
        SAMPLE.replace(
            "====",
            "Spec == Init /\\ [][Next]_x /\\ WF_x(Next)\nDone == <>(x = 1)\n====",
        )
    )
    path = owner / "verification/Check.Case.cfg"
    path.write_text("SPECIFICATION Spec\nPROPERTY Done\n")
    result = run_tlc(owner, tmp_path, "Sample", "Check.Case", workers=workers)
    expect_states(result, 2, branches=1)
    check_profile(result, workers)
    args = result.args
    options = args[args.index("tlc2.TLC") + 1 : args.index("-metadir")]
    assert options == (
        [] if workers == 1 else ["-workers", str(workers), "-lncheck", "final"]
    )
    with pytest.raises(AssertionError, match="Expected Checking"):
        expect_states(result, 2, branches=2)
    (finish,) = [
        line
        for line in result.stdout.splitlines(keepends=True)
        if line.startswith("Finished checking temporal properties in ")
    ]
    without = result.stdout.replace(finish, "")
    for text in (
        without,
        without + finish,
        result.stdout.replace("complete state space", "current state space"),
        result.stdout.replace("2 total distinct states", "1 total distinct states"),
    ):
        altered = subprocess.CompletedProcess(result.args, result.returncode, text)
        with pytest.raises(AssertionError, match="Expected Checking"):
            expect_states(altered, 2, branches=1)
    assert uses(owner) == 1


def test_absent_scan(owner: Path, tmp_path: Path) -> None:
    (owner / "verification/Check.Case.cfg").write_text(
        CONFIG.replace("Forbidden", "Domain")
    )
    result = run_tlc(owner, tmp_path, "Sample", "Check.Case")
    expect_states(result, 2)
    with pytest.raises(AssertionError, match="Expected Checking"):
        expect_states(result, 2, branches=1)
    # A use is neither evidence of a temporal scan nor a passing verdict.
    assert uses(owner) == 1


def test_configuration_binding(owner: Path, tmp_path: Path) -> None:
    """The adjacent copy would explore two states with no violation."""
    (tmp_path / "Sample.tla").write_text(SAMPLE)
    (tmp_path / "Check.Case.cfg").write_text(CONFIG.replace("Forbidden", "Domain"))
    with pytest.raises(ValueError, match="stem"):
        run_tlc(owner, tmp_path, str(tmp_path / "Sample"), "Check.Case")
    assert uses(owner) == 0
    result = run_tlc(owner, tmp_path, "Sample", "Check.Case", fingerprint=17)
    expect_invariant(result, "Forbidden")
    assert "with fp 17 " in result.stdout
    check_profile(result)
    assert uses(owner) == 1


@pytest.mark.parametrize("fault", ["linked", "missing", "redirect", "duplicate"])
def test_unbound_input(owner: Path, tmp_path: Path, fault: str) -> None:
    config = owner / "verification/Check.Case.cfg"
    other = owner / "specs/Check.Case.cfg"
    other.write_text(CONFIG.replace("Forbidden", "Domain"))
    name = "Check.Case"
    if fault == "redirect":
        name = "../specs/Check.Case"
    elif fault == "duplicate":
        (owner / "verification/Sample.tla").write_text(SAMPLE)
    else:
        config.unlink()
        if fault == "linked":
            config.symlink_to(other)
    with pytest.raises(ValueError):
        run_tlc(owner, tmp_path, "Sample", name)
    assert uses(owner) == 0


def test_unreadable_model_does_not_supply_a_use(owner: Path, tmp_path: Path) -> None:
    (owner / "specs/Sample.tla").write_text(
        "---- MODULE Sample ----\nEXTENDS Missing\n====\n"
    )
    result = run_tlc(owner, tmp_path, "Sample", "Check.Case")
    assert result.returncode != 0
    assert "Cannot find source file for module Missing" in result.stdout
    assert uses(owner) == 0


def test_invalid_config(owner: Path, tmp_path: Path) -> None:
    (owner / "verification/Check.Case.cfg").write_text("BAD INPUT\n")
    result = run_tlc(owner, tmp_path, "Sample", "Check.Case")
    assert result.returncode != 0
    assert uses(owner) == 0


def test_trace_before_evaluation_error(owner: Path, tmp_path: Path) -> None:
    """TLC can emit a real row and a final summary even when evaluation fails."""
    source = owner / "specs/Sample.tla"
    source.write_text(
        r"""---- MODULE Sample ----
EXTENDS TLC
VARIABLE x
Init == x = 0
Next == x' = CHOOSE y \in {} : TRUE
Emit == PrintT(x)
====
"""
    )
    (owner / "verification/Check.Case.cfg").write_text(
        "INIT Init\nNEXT Next\nINVARIANT Emit\n"
    )
    trace = tmp_path / "rows"
    result = run_tlc(owner, tmp_path, "Sample", "Check.Case", trace=trace)
    assert f"Parsing file {source}" in result.stdout.splitlines()
    assert trace.read_text().splitlines() == ["0"]
    assert "no element of S satisfied P." in result.stdout
    assert result.returncode == 75, result.stdout
    check_profile(result)
    assert uses(owner) == 0


def test_no_launch_receipt(
    owner: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Return a real empty process response instead of depending on a Unix
    # executable at a fixed location. Other cases run the locked checker.
    empty = subprocess.run(
        [sys.executable, "-I", "-S", "-"],
        input="",
        text=True,
        capture_output=True,
        check=True,
    )
    tla_jar()
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: empty)
    result = run_tlc(owner, tmp_path, "Sample", "Check.Case")
    assert result.returncode == 0 and not result.stdout
    assert uses(owner) == 0


def test_replay_observations(owner: Path, tmp_path: Path) -> None:
    """A finite prefix alone must not establish a witness."""
    (owner / "specs/Receipt.tla").write_text(
        """---- MODULE Receipt ----
EXTENDS Integers, Sequences
CONSTANT Records
VARIABLE cursor
Init == cursor = 0
Next ==
    /\\ cursor < Len(Records)
    /\\ Records[cursor + 1] =
          IF cursor = 0 THEN [phase |-> "started", ready |-> FALSE, checks |-> <<>>]
          ELSE [phase |-> "done", ready |-> TRUE, checks |-> <<[exit |-> -1, note |-> ""]>>]
    /\\ cursor' = cursor + 1
NoWitness == cursor < Len(Records)
Other == cursor = 0
====
"""
    )
    config = owner / "verification/Check.Case.cfg"
    base = "INIT Init\nNEXT Next\nCONSTANT Records <- RecordedRows\nINVARIANT "
    finite = "\nCHECK_DEADLOCK FALSE\n"
    config.write_text(base + "NoWitness" + finite)

    def replay(name: str, ready: bool):
        work = tmp_path / name
        work.mkdir()
        # Neither another input file nor a leftover configuration is a library.
        (work / "TlcReplay.tla").write_text("invalid")
        (work / config.name).write_text("invalid")
        result = run_tlc(
            owner,
            work,
            "Receipt",
            "Check.Case",
            replay=[
                {"phase": "started", "ready": False, "checks": []},
                {"phase": "done", "ready": ready, "checks": [{"exit": -1, "note": ""}]},
            ],
        )
        check_profile(result)
        assert not list(owner.rglob("TlcReplay.tla"))
        assert list(work.rglob("TlcReplay.tla")) == [work / "TlcReplay.tla"]
        return result

    expect_invariant(replay("witness", True), "NoWitness")
    expect_states(replay("exhausted", False), 2)
    config.write_text(base + "Other" + finite)
    wrong = replay("unrelated", True)
    expect_invariant(wrong, "Other")
    assert "Invariant NoWitness is violated" not in wrong.stdout
    config.write_text(base + "NoWitness\n")
    deadlock = replay("deadlock", False)
    assert deadlock.returncode == 11 and "Deadlock reached." in deadlock.stdout
    assert uses(owner) == 4


@pytest.mark.parametrize(
    "rows",
    [[], [{}], [{"ok": 2**31}], [{"x": '")\n===='}], [{"a |-> b": 0}], [{"x": None}]],
)
def test_invalid_observations(owner: Path, tmp_path: Path, rows: list[dict]) -> None:
    with pytest.raises(ValueError, match="replay"):
        run_tlc(owner, tmp_path, "Sample", "Check.Case", replay=rows)
    assert uses(owner) == 0


def test_ambiguous_replay(owner: Path, tmp_path: Path) -> None:
    peer = tmp_path / "Peer"
    (peer / "specs").mkdir(parents=True)
    (peer / "specs/TlcReplay.tla").write_text(SAMPLE)
    with pytest.raises(ValueError, match="Ambiguous TLC module TlcReplay"):
        run_tlc(
            owner,
            tmp_path,
            "Sample",
            "Check.Case",
            replay=[{"x": 1}],
            participants=(peer,),
        )
    assert uses(owner) == 0


def test_parallel_progress(owner: Path, tmp_path: Path) -> None:
    (owner / "verification/Check.Case.cfg").write_text(
        "INIT Init\nNEXT Next\nPROPERTY Returns\n"
    )
    result = run_tlc(owner, tmp_path, "Sample", "Check.Case", workers=4)
    assert result.returncode == 13, result.stdout
    assert "4 workers" in result.stdout
    check_profile(result, 4)
    assert result.args[result.args.index("-lncheck") + 1] == "final"
    assert "Temporal properties were violated" in result.stdout
    assert "Stuttering" in result.stdout
    assert uses(owner) == 1


def test_worker_limits(owner: Path, tmp_path: Path) -> None:
    trace = tmp_path / "out"
    with pytest.raises(ValueError, match="either"):
        run_tlc(owner, tmp_path, "Sample", "Check.Case", replay=[{"x": 1}], trace=trace)
    assert not trace.exists()
    for count in (0, 5, True):
        with pytest.raises(ValueError, match="workers"):
            run_tlc(owner, tmp_path, "Sample", "Check.Case", workers=count)
    with pytest.raises(ValueError, match="one worker"):
        run_tlc(
            owner, tmp_path, "Sample", "Check.Case", workers=2, trace=tmp_path / "out"
        )
    with pytest.raises(ValueError, match="one worker"):
        run_tlc(owner, tmp_path, "Sample", "Check.Case", workers=2, replay=[{"x": 1}])
    assert uses(owner) == 0
