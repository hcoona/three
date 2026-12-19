"""Isolate TLC runs for owner-local pytest suites and repository models."""

import json
import os
import subprocess
from functools import cache
from pathlib import Path


@cache
def tla_jar() -> Path:
    location = subprocess.check_output(
        ["mise", "where", "github:tlaplus/tlaplus"],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
    ).strip()
    return Path(location) / "tla2tools.jar"


def module_path(owner: Path, participants: tuple[Path, ...]) -> str:
    """Keep single-owner resolution unchanged; opt into shared contracts."""
    if not participants:
        return "../specs"
    imports = [root.resolve() / "specs" for root in participants]
    seen: dict[str, Path] = {}
    for folder in (owner / "verification", owner / "specs", *imports):
        if not folder.is_dir() or os.pathsep in str(folder):
            raise ValueError(f"Invalid TLC module directory: {folder}")
        for path in folder.glob("*.tla"):
            if path.name in seen:
                raise ValueError(
                    f"Ambiguous TLC module {path.name}: {seen[path.name]} and {path}"
                )
            seen[path.name] = path
    return os.pathsep.join(["../specs", *map(str, imports)])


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
) -> subprocess.CompletedProcess[str]:
    if trace is not None and (
        trace.parent != tmp_path or trace.exists() or trace.is_symlink()
    ):
        raise ValueError("Use a fresh trace file directly under tmp_path.")
    result = subprocess.run(
        [
            "java",
            "-XX:+UseParallelGC",
            # TLA+ Tools 1.7.4 shares module files outside -metadir (tlaplus/tlaplus#378).
            f"-Djava.io.tmpdir={tmp_path}",
            f"-DTLA-Library={module_path(owner, participants)}",
            "-cp",
            str(tla_jar()),
            "tlc2.TLC",
            *(["-fp", str(fingerprint)] if fingerprint is not None else []),
            *(["-workers", "1", "-userFile", str(trace)] if trace else []),
            "-metadir",
            str(tmp_path / "states"),
            "-config",
            f"{config}.cfg",
            f"{model}.tla",
        ],
        cwd=owner / "verification",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        text=True,
    )
    if report := os.environ.get("CI_TLC_REPORT"):
        path = owner / "verification" / f"{config}.cfg"
        with Path(report).open("a", encoding="utf-8") as stream:
            node = os.environ["PYTEST_CURRENT_TEST"].removesuffix(" (call)")
            ticket = os.environ["CI_PYTEST_TICKET"]
            print(json.dumps([ticket, str(path.absolute()), node]), file=stream)
    return result


def expect_states(result: subprocess.CompletedProcess[str], expected: int) -> None:
    assert result.returncode == 0, result.stdout
    summary = f", {expected} distinct states found, 0 states left on queue."
    assert summary in result.stdout, result.stdout


def expect_invariant(
    result: subprocess.CompletedProcess[str], name: str, *, initial: bool = False
) -> None:
    assert result.returncode == 12, result.stdout
    suffix = " by the initial state:" if initial else "."
    assert f"Invariant {name} is violated{suffix}" in result.stdout, result.stdout
