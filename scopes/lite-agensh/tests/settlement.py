"""Only bounded, case-specific observations may leave the controlled test directory."""

import json
from pathlib import Path

from repo.scripts.trace_input import unique

DEADLINE = "DeadlineStopsTheTreeAndTheAttempt"
DEFAULT = "ParentExitAloneCannotAdmitTheNextCommand"
ISOLATED = "ExplicitIsolationSettlesBeforeTheNextCommand"
PIPES = "OutputOwnershipIsIndependentOfTheChildLease"
METHODS = (DEADLINE, DEFAULT, ISOLATED, PIPES)


def command(row: object) -> bool:
    if not isinstance(row, dict) or row.keys() != {"status", "exit"}:
        return False
    code = row["exit"]
    return row["status"] in (
        "Passed",
        "Failed",
        "TimedOut",
        "LaunchFailed",
        "Running",
    ) and (code is None or (type(code) is int and -(2**31) <= code < 2**31))


def valid(data: object, method: str) -> bool:
    if not isinstance(data, dict) or data.get("method") != method:
        return False
    if method == PIPES:
        modes = ("default", "isolated", "connected")
        return data.keys() == {"method", *modes} and all(
            isinstance(data[m], list)
            and len(data[m]) == 2
            and all(type(flag) is bool for flag in data[m])
            for m in modes
        )
    flags = ("ready", "released", "continued")
    return (
        data.keys() == {"method", "scope", "verdict", "commands", *flags}
        and all(type(data[k]) is bool for k in flags)
        and data["scope"] in ("Active", "Ambiguous", "Stopped", None)
        and data["verdict"] in ("Passed", "Failed")
        and isinstance(data["commands"], list)
        and len(data["commands"]) <= 3
        and all(command(row) for row in data["commands"])
    )


def read(folder: Path, method: str) -> dict | None:
    path = folder / (method + ".json")
    try:
        if path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1:
            return None
        with path.open("rb") as stream:
            body = stream.read(1025)
        if len(body) <= 1024:
            value = json.loads(body.decode("utf-8"), object_pairs_hook=unique)
            if valid(value, method):
                return value
    except OSError, ValueError, RecursionError:
        pass
    return None


def matches(data: dict) -> bool:
    """The default pipe sample is diagnostic, not the finalizer's success rule."""
    if data["method"] == PIPES:
        return all(data["isolated"]) and not any(data["connected"])
    expired = data["method"] == DEADLINE
    commands = (
        [{"status": "TimedOut", "exit": None}]
        if expired
        else [{"status": "Passed", "exit": 0}] * 2
    )
    return (
        data["ready"]
        and data["released"]
        and data["continued"] != expired
        and data["scope"] == "Stopped"
        and data["commands"] == commands
        and data["verdict"] == ("Failed" if expired else "Passed")
    )
