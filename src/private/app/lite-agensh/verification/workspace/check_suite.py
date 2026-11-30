"""Replay the five observed cases and controls derived from those same bytes."""

import argparse
import json
import sys
from pathlib import Path

from capture import CASES
from replay import replay


def _change(name: str, rows: list[dict]) -> None:
    if name == "truncated":
        rows.pop()
        return
    if name == "mixed_run":
        rows[-1]["run"] = "other"
        return
    if name == "mixed_checks":
        for row in rows:
            for check in row["checks"]:
                if check["stage"] == "integration":
                    check["attempt"] = "0" * 32
        return
    _change_observations(name, rows)


def _change_observations(name: str, rows: list[dict]) -> None:
    for row in rows:
        event = row["event"]
        if name == "false_settlement" and event in {"recover", "end"}:
            row["status"] = "integrated"
        if name == "missing_expected_old" and event in {
            "prepared",
            "precommit",
            "cas",
        }:
            row["expected"] = None
        if name == "early_publication" and event == "precommit":
            row["target"] = row["replacement"]
            row["contains"] = True
        if name == "retained_review" and event in {
            "replace_head",
            "prepared",
            "rejected",
            "end",
        }:
            # Carry the old head's active review into the new proposal revision.
            old = next(
                record for record in rows if record["event"] == "approve"
            )
            for field in ("review", "reviewer", "decision"):
                row[field] = old[field]
        if name == "lost_competing_ref" and event in {"rejected", "end"}:
            row["target"] = row["head"]
            row["contains"] = True
        if name == "replayed_update" and event == "recover":
            row["recoveryWrites"] = 1


def main() -> None:
    """Run the suite against independently captured NDJSON files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory
    inputs = [(directory / (case + ".ndjson"), "accepted") for case in CASES]
    controls = directory / "controls"
    controls.mkdir(exist_ok=True)
    for name, source, expected in (
        ("false_settlement", "before_cas", "rejected"),
        ("missing_expected_old", "normal", "rejected"),
        ("early_publication", "normal", "rejected"),
        ("mixed_checks", "normal", "rejected"),
        ("retained_review", "stale_approval", "rejected"),
        ("lost_competing_ref", "competing_target", "rejected"),
        ("replayed_update", "after_cas", "rejected"),
        ("truncated", "before_cas", "incomplete"),
        ("mixed_run", "normal", "incomplete"),
    ):
        original = (directory / (source + ".ndjson")).read_text()
        rows = [json.loads(line) for line in original.splitlines()]
        _change(name, rows)
        trace = controls / (name + ".ndjson")
        trace.write_text("".join(json.dumps(row) + "\n" for row in rows))
        inputs.append((trace, expected))
    failures = []
    for trace, expected in inputs:
        log = trace.with_suffix(".tlc.log")
        actual = replay(trace, log)
        sys.stdout.write(f"{trace.stem}: {actual}\n")
        if actual != expected:
            failures.append(
                f"{trace.name}: expected {expected}, got {actual} ({log})"
            )
    if failures:
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
