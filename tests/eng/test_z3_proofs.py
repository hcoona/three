"""Exercise convention-based Z3 proof discovery and acceptance."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

# All subprocesses run static Git commands or the test runner fixture.
# ruff: noqa: S603, S607

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "eng/scripts/z3_proofs.py"
MODULE = "src/sample/fourth/proofs/z3/suite.py"
DECLARATIONS = 'PROOF_CASES = ("WITNESS-1", "NEGATION-1")\n'


def _git(root, *args):
    subprocess.run(
        ("git", "-C", str(root), *args),
        check=True,
        capture_output=True,
    )


def _source(root, path, content="fixture source\n"):
    destination = root / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(content, encoding="utf-8")
    return destination


@pytest.fixture
def runner(tmp_path, monkeypatch):
    """Load the runner against an isolated fixture repository."""
    spec = importlib.util.spec_from_file_location("z3_proofs_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    return module


def test_tracked_list_expands_suite_and_declared_inputs_without_importing(
    tmp_path,
):
    """Only Git-selected inputs affect the isolated discovery output."""
    script = tmp_path / "eng/scripts/z3_proofs.py"
    script.parent.mkdir(parents=True)
    shutil.copyfile(SCRIPT, script)
    _git(tmp_path, "init", "--quiet")
    source_file = "src/sample/fourth/source/boundary.txt"
    project_file = "src/sample/fourth/README.md"
    suite_file = MODULE.replace("suite.py", "reference.txt")
    _source(tmp_path, project_file)
    _source(tmp_path, source_file)
    _source(tmp_path, suite_file)
    _source(
        tmp_path,
        MODULE,
        DECLARATIONS
        + f'PROOF_INPUTS = ("src/sample/fourth/source", "{project_file}")\n'
        + 'raise RuntimeError("discovery imported the proof suite")\n',
    )
    _git(tmp_path, "add", "src")
    _source(tmp_path, MODULE.replace("suite.py", "untracked.py"))
    _source(tmp_path, "src/sample/fifth/proofs/z3/suite.py", DECLARATIONS)

    command = (sys.executable, "-I", str(script), "list", "--json")
    result = subprocess.run(
        (*command, "--tracked"),
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout) == [
        {
            "module": MODULE,
            "cases": ["NEGATION-1", "WITNESS-1"],
            "inputs": sorted([MODULE, suite_file, source_file, project_file]),
        },
    ]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    modules = [suite["module"] for suite in json.loads(result.stdout)]
    assert modules == ["src/sample/fifth/proofs/z3/suite.py", MODULE]


@pytest.mark.parametrize(
    ("declaration", "diagnostic"),
    [
        ('PROOF_CASES = ["a"]', "must be a literal tuple"),
        ('PROOF_CASES = ("same", "same")', "unique, stable case identifiers"),
        ('PROOF_CASES = ("\t",)', "unique, stable case identifiers"),
        (
            'PROOF_CASES = ("a",)\nPROOF_INPUTS = ("../a",)',
            "repository-relative",
        ),
        ('PROOF_CASES = ("a",)\nPROOF_INPUTS = ("a",)', "has no source files"),
    ],
    ids=[
        "dynamic",
        "duplicate",
        "invalid-id",
        "escaping-input",
        "absent-input",
    ],
)
def test_list_rejects_invalid_declarations(
    runner,
    tmp_path,
    declaration,
    diagnostic,
    capsys,
):
    """Invalid metadata cannot produce a planner inventory."""
    _git(tmp_path, "init", "--quiet")
    _source(tmp_path, MODULE, declaration)
    _git(tmp_path, "add", MODULE)

    assert runner.main(["list", "--json", "--tracked"]) == 1
    assert diagnostic in capsys.readouterr().err


@pytest.mark.parametrize(
    ("observations", "diagnostic"),
    [
        ('yield ("WITNESS-1", "sat", "unknown")', "observed 'unknown'"),
        ('yield ("WITNESS-1", "unknown", "unknown")', "expected 'unknown'"),
        ('yield ("WITNESS-1", "sat", "timeout")', "observed 'timeout'"),
        ('yield ("WITNESS-1", "sat", "unsat")', "observed 'unsat'"),
        (
            'yield ("WITNESS-1", "sat", "sat")',
            "missing proof cases: NEGATION-1",
        ),
        (
            (
                'yield ("WITNESS-1", "sat", "sat")\n    '
                'yield ("WITNESS-1", "sat", "sat")'
            ),
            "unexpected or duplicate proof case 'WITNESS-1'",
        ),
        (
            'yield ("EXTRA", "sat", "sat")',
            "unexpected or duplicate proof case 'EXTRA'",
        ),
        ('yield ("WITNESS-1", "sat", 1)', "invalid proof observation"),
        ('raise ValueError("project failure")', "ValueError: project failure"),
        ("raise SystemExit(0)", "SystemExit: 0"),
    ],
    ids=[
        "unknown",
        "matching-unknown",
        "solver-timeout",
        "mismatch",
        "missing",
        "duplicate",
        "extra",
        "non-string",
        "exception",
        "system-exit",
    ],
)
def test_worker_rejects_invalid_results_with_project_diagnostics(
    runner,
    monkeypatch,
    observations,
    diagnostic,
    capsys,
):
    """Any invalid observation fails with the owning suite in the error."""
    _source(
        runner.ROOT,
        MODULE,
        DECLARATIONS + f"def run_proofs():\n    {observations}\n",
    )
    monkeypatch.setattr(runner, "_require_solver", lambda _planned: None)

    assert runner.main(["run", MODULE, "--internal-check-suite"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert MODULE in output.err
    assert diagnostic in output.err


def test_worker_accepts_successful_outcomes_in_any_order(
    runner,
    tmp_path,
    monkeypatch,
    capsys,
):
    """Validated outcomes are identified by name independent of yield order."""
    _source(
        tmp_path,
        MODULE,
        DECLARATIONS
        + "def run_proofs():\n"
        + '    yield ("WITNESS-1", "sat", "sat")\n'
        + '    yield ("NEGATION-1", "proved", "proved")\n',
    )
    monkeypatch.setattr(runner, "_require_solver", lambda _planned: None)

    assert runner.main(["run", MODULE, "--internal-check-suite"]) == 0
    assert json.loads(capsys.readouterr().out) == ["NEGATION-1", "WITNESS-1"]


@pytest.mark.parametrize(
    "versions",
    [("1.0", "2.0"), ("2.0", "1.0")],
    ids=["planned-version", "installed-version"],
)
def test_worker_rejects_solver_version_disagreement(
    runner,
    monkeypatch,
    versions,
    capsys,
):
    """Both the requested and installed solver must match the lock."""
    requested, installed = versions
    diagnostic = "planned" if requested == "1.0" else "installed"
    monkeypatch.setattr(
        runner.runpy,
        "run_path",
        lambda _path: {"locked_version": lambda *_: "2.0"},
    )
    monkeypatch.setattr(
        runner.importlib.metadata, "version", lambda _name: installed
    )

    assert (
        runner.main(
            [
                "run",
                MODULE,
                "--internal-check-suite",
                "--solver-version",
                requested,
            ]
        )
        == 1
    )
    assert f"{diagnostic} z3-solver 1.0 disagrees" in capsys.readouterr().err


@pytest.mark.parametrize("worker_state", ["report", "timeout", "empty-receipt"])
def test_run_writes_report_only_after_worker_completion(
    runner,
    tmp_path,
    monkeypatch,
    capsys,
    worker_state,
):
    """The CLI publishes the named report only for a completed worker."""
    _git(tmp_path, "init", "--quiet")
    _source(tmp_path, MODULE, DECLARATIONS)
    _git(tmp_path, "add", MODULE)
    report = tmp_path / "results/report.json"
    suite = runner.Suite(MODULE, ("NEGATION-1", "WITNESS-1"), (MODULE,))
    real_run = subprocess.run

    def run(command, **options):
        if command[0] == "git":
            return real_run(command, **options)
        assert command[-2:] == ["--solver-version", "2.0"]
        assert command[3:5] == ["run", MODULE]
        assert options["timeout"] == runner.SUITE_TIMEOUT_SECONDS
        assert options["cwd"] == tmp_path
        if worker_state == "timeout":
            raise subprocess.TimeoutExpired(command, options["timeout"])
        receipt = (
            "" if worker_state == "empty-receipt" else json.dumps(suite.cases)
        )
        return subprocess.CompletedProcess(command, 0, receipt)

    monkeypatch.setattr(runner.subprocess, "run", run)
    result = runner.main(
        ["run", MODULE, "--report", str(report), "--solver-version", "2.0"],
    )
    if worker_state == "report":
        assert result == 0
        assert json.loads(report.read_text(encoding="utf-8")) == [
            {"id": "NEGATION-1", "status": "passed"},
            {"id": "WITNESS-1", "status": "passed"},
        ]
    else:
        assert result == 1
        assert not report.exists()
        error = (
            "timed out"
            if worker_state == "timeout"
            else "proof execution did not complete successfully"
        )
        assert f"{MODULE}: {error}" in capsys.readouterr().err


def test_run_with_planned_solver_rejects_untracked_suite_input(
    runner, tmp_path, capsys
):
    """Required execution uses the same tracked input selection as planning."""
    _git(tmp_path, "init", "--quiet")
    untracked = "src/sample/fourth/reference.txt"
    _source(tmp_path, untracked)
    _source(
        tmp_path, MODULE, DECLARATIONS + f'PROOF_INPUTS = ("{untracked}",)\n'
    )
    _git(tmp_path, "add", MODULE)

    assert runner.main(["run", MODULE, "--solver-version", "2.0"]) == 1
    assert (
        f"PROOF_INPUTS entry {untracked!r} has no source files"
        in capsys.readouterr().err
    )
