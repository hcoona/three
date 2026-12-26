"""Isolate TLC runs for owner-local pytest suites and repository models."""

import json
import os
import re
import subprocess
from collections.abc import Iterator
from contextlib import ExitStack
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory


@cache
def tla_jar() -> Path:
    location = subprocess.check_output(
        ["mise", "where", "github:tlaplus/tlaplus"],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
    ).strip()
    return Path(location) / "tla2tools.jar"


def _sources(folder: Path) -> Iterator[Path]:
    if (
        not folder.is_dir()
        or os.pathsep in str(folder.absolute())
        or folder.resolve() != folder.absolute()
    ):
        raise ValueError(f"Invalid TLC module directory: {folder}")
    for path in folder.iterdir():
        if path.suffix == ".tla":
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"Expected a regular TLC module: {path}")
            yield path


def _modules(
    owner: Path, participants: tuple[Path, ...], model: str, generated: Path | None
) -> tuple[str, Path]:
    """Keep the checked-out model distinct from imports and replay data."""
    local = owner / "verification", owner / "specs"
    imports = [root / "specs" for root in participants]
    if generated:
        imports.append(generated)
    seen: dict[str, Path] = {}
    for folder in (*local, *imports):
        if (
            folder == local[1]
            and not participants
            and not folder.exists()
            and not folder.is_symlink()
        ):
            continue  # An owner can keep its only model under verification/.
        for path in _sources(folder):
            if path.name in seen:
                raise ValueError(
                    f"Ambiguous TLC module {path.name}: {seen[path.name]} and {path}"
                )
            seen[path.name] = path
    source = seen.get(f"{model}.tla")
    if source is None or source.parent not in local:
        raise ValueError(f"Expected an owner-local TLC model: {model}")
    return os.pathsep.join(
        ["../specs", *(str(p.absolute()) for p in imports)]
    ), source.absolute()


def _literal(value: object) -> str:
    """Encode a small data subset, never splice external TLA+ expressions."""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if type(value) is int and -(2**31) < value < 2**31:
        return str(value)
    if type(value) is str and re.fullmatch(r"[A-Za-z0-9_-]*", value):
        return json.dumps(value)
    if isinstance(value, list):
        return "<<" + ",\n".join(map(_literal, value)) + ">>"
    if (
        isinstance(value, dict)
        and value
        and all(
            type(k) is str and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", k) for k in value
        )
    ):
        return "[" + ", ".join(f"{k} |-> {_literal(v)}" for k, v in value.items()) + "]"
    raise ValueError("Invalid TLC replay data.")


def _options(
    tmp_path: Path, trace: Path | None, replay: list[dict] | None, workers: int
) -> list[str]:
    if trace is not None and (
        trace.parent != tmp_path or trace.exists() or trace.is_symlink()
    ):
        raise ValueError("Use a fresh trace file directly under tmp_path.")
    if type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError("Expected one to four TLC workers.")
    if trace is not None and replay is not None:
        raise ValueError("Select either TLC trace output or replay input.")
    if workers != 1:
        if trace is not None or replay is not None:
            raise ValueError("TLC traces require one worker.")
        return ["-workers", str(workers), "-lncheck", "final"]
    if trace is not None:
        return ["-workers", "1", "-userFile", str(trace.absolute())]
    return []


def _replay(folder: Path, model: str, records: list[dict]) -> None:
    if (
        not isinstance(records, list)
        or not records
        or not all(isinstance(row, dict) for row in records)
    ):
        raise ValueError("Expected nonempty TLC replay records.")
    (folder / "TlcReplay.tla").write_text(
        f"---- MODULE TlcReplay ----\nEXTENDS {model}\n"
        f"RecordedRows == {_literal(records)}\n====\n",
        encoding="ascii",
    )


