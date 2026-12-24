"""Attempt-local synthetic evidence for the Linux verification jobs."""

import hashlib
import json
import os
import re
from pathlib import Path
from subprocess import CompletedProcess

OWNER = Path(__file__).resolve().parents[2]
MODELS = {
    "AtomicOrganization": 1131108,
    "CausalStream": 721147,
    "WorkspaceCas": 103810,
    "EpochLifecycle": 40423,
    "OsScopeRefinement": 176609,
    "AgenshOrganization": 1562097,
    "AgenshOrganizationWorkspace": 1879579,
}
OBSERVED = ("normal", "before_cas", "after_cas", "competing_target", "stale_approval")
CONTROLS = {
    "false_settlement": "before_cas",
    "missing_expected_old": "normal",
    "early_publication": "normal",
    "mixed_checks": "normal",
    "wrong_checkout": "normal",
    "failed_then_passed": "stale_approval",
    "extra_check": "normal",
    "retained_review": "stale_approval",
    "lost_competing_ref": "competing_target",
    "replayed_update": "after_cas",
    "truncated": "before_cas",
    "mixed_run": "normal",
    "missing_guard": "before_cas",
}
RETRIES = ("before_cas_retry", "after_cas_retry")
EXTRA = {
    "final_guard_only": "after_cas",
    "wrong_guard": "before_cas",
    "wrong_target": "after_cas",
    "released_early": "after_cas",
    "lost_event": "before_cas",
    "premature_settlement": "before_cas_retry",
    "repeat_publication": "after_cas_retry",
    "lost_lock_before": "before_cas_retry",
    "lost_lock_after": "after_cas_retry",
    "wrong_blocked_lock": "after_cas_retry",
    "late_stop": "settling",
    "unfenced_stop": "settling",
    "uncancelled_stop": "settling",
    "early_verdict": "before_cas",
    "late_verdict": "after_cas",
    "wrong_attempt": "before_cas_retry",
}
INCOMPLETE = {
    "truncated": "Missing or unexpected end",
    "mixed_run": "Mixed run identities",
    "missing_guard": "Missing recovery guard observation",
    "final_guard_only": "Missing prepared recovery guard",
}
ORIGINAL = (*OBSERVED, *CONTROLS)
EXTENDED = (*RETRIES, "settling", *EXTRA)
SUMMARY = "Model checking completed. No error has been found."
WITNESS = "Error: Invariant NoCompleteWitness is violated."


def root(local: Path) -> Path:
    name = os.environ.get("LITEAGENSH_EVIDENCE")
    if not name:
        return local
    path = Path(name)
    if (
        not path.is_absolute()
        or path.resolve() != path
        or path.is_relative_to(OWNER.parents[1])
    ):
        raise ValueError("Supply a fresh absolute evidence path outside the checkout.")
    return path


def diagnostic(path: Path, result: CompletedProcess[str]) -> None:
    """Retain bounded model diagnostics, not the environment or full Java output."""
    rows = [f"TLC exit: {result.returncode}"]
    for line in result.stdout.splitlines():
        if line.startswith("Parsing file "):
            rows.append("Parsing " + Path(line).name)
        elif line.startswith(
            (
                "TLC2 Version ",
                "Checking temporal properties",
                "Checking 2 branches",
                "Finished checking temporal properties in ",
                "State ",
                "Progress(",
                "The depth of",
                "Finished in ",
            )
        ):
            rows.append(line[:256])
        elif line == SUMMARY or re.fullmatch(
            r"\d+ states generated, \d+ distinct states found, \d+ states left on queue\.",
            line,
        ):
            rows.append(line)
        elif line.startswith("Error: "):
            rows.append(
                line
                if re.fullmatch(
                    r"Error: (Invariant \w+ is violated|Deadlock reached|Temporal properties were violated)\.",
                    line,
                )
                else "TLC error: see test output"
            )
    with path.open("x") as stream:
        selected = rows if len(rows) <= 128 else [*rows[:95], "...", *rows[-32:]]
        print(*selected, sep="\n", file=stream)


def location(folder: Path, name: str) -> Path:
    if name in EXTENDED:
        folder = folder / "extensions"
    if name in CONTROLS or name in EXTRA:
        folder = folder / "controls"
    return folder / (name + ".ndjson")


