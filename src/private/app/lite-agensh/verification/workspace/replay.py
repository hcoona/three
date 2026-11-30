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
ATOM = re.compile(r"[A-Za-z0-9_-]+")
FIELDS = {"seq", "run", "event", "target", "peer", "head", "review", "reviewer", "decision",
          "status", "requested", "contains", "expected", "replacement", "checks", "recoveryWrites"}


def encode(value: object) -> str:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str) and (value == "" or ATOM.fullmatch(value)):
        return json.dumps(value)
    if isinstance(value, list):
        return "<<" + ",\n".join(map(encode, value)) + ">>"
    if isinstance(value, dict):
        return "[" + ", ".join(f"{key} |-> {encode(val)}" for key, val in value.items()) + "]"
    raise ValueError(f"Invalid TLA data value {value!r}")


def read_records(trace: Path) -> list[dict]:
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    if len(rows) < 2 or rows[0]["event"] != "init" or rows[-1]["event"] != "end":
        raise ValueError("A complete trace needs both init and end")
    identities: dict[str, int] = {}

    def oid(value: object, *, optional: bool = False) -> int:
        if optional and value is None:
            return 0
        if not isinstance(value, str) or not OID.fullmatch(value):
            raise ValueError("Invalid Git object ID")
        return identities.setdefault(value, len(identities) + 1)

    run = rows[0]["run"]
    if not isinstance(run, str) or not ATOM.fullmatch(run):
        raise ValueError("Missing run identity")
    records = []
    for seq, row in enumerate(rows, 1):
        if set(row) != FIELDS or type(row["seq"]) is not int or row["seq"] != seq or row["run"] != run:
            raise ValueError(f"Invalid schema, sequence or run identity in row {seq}")
        if (row["event"] == "end") != (seq == len(rows)) or (row["event"] == "init") != (seq == 1):
            raise ValueError("Unexpected trace delimiter")
        if any(type(row[k]) is not bool for k in ("contains", "requested")):
            raise ValueError("Invalid observed flag")
        writes = row["recoveryWrites"]
        if (row["event"] == "recover" and (type(writes) is not int or writes < 0)) or (
            row["event"] != "recover" and writes is not None
        ):
            raise ValueError("Invalid recovery write count")
        record = {"event": row["event"], "target": oid(row["target"]), "peer": oid(row["peer"])}
        for key in ("head", "review", "expected", "replacement"):
            record[key] = oid(row[key], optional=True)
        for key in ("reviewer", "decision"):
            record[key] = "" if row[key] is None else row[key]
        for key in ("status", "requested", "contains"):
            record[key] = row[key]
        record["recoveryWrites"] = -1 if writes is None else writes
        checks = []
        for check in row["checks"]:
            if set(check) != {"stage", "oid", "attempt", "status", "exit"} or not (
                isinstance(check["attempt"], str) and re.fullmatch("[0-9a-f]{32}", check["attempt"])
            ):
                raise ValueError("Invalid verification attempt")
            code = check["exit"]
            if code is not None and type(code) is not int:
                raise ValueError("Invalid check exit code")
            checks.append({**check, "oid": oid(check["oid"]), "exit": -1 if code is None else code})
        record["checks"] = checks
        records.append(record)
    return records


def replay(trace: Path, log: Path) -> str:
    """Return accepted, rejected or incomplete; only a full TLC witness is accepted."""
    try:
        records = encode(read_records(trace))
        with tempfile.TemporaryDirectory(prefix="workspace-replay-") as tmp:
            work = Path(tmp)
            for name in ("WorkspaceTrace", "WorkspaceCas", "AtomicOrganization"):
                shutil.copyfile(SPECS / (name + ".tla"), work / (name + ".tla"))
            module = work / "Replay.tla"
            config = work / "Replay.cfg"
            shutil.copyfile(HERE / "WorkspaceTrace.cfg", config)
            module.write_text("---- MODULE Replay ----\nEXTENDS WorkspaceTrace\nRecordedRows == "
                              + records + "\n====\n")
            result = subprocess.run(
                [sys.executable, TLC, "tlc", "-deadlock", "-workers", "1", "-config",
                 config, module], cwd=work, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60, check=False,
            )
    except (KeyError, ValueError, TypeError, OSError, subprocess.TimeoutExpired) as error:
        log.write_text(str(error) + "\n")
        return "incomplete"
    log.write_text(result.stdout)
    if result.returncode == 12 and "Invariant NoCompleteWitness is violated." in result.stdout:
        return "accepted"
    if result.returncode == 0 and "Model checking completed. No error has been found." in result.stdout:
        return "rejected"
    return "incomplete"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    log = args.trace.with_suffix(".tlc.log")
    outcome = replay(args.trace, log)
    print(f"{args.trace.name}: {outcome} ({log})")
    sys.exit(0 if outcome == "accepted" else 1)


if __name__ == "__main__":
    main()