def run_tlc(
    owner: Path,
    tmp_path: Path,
    model: str,
    config: str,
    *,
    timeout: int | None = None,
    fingerprint: int | None = None,
    trace: Path | None = None,
    participants: tuple[Path, ...] = (),
    replay: list[dict] | None = None,
    workers: int = 1,
) -> subprocess.CompletedProcess[str]:
    # An absolute module name redirects 1.7.4's configuration lookup even
    # with -config. Keep the owner directory and both simple names together.
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", model) or not re.fullmatch(
        r"[A-Za-z0-9_]+(?:[.-][A-Za-z0-9_]+)*", config
    ):
        raise ValueError("Expected simple TLC model and configuration stems.")
    path = owner / "verification" / f"{config}.cfg"
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular TLC configuration: {path}")
    options = _options(tmp_path, trace, replay, workers)
    with ExitStack() as stack:
        generated = None
        if replay is not None:
            generated = Path(stack.enter_context(TemporaryDirectory(dir=tmp_path)))
            _replay(generated, model, replay)
        library, source = _modules(owner, participants, model, generated)
        entry = generated / "TlcReplay.tla" if generated else source
        result = subprocess.run(
            [
                "java",
                "-XX:+UseParallelGC",
                # Skip HotSpot's native user-thread wait after Java shutdown hooks.
                "-XX:UserThreadWaitAttemptsAtExit=0",
                # TLA+ Tools 1.7.4 shares module files outside -metadir (tlaplus/tlaplus#378).
                f"-Djava.io.tmpdir={tmp_path.absolute()}",
                f"-DTLA-Library={library}",
                # Defer JIT work in every single-worker VM without limiting tiers.
                *(["-XX:CompileThresholdScaling=2.0"] if workers == 1 else []),
                "-cp",
                str(tla_jar()),
                "tlc2.TLC",
                *(["-fp", str(fingerprint)] if fingerprint is not None else []),
                *options,
                "-metadir",
                str(tmp_path.absolute() / "states"),
                "-config",
                path.name,
                entry.name,
            ],
            cwd=path.parent,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            text=True,
        )
    # EC.ExitStatus: completion or a model violation (not setup/evaluation
    # errors). The caller checks the specific result, including named faults.
    report = os.environ.get("CI_TLC_REPORT")
    if (
        report
        and result.returncode in {0, 10, 11, 12, 13, 14}
        and {f"Parsing file {entry}", f"Parsing file {source}"}
        <= set(result.stdout.splitlines())
    ):
        with Path(report).open("a", encoding="utf-8") as stream:
            node = os.environ["PYTEST_CURRENT_TEST"].removesuffix(" (call)")
            ticket = os.environ["CI_PYTEST_TICKET"]
            print(json.dumps([ticket, str(path.absolute()), node]), file=stream)
    return result


def expect_states(
    result: subprocess.CompletedProcess[str], expected: int, *, branches: int = 0
) -> None:
    """The caller supplies the temporal obligation, independently of TLC output."""
    assert result.returncode == 0, result.stdout
    summary = f", {expected} distinct states found, 0 states left on queue."
    assert summary in result.stdout, result.stdout
    if branches:
        label = "" if branches == 1 else f"{branches} branches of "
        start = (
            f"Checking {label}temporal properties for the complete state space "
            f"with {branches * expected} total distinct states at ("
        )
        before, success, _ = result.stdout.partition(
            "Model checking completed. No error has been found."
        )
        scans = [
            line
            for line in before.splitlines()
            if "temporal properties" in line
            and line.startswith(("Checking ", "Finished checking "))
        ]
        assert (
            success
            and len(scans) >= 2
            and scans[-2].startswith(start)
            and scans[-1].startswith("Finished checking temporal properties in ")
        ), f"Expected {start}... and its finish before success, got {scans[-2:]}"


def expect_invariant(
    result: subprocess.CompletedProcess[str], name: str, *, initial: bool = False
) -> None:
    assert result.returncode == 12, result.stdout
    suffix = " by the initial state:" if initial else "."
    assert f"Invariant {name} is violated{suffix}" in result.stdout, result.stdout
