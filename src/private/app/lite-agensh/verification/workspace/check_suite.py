# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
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
    if name in {
        "mixed_checks",
        "wrong_checkout",
        "failed_then_passed",
        "extra_check",
    }:
        for row in rows:
            _change_checks(name, row, rows[0]["target"])
        return
    if name == "missing_guard":
        next(row for row in rows if row["event"] == "recover")[
            "recoveryVerifies"
        ] = 0
        return
    _change_observations(name, rows)


def _change_checks(name: str, row: dict, base: str) -> None:
    if name == "extra_check" and row["event"] in {"settle", "end"}:
        row["checks"].append(row["checks"][-1].copy())
    for check in row["checks"]:
        if name == "mixed_checks" and check["stage"] == "integration":
            check["attempt"] = "0" * 32
        if name == "wrong_checkout" and check["status"] == "Passed":
            check["checkout"] = base
        if name == "failed_then_passed" and row["event"] == "replace_head":
            check.update(status="Failed", exit=1)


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
        ("wrong_checkout", "normal", "rejected"),
        ("failed_then_passed", "stale_approval", "rejected"),
        ("extra_check", "normal", "rejected"),
        ("retained_review", "stale_approval", "rejected"),
        ("lost_competing_ref", "competing_target", "rejected"),
        ("replayed_update", "after_cas", "rejected"),
        ("truncated", "before_cas", "incomplete"),
        ("mixed_run", "normal", "incomplete"),
        ("missing_guard", "before_cas", "incomplete"),
    ):
        original = (directory / (source + ".ndjson")).read_text()
        rows = [json.loads(line) for line in original.splitlines()]
        _change(name, rows)
        trace = controls / (name + ".ndjson")
        trace.write_text("".join(json.dumps(row) + "\n" for row in rows))
        inputs.append((trace, expected))
    failures = []
    results = []
    for trace, expected in inputs:
        log = trace.with_suffix(".tlc.log")
        actual = replay(trace, log)
        sys.stdout.write(f"{trace.stem}: {actual}\n")
        results.append(
            {
                "id": trace.stem,
                "status": "passed" if actual == expected else "failed",
            },
        )
        if actual != expected:
            failures.append(
                f"{trace.name}: expected {expected}, got {actual} ({log})"
            )
    (directory / "verification-cases.json").write_text(
        json.dumps(results, indent=2) + "\n",
    )
    if failures:
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
