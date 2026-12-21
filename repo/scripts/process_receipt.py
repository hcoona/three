"""Validate same-order, single-process output receipts for native adapters."""

import hashlib
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .ci import Verdict


def receive(
    verdict: Verdict,
    label: str,
    record: dict,
    reply: bytes,
    output: bytes | None,
    *,
    operation: str,
    required: bool,
    path: str,
    command: list[str] | None = None,
) -> None:
    """Match the actual response and bytes used for projection, even on a failed command."""
    if not record["order"].get("tool") or not record["order"].get("assemblyHash"):
        raise ValueError("No selected tool for native execution.")
    # A duplicate anywhere blocks admission. Mark the specific ambiguous
    # field instead of abandoning a separately attributable receipt.
    ambiguous = object()
    duplicate = False

    def fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
        nonlocal duplicate
        result = {}
        for name, value in pairs:
            if name in result:
                duplicate = True
                value = ambiguous
            result[name] = value
        return result

    try:
        document = json.loads(reply.decode("utf-8"), object_pairs_hook=fields)
    except RecursionError as exc:
        raise ValueError("Invalid nested native response.") from exc
    # Establish the subject before using even a failure. An outer
    # envelope error must neither discard its exit nor hide a conflict
    # between the receipt and the bytes actually supplied.
    key = operation + "Execution"
    receipt = document.get(key) if isinstance(document, dict) else None
    if (
        not isinstance(receipt, dict)
        or any(value is ambiguous for value in receipt.values())
        or receipt.get("order") != record["order"]
    ):
        raise ValueError("Missing or foreign execution receipt.")
    observed = receipt.get("command")
    if command is not None and isinstance(observed, list) and observed != command:
        record["rejectedOutput"] = True
        raise ValueError("Different native invocation.")
    code = receipt.get("nativeExit")
    if type(code) is int:
        verdict.exit(label, code)
    if "receipt" in record:
        record["admitted"] = False
        raise ValueError("Repeated native receipt.")
    status = document.get("status")
    diagnostics = document.get("diagnostics")
    if status in ("failed", "incomplete", "ok"):
        record["status"] = status
    facts: dict = {}
    if type(code) is int:
        facts["nativeExit"] = code
    if type(receipt.get("drained")) is bool:
        facts["drained"] = receipt["drained"]
    if (
        isinstance(digest := receipt.get("outputHash"), str)
        and len(digest) == 64
        and all(c in "0123456789abcdef" for c in digest)
    ):
        facts["outputHash"] = digest
    record["receipt"] = facts
    # An unusable seal leaves the same diagnostic evidence as a lost
    # answer. Only an attributable mismatch excludes the output itself.
    if (
        output is not None
        and "outputHash" in facts
        and facts["outputHash"] != hashlib.sha256(output).hexdigest()
    ):
        record["rejectedOutput"] = True
        raise ValueError("Different native output bytes.")
    expected = {"order", "nativeExit", "drained"}
    if command is not None:
        # An absent invocation cannot hide a positive output conflict.
        if observed != command:
            raise ValueError("Unconfirmed native invocation.")
        expected.add("command")
        facts["command"] = command
    if required:
        expected.add("outputHash")
    if (
        duplicate
        or document.keys() != {key, "status", "diagnostics"}
        or not isinstance(diagnostics, list)
        or receipt.keys() != expected
        or type(code) is not int
        or not 0 <= code < 128
        or receipt["drained"] is not True
        or (output is not None) != required
        or ("outputHash" in facts) != required
        or type(record.get("exit")) is not int
        or record["exit"] != int(bool(code))
        or status != ("failed" if code else "ok")
        or len(diagnostics) != int(bool(code))
        or not all(
            isinstance(d, dict)
            and d.get("code") == operation + "-failed"
            and d.get("path") == path
            and isinstance(d.get("message"), str)
            for d in diagnostics
        )
    ):
        raise ValueError("Incomplete command or changed native output.")
    record["admitted"] = True
    verdict.ledger.admit(label, record)
