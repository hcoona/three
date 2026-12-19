"""Project a bounded excerpt, never a native log, stack, environment or snapshot."""

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .ci import Verdict

LIMIT = 20
WIDTH = 512
COLOR = re.compile(r"\x1b\[[0-9;:]*m")
SENSITIVE = re.compile(
    r"(?i)authorization|bearer\b|password|passwd|secret|credential|cookie|"
    r"private[ _-]?key|api[ _-]?key|token|://|@|"
    r"\b(?:gh[pousr]_|github_pat_|AKIA|eyJ|sk-)[\w-]+|[a-z0-9_+/=-]{40,}"
)


def describe(owner: Path, file: str, messages: object) -> dict:
    """PLATFORM-007. Summarize the first useful error, never the raw trace."""
    if not isinstance(messages, list):
        return {"detail": "unavailable"}
    withheld = False
    for message in messages:
        if not isinstance(message, str) or not message.strip():
            continue
        # A complete first line is needed for screening, even if we return
        # much less. Never cut in the middle of a potential secret first.
        if len(message) > 65536:
            withheld = True
            continue
        lines = COLOR.sub("", message).strip().splitlines()
        if not lines:
            continue
        first = lines[0].strip()
        if not first or first.startswith("at "):
            continue
        first = first.replace(str(owner) + "/", "<member>/").replace(
            str(owner), "<member>"
        )
        if (
            SENSITIVE.search(first)
            or first.startswith(("::", "##"))
            or any(unicodedata.category(c).startswith("C") for c in first)
            or re.search(r"(?<!\w)(?<!<member>)(?:/|[A-Za-z]:[\\/]|\\\\|~/)", first)
        ):
            withheld = True
            continue
        detail: dict = {
            "detail": "shortened" if len(first) > WIDTH else "summary",
            "message": first[:WIDTH],
        }
        target = re.escape(str(owner / "tests" / file))
        frame = re.compile(
            r"\s*at (?:async )?(?:.* \()?(?:file://)?"
            + target
            + r":([1-9]\d{0,8}):([1-9]\d{0,8})\)?"
        )
        for line in lines[1:]:
            if match := frame.fullmatch(line):
                detail.update(line=int(match[1]), column=int(match[2]))
                break
        return detail
    return {"detail": "withheld" if withheld else "unavailable"}


def record(verdict: Verdict, label: str, kind: str, item: str, detail: dict) -> None:
    # Full identities already exist in failures. Never let the excerpt
    # budget truncate a failure, a selection or the coverage comparison.
    bucket = verdict.node_diagnostics.setdefault(label, {"items": [], "omitted": 0})
    row: dict = {"kind": kind, **detail}
    if len(item) > WIDTH:
        row["identityHash"] = hashlib.sha256(item.encode()).hexdigest()
    elif item:
        row["item"] = item
    if row in bucket["items"]:
        return
    if len(bucket["items"]) >= LIMIT:
        bucket["omitted"] += 1
        return
    bucket["items"].append(row)
    print("Node diagnostic:", json.dumps([label, row]), flush=True)
