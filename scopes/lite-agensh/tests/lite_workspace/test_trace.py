"""LA-REQ-011: exercise the real cross-store protocol on a disposable Linux host."""

import hashlib
import json
import subprocess
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from .capture import Run
from .evidence import (
    CONTROLS,
    EXTENDED,
    EXTRA,
    INCOMPLETE,
    ORIGINAL,
    OWNER,
    RETRIES,
    expected,
    location,
    report,
    root,
    verify_traces,
)
from .replay import replay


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
        next(row for row in rows if row["event"] == "recover")["recoveryVerifies"] = 0
        return
    if name in {"late_stop", "unfenced_stop", "uncancelled_stop"}:
        stopped = next(row for row in rows if row["event"] == "precommit")["pause"][1]
        if name == "late_stop":
            stopped["phase"] = "Open"
        elif name == "unfenced_stop":
            stopped["fenced"] = False
        else:
            stopped["cancelled"] = False
        return
    if name in EXTRA:
        calls = next(row for row in rows if row["event"] == "recover")["recovery"]
        guard = calls[-2]["log"]
        if name == "final_guard_only":
            # Leave the verdict verify in place, as in #2586.
            assert guard[0]["kind"] == "prepared"
            assert guard[0]["row"]["status"] == "committing"
            del guard[0]
        elif name == "wrong_guard":
            guard[3]["tx"] += 1
        elif name == "wrong_target":
            guard[0]["target"] = rows[0]["target"]
        elif name == "released_early":
            guard[3]["row"] = guard[0]["row"]
        elif name == "lost_event":
            guard[3]["row"]["events"].pop()
        elif name == "premature_settlement":
            calls[1]["row"] = calls[-1]["row"]
        elif name == "repeat_publication":
            calls[-1]["reply"]["attemptId"] = "0" * 32
        elif name in {"lost_lock_before", "lost_lock_after"}:
            calls[0]["lockAfter"] = ""
        elif name == "wrong_blocked_lock":
            calls[0]["log"][0]["lock"] = "other"
        elif name == "early_verdict":
            guard[-2]["row"]["publication"] = guard[-1]["row"]["publication"]
        elif name == "late_verdict":
            guard[-1]["row"]["publication"] = guard[-2]["row"]["publication"]
        elif name == "wrong_attempt":
            guard[-1]["row"]["publication"]["final_attempt"] = "0" * 32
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
            old = next(record for record in rows if record["event"] == "approve")
            for key in ("review", "reviewer", "decision"):
                row[key] = old[key]
        if name == "lost_competing_ref" and event in {"rejected", "end"}:
            row["target"] = row["head"]
            row["contains"] = True
        if name == "replayed_update" and event == "recover":
            row["recoveryWrites"] = 1


@dataclass
class Suite:
    driver: Path
    folder: Path
    results: dict[str, str] = field(default_factory=dict)
    originals: dict[str, bytes | None] = field(default_factory=dict)
    hashes: dict[str, str] = field(default_factory=dict)

    def remember(self, path: Path, data: bytes) -> None:
        key = str(path.relative_to(self.folder))
        assert key not in self.hashes
        self.hashes[key] = hashlib.sha256(data).hexdigest()

    def save(self, path: Path, rows: list[dict]) -> bytes:
        raw = b"".join(
            json.dumps(row, separators=(",", ":")).encode() + b"\n" for row in rows
        )
        with path.open("xb") as stream:
            stream.write(raw)
        self.remember(path, raw)
        return raw

    def trace(self, name: str) -> bytes:
        case = CONTROLS.get(name, EXTRA.get(name, name))
        original = location(self.folder, case)
        if case not in self.originals:
            self.originals[case] = None
            # Keep the Unix socket path short even inside a deep CI worktree.
            with tempfile.TemporaryDirectory(prefix="la-", dir="/tmp") as scratch:
                run = Run(Path(scratch), self.driver)
                try:
                    run.capture(case)
                    if case == "before_cas":
                        calibration = self.folder / "observer-calibration.json"
                        run.calibrate_recovery_observer(calibration)
                        self.remember(calibration, calibration.read_bytes())
                except Exception:
                    with original.with_suffix(".partial.json").open("x") as stream:
                        json.dump(
                            {"observations": run.rows, "recovery": run.recovery}, stream
                        )
                    raise
                self.originals[case] = self.save(original, run.rows)
        raw = self.originals[case]
        if raw is None:
            raise AssertionError(
                f"{name} requires the failed capture {case}; not replayed"
            )
        if name == case:
            return raw
        rows = [json.loads(line) for line in raw.splitlines()]
        _change(name, rows)
        changed = self.save(location(self.folder, name), rows)
        assert changed != raw
        return changed


@pytest.fixture(scope="module")
def suite(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Suite]:
    work = tmp_path_factory.mktemp("workspace")
    folder = root(work) / "workspace"
    folder.mkdir(parents=True)
    (folder / "controls").mkdir()
    (folder / "extensions/controls").mkdir(parents=True)
    project = OWNER / "tests/LiteAgensh.WorkspaceTrace/LiteAgensh.WorkspaceTrace.csproj"
    subprocess.run(
        [
            "dotnet",
            "build",
            project,
            "-c",
            "Release",
            "-p:RestoreLockedMode=true",
            "--artifacts-path",
            work / "build",
            "-o",
            work / "bin",
        ],
        check=True,
    )
    result = Suite(work / "bin/LiteAgensh.WorkspaceTrace.dll", folder)
    yield result
    # Preserve the v1 consumer's exact 18 IDs. A selected subset is not a
    # complete capture and cannot publish a qualifying receipt.
    for path, group in ((folder, ORIGINAL), (folder / "extensions", EXTENDED)):
        report(path, {n: result.results[n] for n in group if n in result.results})
        summary = path / "verification-cases.json"
        result.remember(summary, summary.read_bytes())
    if result.results.keys() == set(ORIGINAL + EXTENDED) and set(
        result.results.values()
    ) == {"passed"}:
        verify_traces(folder, captured=result.hashes)


@pytest.mark.tlc
@pytest.mark.parametrize("case", ORIGINAL + EXTENDED)
def test_workspace_trace(suite: Suite, case: str, tmp_path: Path) -> None:
    suite.results[case] = "failed"
    raw = suite.trace(case)
    log = location(suite.folder, case).with_suffix(".tlc.log")
    if case in RETRIES:
        rows = [json.loads(line) for line in raw.splitlines()]
        assert [r["code"] for r in rows[-2]["recovery"]] == ["git", "git", "ok", "ok"]
    if case == "settling":
        rows = [json.loads(line) for line in raw.splitlines()]
        (step,) = [row for row in rows if "pause" in row]
        assert step["event"] == "precommit" and len(step["pause"]) == 4
    outcome = replay(raw, log, tmp_path)
    suite.remember(log, log.read_bytes())
    assert outcome == expected(case), f"{case}: {outcome}, expected {expected(case)}"
    if case in INCOMPLETE:
        assert log.read_text().strip() == "incomplete: " + INCOMPLETE[case]
    suite.results[case] = "passed"