def expected(name: str) -> str:
    if name in INCOMPLETE:
        return "incomplete"
    return "accepted" if name in (*OBSERVED, *RETRIES, "settling") else "rejected"


def report(folder: Path, results: dict[str, str]) -> None:
    with (folder / "verification-cases.json").open("x") as stream:
        json.dump(
            [{"id": k, "status": v} for k, v in results.items()], stream, indent=2
        )


def _hashes(folder: Path, files: list[Path]) -> dict:
    hashes = {}
    for path in files:
        if path.resolve() != path or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing or invalid evidence: {path.name}")
        hashes[str(path.relative_to(folder))] = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
    return hashes


def _check(folder: Path, cases: tuple[str, ...]) -> None:
    rows = json.loads((folder / "verification-cases.json").read_bytes())
    assert rows == [{"id": name, "status": "passed"} for name in cases], rows


def _seal(
    directory: Path,
    files: list[Path],
    *,
    publish: bool,
    captured: dict[str, str] | None = None,
) -> None:
    manifest = directory / "receipt.json"
    current = {
        "attempt": directory.parents[1].name
        if directory.parent.name == "models"
        else directory.parent.name,
        "files": _hashes(directory, files),
    }
    if captured is not None and current["files"] != captured:
        raise ValueError("Workspace evidence changed before sealing")
    if publish:
        with manifest.open("x") as stream:
            json.dump(current, stream, sort_keys=True)
    assert (
        manifest.resolve() == manifest and json.loads(manifest.read_bytes()) == current
    )


def verify_temporal(config: str, lines: list[str]) -> None:
    """Require the final scan, not an earlier partial check or one surviving branch."""
    # The atomic fairness refinement and bounded termination take separate
    # branches in the locked checker. Dropping either leaves the same states.
    split = config in {
        "EpochLifecycle",
        "AgenshOrganization",
        "AgenshOrganizationWorkspace",
    }
    label = "2 branches of " if split else ""
    total = MODELS[config] * (2 if split else 1)
    start = (
        f"Checking {label}temporal properties for the complete state space "
        f"with {total} total distinct states at ("
    )
    assert SUMMARY in lines
    scans = [
        line
        for line in lines[: lines.index(SUMMARY)]
        if "temporal properties" in line
        and line.startswith(("Checking ", "Finished checking "))
    ]
    assert (
        len(scans) >= 2
        and scans[-2].startswith(start)
        and scans[-1].startswith("Finished checking temporal properties in ")
    ), f"{config}: expected {start}... and its finish, got {scans[-2:]}"


def verify_model(folder: Path, config: str, *, publish: bool = False) -> None:
    _check(folder, (config,))
    output = folder / "model.stdout"
    lines = output.read_text().splitlines()
    assert lines[0] == "TLC exit: 0"
    assert "Parsing " + config.removesuffix("Workspace") + ".tla" in lines
    verify_temporal(config, lines)
    assert any(
        line.endswith(
            f", {MODELS[config]} distinct states found, 0 states left on queue."
        )
        for line in lines
    )
    _seal(folder, [output, folder / "verification-cases.json"], publish=publish)


def verify_traces(folder: Path, *, captured: dict[str, str] | None = None) -> None:
    calibration = folder / "observer-calibration.json"
    probe = json.loads(calibration.read_bytes())
    assert probe["old"] != probe["new"] == probe["observed"] and probe["events"] == [
        "mutation"
    ]
    files = [calibration]
    for group, names in ((folder, ORIGINAL), (folder / "extensions", EXTENDED)):
        _check(group, names)
        files.append(group / "verification-cases.json")
        for name in names:
            trace = location(folder, name)
            log = trace.with_suffix(".tlc.log")
            files.extend([trace, log])
            lines = log.read_text().splitlines()
            if name not in INCOMPLETE:
                assert "Parsing GuardedTrace.tla" in lines
                assert "Parsing WorkspaceTrace.tla" in lines
                assert "Parsing WorkspaceCas.tla" in lines
                assert "Parsing AtomicOrganization.tla" in lines
            if name in INCOMPLETE:
                assert lines == ["incomplete: " + INCOMPLETE[name]]
            elif expected(name) == "accepted":
                assert lines[0] == "TLC exit: 12" and WITNESS in lines
            else:
                assert lines[0] == "TLC exit: 0" and SUMMARY in lines
    _seal(folder, files, publish=captured is not None, captured=captured)
