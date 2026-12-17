"""Isolate TLC runs for owner-local pytest suites and repository models."""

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


def run_tlc(
    owner: Path, tmp_path: Path, model: str, config: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "java",
            "-XX:+UseParallelGC",
            # TLA+ Tools 1.7.4 shares module files outside -metadir (tlaplus/tlaplus#378).
            f"-Djava.io.tmpdir={tmp_path}",
            "-DTLA-Library=../specs",
            "-cp",
            str(tla_jar()),
            "tlc2.TLC",
            "-metadir",
            str(tmp_path / "states"),
            "-config",
            f"{config}.cfg",
            f"{model}.tla",
        ],
        cwd=owner / "verification",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def expect_states(result: subprocess.CompletedProcess[str], expected: int) -> None:
    assert result.returncode == 0, result.stdout
    summary = f", {expected} distinct states found, 0 states left on queue."
    assert summary in result.stdout, result.stdout
