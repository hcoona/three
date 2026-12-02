# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Replay retained release job artifacts against both release models."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from projection import IncompleteEvidence, project

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
MODELS = ROOT / "src/private/app/workflow-delivery/docs/design/models"
PROJECT = (
    ROOT / "tests/private/app/workflow-delivery/WorkflowDelivery.Tests.csproj"
)
TLC_INVARIANT_VIOLATION = 12
COMPOSITION = "CompositionTrace"
COMPONENT = "SinglePortTrace"
POSITIVE = ("normal", "refresh", "loss", "recovery")
CONTROLS = {
    "foreign-binding": "rejected",
    "impossible-order": "rejected",
    "recreate-container": "rejected",
    "missing-evidence": "incomplete",
    "truncated-evidence": "incomplete",
}


def _save(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n")


def _encode(value: object) -> str:
    """Encode only the finite data types used by the test-side matchers."""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9-]*", value):
        return json.dumps(value)
    if isinstance(value, list):
        return "<<" + ", ".join(map(_encode, value)) + ">>"
    if isinstance(value, dict) and all(
        isinstance(k, str) and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9]*", k)
        for k in value
    ):
        return (
            "["
            + ", ".join(f"{k} |-> {_encode(v)}" for k, v in value.items())
            + "]"
        )
    msg = f"Unsupported TLC trace value {value!r}"
    raise ValueError(msg)


def _check_model(directory: Path, wrapper: str, frames: list[dict]) -> str:
    directory.mkdir()
    _save(directory / "frames.json", frames)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for name in (
            "OfficialAnchorComposition",
            "ReleaseComponentProtocol",
            "DeliveryPortAlgebra",
        ):
            shutil.copyfile(MODELS / (name + ".tla"), work / (name + ".tla"))
        shutil.copyfile(MODELS / (wrapper + ".tla"), work / (wrapper + ".tla"))
        shutil.copyfile(MODELS / (wrapper + ".cfg"), work / "ObservedTrace.cfg")
        (work / "ObservedTrace.tla").write_text(
            f"---- MODULE ObservedTrace ----\nEXTENDS {wrapper}\n"
            f"RecordedFrames == {_encode(frames)}\n====\n"
        )
        result = subprocess.run(  # noqa: S603 (locked local checker)
            [
                sys.executable,
                str(ROOT / "eng/scripts/tla.py"),
                "tlc",
                "--timeout-seconds",
                "180",
                "-deadlock",
                "-workers",
                "1",
                "-config",
                "ObservedTrace.cfg",
                "ObservedTrace.tla",
            ],
            cwd=work,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
    (directory / "tlc.log").write_text(result.stdout)
    lines = result.stdout.splitlines()
    if (
        result.returncode == TLC_INVARIANT_VIOLATION
        and "Error: Invariant Unreached is violated." in lines
    ):
        return "accepted"
    if (
        result.returncode == 0
        and "Model checking completed. No error has been found." in lines
    ):
        return "rejected"
    msg = f"TLC failed ({result.returncode}), see {directory / 'tlc.log'}"
    raise RuntimeError(msg)


def _check_case(case: Path, directory: Path, *, recovery: bool = False) -> dict:
    directory.mkdir(parents=True)
    composed = []
    components = []
    identity = None
    try:
        for index, run in enumerate(
            ("first", "second") if recovery else ("first",), start=1
        ):
            frames, primary, current_identity = project(case / run, index)
            if index > 1:
                composed.append(
                    {
                        "phase": "recover",
                        "run": index,
                        "bound": current_identity == identity,
                    }
                )
            composed.extend(frames)
            components.append((run, primary))
            identity = current_identity
    except IncompleteEvidence as error:
        return {"classification": "incomplete", "reason": str(error)}

    composition = _check_model(directory / "composition", COMPOSITION, composed)
    primary_results = {
        run: _check_model(directory / f"primary-{run}", COMPONENT, primary)
        for run, primary in components
    }
    classification = (
        "accepted"
        if all(
            result == "accepted"
            for result in (composition, *primary_results.values())
        )
        else "rejected"
    )
    return {
        "classification": classification,
        "composition": composition,
        "primary": primary_results,
    }


def _change_capture(name: str, run: Path, capture: Path) -> None:
    if name == "missing-evidence":
        (run / "anchor-final.json").unlink()
    elif name == "truncated-evidence":
        file = run / "primary-final.json"
        file.write_bytes(file.read_bytes()[:30])
    elif name == "foreign-binding":
        file = run / "primary-publication.json"
        receipt = json.loads(file.read_text())
        receipt["subject"]["unit"] = "other-product"
        _save(file, receipt)
    elif name == "recreate-container":
        # Use a real post-gate observation of a present container missing its
        # asset. Update every transferred copy of the receipt.
        file = run / "anchor-publication.json"
        receipt = json.loads(file.read_text())
        reference = capture / "recovery/second/anchor-publication.json"
        receipt["before"] = json.loads(reference.read_text())["before"]
        _save(file, receipt)
        shutil.copyfile(file, run / "verify-receipts" / file.name)
        outcome_file = run / "outcome.json"
        outcome = json.loads(outcome_file.read_text())
        outcome["anchorPublication"] = receipt
        _save(outcome_file, outcome)
    elif name == "impossible-order":
        file = run / "boundaries.json"
        rows = json.loads(file.read_text())
        publish = next(
            i for i, row in enumerate(rows) if row["job"] == "publish"
        )
        gate = next(
            i for i, row in enumerate(rows) if row["job"] == "anchor-gate"
        )
        rows[publish], rows[gate] = rows[gate], rows[publish]
        _save(file, rows)


def main() -> None:
    """Capture each case and require its expected replay classification."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    evidence = args.evidence.resolve()
    evidence.mkdir(exist_ok=True, parents=True)
    capture = evidence / "capture"
    with (evidence / "capture.log").open("w") as log:
        subprocess.run(  # noqa: S603 (repository test project)
            [  # noqa: S607 (locked SDK on PATH)
                "dotnet",
                "test",
                "--project",
                str(PROJECT),
                "-p:RestoreLockedMode=true",
                "--filter",
                "FullyQualifiedName~CaptureOfficialChromeAnchorJobEnvelopes",
                "--minimum-expected-tests",
                "1",
                "--results-directory",
                str(evidence / "test-results"),
            ],
            cwd=ROOT,
            env={
                **os.environ,
                "WORKFLOW_DELIVERY_RELEASE_CAPTURE_ROOT": str(capture),
            },
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    results = {}
    for name in POSITIVE:
        results[name] = _check_case(
            capture / name,
            evidence / "checks" / name,
            recovery=name == "recovery",
        )
    for name in CONTROLS:
        case = evidence / "controls" / name
        shutil.copytree(capture / "normal" / "first", case / "first")
        _change_capture(name, case / "first", capture)
        results[name] = _check_case(case, evidence / "checks" / name)
    _save(evidence / "replay-summary.json", results)
    cases = []
    for name, result in results.items():
        expected = CONTROLS.get(name, "accepted")
        passed = result["classification"] == expected
        if expected == "rejected":
            passed = passed and result.get("composition") == "rejected"
        cases.append({"id": name, "status": "passed" if passed else "failed"})
    _save(evidence / "verification-cases.json", cases)
    if any(row["status"] != "passed" for row in cases):
        msg = f"Unexpected classification in {evidence / 'replay-summary.json'}"
        raise SystemExit(msg)


if __name__ == "__main__":
    main()
