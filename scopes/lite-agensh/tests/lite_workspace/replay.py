"""Project the Linux fast-forward fixture onto the original WorkspaceCas actions."""

import json
import re
from collections.abc import Callable
from pathlib import Path

from repo.scripts.trace_input import unique
from repo.tests.tlc import run_tlc

from .evidence import INCOMPLETE, OWNER, SUMMARY, WITNESS, diagnostic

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
    "recovery",
}


def _require(condition: bool, message: str) -> None:  # noqa: FBT001
    if not condition:
        raise ValueError(message)


def _records(raw: bytes) -> list[dict]:
    rows = [json.loads(line, object_pairs_hook=unique) for line in raw.splitlines()]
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
        pause = row.pop("pause", [])
        _require(isinstance(pause, list), "Invalid pause history")
        _require(set(row) == FIELDS, f"Invalid field set at row {seq}")
        _require(type(row["seq"]) is int and row["seq"] == seq, "Sequence gap")
        _require(row["run"] == run, "Mixed run identities")
        event = row["event"]
        _require((event == "init") == (seq == 1), "Missing or unexpected init")
        _require((event == "end") == (seq == len(rows)), "Missing or unexpected end")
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
            _require(writes is None and verifies is None, "Unexpected recovery audit")

        record = {k: row[k] for k in ("event", "status", "requested", "contains")}
        for key in (
            "target",
            "peer",
            "head",
            "review",
            "expected",
            "replacement",
        ):
            record[key] = oid(row[key])
        record["pause"] = pause
        for cut in pause:
            _require(type(cut.get("cancelled")) is bool, "Missing cancellation state")
            cut["target"] = oid(cut["target"])
        for key in ("reviewer", "decision"):
            _require(row[key] is None or isinstance(row[key], str), f"Invalid {key}")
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
        if event == "recover":
            record["recovery"] = _recovery(row["recovery"], oid)
        else:
            _require(not row["recovery"], "Misplaced recovery history")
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


def _recovery(calls: list[dict], oid: Callable[[object], int]) -> list[dict]:
    """Keep each public call and the acknowledgments within that call separate."""
    _require(len(calls) in (2, 4), "Missing finalize attempts")
    if len(calls) == 4:
        busy = calls[0]
        _require(
            all(isinstance(busy[field], str) for field in ("lockBefore", "lockAfter"))
            and isinstance(busy["log"][0]["lock"], str),
            "Missing competing lock observation",
        )
    for call in calls:
        reply = call["reply"]
        if call["code"] == "ok":
            _require(
                set(reply) == {"attemptId", "verdict", "targetOid"}
                and bool(re.fullmatch("[0-9a-f]{32}", reply["attemptId"])),
                "Unidentified final attempt",
            )
            reply["targetOid"] = oid(reply["targetOid"])
        else:
            _require(reply == {}, "Published on error")
            del call["reply"]
        for point in call["log"]:
            if point["kind"] == "mutation":
                continue
            point["target"] = oid(point["target"])
            if point["head"]:
                point["head"] = oid(point["head"])
        for snap in [call["row"], *(p["row"] for p in call["log"] if "row" in p)]:
            snap["head"] = oid(snap["head"])
            publication = snap["publication"]
            _require(
                isinstance(publication, dict) and "final_verdict" in publication,
                "Missing final publication observation",
            )
            if "final_oid" in publication:
                publication["final_oid"] = oid(publication["final_oid"])
            for note in snap["events"]:
                note["headOid"] = oid(note["headOid"])

    # The final verdict publication in the same invocation also prepares a
    # verify. It cannot supply the evidence missing from reconciliation.
    for call in calls[-3:-1]:
        _require(
            any(
                p["kind"] == "prepared" and p["row"]["status"] == "committing"
                for p in call["log"]
            ),
            "Missing prepared recovery guard",
        )
    return calls


def replay(raw: bytes, log: Path, work: Path) -> str:
    """Accept only the full witness, never a checker error or another invariant."""
    try:
        records = _records(raw)
    except (KeyError, ValueError, TypeError, IndexError) as error:
        # Keep the specific missing-evidence distinction for the controls.
        message = str(error)
        reason = message if message in INCOMPLETE.values() else "Malformed trace"
        log.write_text(f"incomplete: {reason}\n")
        return "incomplete"
    result = run_tlc(
        OWNER,
        work,
        "GuardedTrace",
        "WorkspaceTrace",
        replay=records,
        timeout=60,
    )
    diagnostic(log, result)
    if result.returncode == TLC_INVARIANT_VIOLATION and (
        WITNESS in result.stdout.splitlines()
    ):
        return "accepted"
    if result.returncode == 0 and (SUMMARY in result.stdout.splitlines()):
        return "rejected"
    raise AssertionError(f"{log.name}: incomplete TLC run\n{result.stdout[-2000:]}")
