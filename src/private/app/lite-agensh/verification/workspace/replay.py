# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check a finite workspace NDJSON trace with the repository's locked TLC."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPECS = HERE.parent.parent / "specs"
TLC = HERE.parents[5] / "eng" / "scripts" / "tla.py"
OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
TLC_INVARIANT_VIOLATION = 12
ATOM = re.compile(r"[A-Za-z0-9_-]+")
FIELDS = {
    "seq",
    "run",
    "event",
    "target",
    "peer",
    "head",
    "review",
    "reviewer",
    "decision",
    "status",
    "requested",
    "contains",
    "expected",
    "replacement",
    "checks",
    "recoveryWrites",
    "recoveryVerifies",
}


def _encode(value: object) -> str:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str) and (value == "" or ATOM.fullmatch(value)):
        return json.dumps(value)
    if isinstance(value, list):
        return "<<" + ",\n".join(map(_encode, value)) + ">>"
    if isinstance(value, dict):
        return (
            "["
            + ", ".join(
                f"{key} |-> {_encode(val)}" for key, val in value.items()
            )
            + "]"
        )
    msg = f"Invalid TLA data value {value!r}"
    raise ValueError(msg)


def _require(condition: bool, message: str) -> None:  # noqa: FBT001
    if not condition:
        raise ValueError(message)


def _records(trace: Path) -> list[dict]:
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    _require(bool(rows), "Empty trace")
    run = rows[0]["run"]
    _require(isinstance(run, str) and bool(ATOM.fullmatch(run)), "Invalid run")
    # These fixtures first observe OIDs in WorkspaceCas allocation order.
    # For divergent, concurrent or partially observed histories, see #2078.
    identities: dict[str, int] = {}

    def oid(value: object) -> int:
        if value is None:
            return 0
        if not isinstance(value, str) or not OID.fullmatch(value):
            message = "Invalid Git OID"
            raise ValueError(message)
        return identities.setdefault(value, len(identities) + 1)

    records = []
    for seq, row in enumerate(rows, 1):
        _require(set(row) == FIELDS, f"Invalid field set at row {seq}")
        _require(type(row["seq"]) is int and row["seq"] == seq, "Sequence gap")
        _require(row["run"] == run, "Mixed run identities")
        event = row["event"]
        _require((event == "init") == (seq == 1), "Missing or unexpected init")
        _require(
            (event == "end") == (seq == len(rows)), "Missing or unexpected end"
        )
        _require(
            isinstance(event, str) and isinstance(row["status"], str),
            "Invalid event or status",
        )
        _require(
            all(type(row[k]) is bool for k in ("requested", "contains")),
            "Invalid observed flag",
        )
        _require(
            row["target"] is not None and row["peer"] is not None,
            "Missing ref OID",
        )
        writes = row["recoveryWrites"]
        verifies = row["recoveryVerifies"]
        if event == "recover":
            _require(
                type(writes) is int and writes >= 0,
                "Invalid recovery write count",
            )
            _require(
                type(verifies) is int and verifies > 0,
                "Missing recovery guard observation",
            )
        else:
            _require(
                writes is None and verifies is None, "Unexpected recovery audit"
            )

        record = {
            k: row[k] for k in ("event", "status", "requested", "contains")
        }
        for key in (
            "target",
            "peer",
            "head",
            "review",
            "expected",
            "replacement",
        ):
            record[key] = oid(row[key])
        for key in ("reviewer", "decision"):
            _require(
                row[key] is None or isinstance(row[key], str), f"Invalid {key}"
            )
            record[key] = "" if row[key] is None else row[key]
        record["recoveryWrites"] = -1 if writes is None else writes
        record["recoveryVerifies"] = -1 if verifies is None else verifies
        _require(isinstance(row["checks"], list), "Invalid check list")
        record["checks"] = []
        for check in row["checks"]:
            _validate_check(check)
            record["checks"].append(
                {
                    **check,
                    "oid": oid(check["oid"]),
                    "checkout": oid(check["checkout"]),
                    "exit": -1 if check["exit"] is None else check["exit"],
                }
            )
        records.append(record)
    return records


def _validate_check(check: dict) -> None:
    _require(
        set(check) == {"stage", "oid", "attempt", "status", "exit", "checkout"},
        "Invalid check fields",
    )
    _require(
        isinstance(check["stage"], str) and isinstance(check["status"], str),
        "Invalid check status",
    )
    _require(check["oid"] is not None, "Missing check OID")
    _require(
        isinstance(check["attempt"], str)
        and bool(re.fullmatch("[0-9a-f]{32}", check["attempt"])),
        "Invalid attempt ID",
    )
    _require(
        check["exit"] is None or type(check["exit"]) is int,
        "Invalid check exit code",
    )


def replay(trace: Path, log: Path) -> str:
    """Classify a finite trace using TLC and save the checker output."""
    try:
        records = _encode(_records(trace))
        with tempfile.TemporaryDirectory(prefix="workspace-replay-") as tmp:
            work = Path(tmp)
            for name in (
                "WorkspaceTrace",
                "WorkspaceCas",
                "AtomicOrganization",
            ):
                shutil.copyfile(SPECS / (name + ".tla"), work / (name + ".tla"))
            module = work / "Replay.tla"
            config = work / "Replay.cfg"
            shutil.copyfile(HERE / "WorkspaceTrace.cfg", config)
            module.write_text(
                "---- MODULE Replay ----\nEXTENDS WorkspaceTrace\n"
                "RecordedRows == " + records + "\n====\n"
            )
            result = subprocess.run(  # noqa: S603 (locked local checker)
                [
                    sys.executable,
                    TLC,
                    "tlc",
                    "--timeout-seconds",
                    "60",
                    "-deadlock",
                    "-workers",
                    "1",
                    "-config",
                    config,
                    module,
                ],
                cwd=work,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
    except (
        KeyError,
        ValueError,
        TypeError,
        OSError,
    ) as error:
        log.write_text(str(error) + "\n")
        return "incomplete"
    log.write_text(result.stdout)
    if (
        result.returncode == TLC_INVARIANT_VIOLATION
        and "Invariant NoCompleteWitness is violated." in result.stdout
    ):
        return "accepted"
    if (
        result.returncode == 0
        and "Model checking completed. No error has been found."
        in result.stdout
    ):
        return "rejected"
    return "incomplete"


def main() -> None:
    """Replay one NDJSON file and print its classification."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    log = args.trace.with_suffix(".tlc.log")
    outcome = replay(args.trace, log)
    sys.stdout.write(f"{args.trace.name}: {outcome} ({log})\n")
    sys.exit(0 if outcome == "accepted" else 1)


if __name__ == "__main__":
    main()
