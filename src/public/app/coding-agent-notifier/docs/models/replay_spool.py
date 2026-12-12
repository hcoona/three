# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""Replay the two isolated worker schedules from a local xUnit TRX with TLC."""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

MODEL = Path(__file__).resolve().with_name("SpoolReplay.tla")
TLC = MODEL.parents[6] / "eng/scripts/tla.py"
METHOD = "StartupRecoverySettlesTheEventWhileAnotherWorkerIsSending"
FIELDS = ("Before", "Started", "Scanned", "Contended", "Released", "Finished")
AGES = ("0", "3600")
VIOLATION = 12


def _read(trx: Path) -> dict[str, list[str]]:
    traces = {}
    for test in ET.parse(trx).iterfind(".//{*}UnitTestResult"):  # noqa: S314
        name = test.get("testName", "")
        if METHOD not in name:
            continue
        rows = test.findall("./{*}Output/{*}StdOut")
        if test.get("outcome") != "Passed" or len(rows) != 1:
            message = "Failed or incomplete test result"
            raise ValueError(message)
        tokens = (rows[0].text or "").split()
        if len(tokens) != len(FIELDS) + 2 or tokens[0] != "SpoolTrace":
            message = "Missing or truncated trace"
            raise ValueError(message)
        age, samples = tokens[1], tokens[2:]
        if (
            age not in AGES
            or age in traces
            or f"ageSeconds: {age})" not in name
        ):
            message = "Ambiguous schedule"
            raise ValueError(message)
        if not all(
            re.fullmatch("(ready|working|absent|both)-[012]", s)
            for s in samples
        ):
            message = "Unknown observation"
            raise ValueError(message)
        traces[age] = samples
    if set(traces) != set(AGES):
        message = "Missing schedule"
        raise ValueError(message)
    return traces


def _check(
    age: str, samples: list[str], config: Path, *, age_only: bool, safety: bool
) -> str:
    assignments = "".join(
        f'CONSTANT {key} = "{value}"\n'
        for key, value in zip(FIELDS, samples, strict=True)
    )
    config.write_text(
        assignments
        + f"CONSTANT Aged = {str(age != '0').upper()}\n"
        + f"CONSTANT AgeOnly = {str(age_only).upper()}\n"
        + "SPECIFICATION Spec\nPROPERTY RefinesWorker\nINVARIANT Matches\n"
        + ("INVARIANT OneInFlight\n" if safety else ""),
        encoding="utf-8",
    )
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(TLC),
            "tlc",
            "--timeout-seconds",
            "30",
            "--",
            "-workers",
            "1",
            "-config",
            config.name,
            MODEL.name,
        ],
        cwd=config.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    log = result.stdout + result.stderr
    if result.returncode == 0 and "No error has been found" in log:
        return "matched"
    if result.returncode == VIOLATION:
        if "Invariant Matches is violated" in log:
            return "mismatch"
        if safety and "Invariant OneInFlight is violated" in log:
            return "concurrent sends"
    sys.stderr.write(log)
    message = "TLC did not finish the expected check"
    raise RuntimeError(message)


def main() -> int:
    """Distinguish divergent traces, safety violations and missing data."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trx", type=Path)
    parser.add_argument(
        "--age-only", action="store_true", help="Replay a pre-fix TRX"
    )
    args = parser.parse_args()
    try:
        traces = _read(args.trx)
    except (ET.ParseError, OSError, ValueError) as error:
        sys.stderr.write(f"Incomplete evidence: {error}\n")
        return 2
    failed = False
    with tempfile.TemporaryDirectory() as tmp:
        for module in (MODEL, MODEL.with_name("SpoolDelivery.tla")):
            shutil.copyfile(module, Path(tmp) / module.name)
        for age in AGES:
            config = Path(tmp) / "Replay.cfg"
            outcome = _check(
                age, traces[age], config, age_only=args.age_only, safety=False
            )
            if outcome == "matched":
                outcome = _check(
                    age,
                    traces[age],
                    config,
                    age_only=args.age_only,
                    safety=True,
                )
            sys.stdout.write(f"{age}s {' '.join(traces[age])} -> {outcome}\n")
            failed |= outcome != "matched"
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
