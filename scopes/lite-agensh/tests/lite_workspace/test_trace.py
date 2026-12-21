"""LA-REQ-011: exercise the real cross-store protocol on a disposable Linux host."""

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
    started: set[str] = field(default_factory=set)

    def trace(self, name: str) -> Path:
        case = CONTROLS.get(name, EXTRA.get(name, name))
        original = location(self.folder, case)
        if case not in self.started:
            self.started.add(case)
            # Keep the Unix socket path short even inside a deep CI worktree.
            with tempfile.TemporaryDirectory(prefix="la-", dir="/tmp") as scratch:
                run = Run(Path(scratch), self.driver)
                try:
                    run.capture(case)
                    if case == "before_cas":
                        run.calibrate_recovery_observer(
                            self.folder / "observer-calibration.json"
                        )
                except Exception:
                    with original.with_suffix(".partial.json").open("x") as stream:
                        json.dump(
                            {"observations": run.rows, "recovery": run.recovery}, stream
                        )
                    raise
                with original.open("x") as stream:
                    for row in run.rows:
                        print(json.dumps(row, separators=(",", ":")), file=stream)
        if not original.is_file():
            raise AssertionError(
                f"{name} requires the failed capture {case}; not replayed"
            )
        if name == case:
            return original
        rows = [json.loads(line) for line in original.read_text().splitlines()]
        _change(name, rows)
        trace = location(self.folder, name)
        with trace.open("x") as stream:
            for row in rows:
                print(json.dumps(row, separators=(",", ":")), file=stream)
        assert trace.read_bytes() != original.read_bytes()
        return trace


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
    if result.results.keys() == set(ORIGINAL + EXTENDED) and set(
        result.results.values()
    ) == {"passed"}:
        verify_traces(folder, publish=True)


@pytest.mark.tlc
@pytest.mark.parametrize("case", ORIGINAL + EXTENDED)
def test_workspace_trace(suite: Suite, case: str, tmp_path: Path) -> None:
    suite.results[case] = "failed"
    trace = suite.trace(case)
    if case in RETRIES:
        rows = [json.loads(line) for line in trace.read_text().splitlines()]
        assert [r["code"] for r in rows[-2]["recovery"]] == ["git", "git", "ok", "ok"]
    outcome = replay(trace, tmp_path)
    assert outcome == expected(case), f"{case}: {outcome}, expected {expected(case)}"
    if case in INCOMPLETE:
        assert (
            trace.with_suffix(".tlc.log").read_text().strip()
            == "incomplete: " + INCOMPLETE[case]
        )
    suite.results[case] = "passed"
