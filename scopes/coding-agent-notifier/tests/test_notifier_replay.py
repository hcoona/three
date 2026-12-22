"""FR-002 and FR-022: capture fresh isolated xUnit scenarios for the original replays."""

import copy
import json
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states

from . import notifier_traces as traces


@pytest.fixture(scope="module")
def test_assembly(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("notifier")
    project = traces.PROJECT
    subprocess.run(
        [
            "dotnet",
            "build",
            traces.OWNER / "tests" / project / f"{project}.csproj",
            "-c",
            "Release",
            "-p:RestoreLockedMode=true",
            "--artifacts-path",
            root,
        ],
        check=True,
    )
    assembly = root / "bin" / project / "release" / f"{project}.dll"
    assert assembly.is_file()
    return assembly


def record(assembly: Path, target: Path, method: str) -> Path:
    # These are isolated model fixtures, not a replacement for full .NET discovery.
    home = target / "home"
    home.mkdir()
    env = {
        "HOME": str(home),
        "PATH": os.environ["PATH"],
        "TMPDIR": str(target),
        "DOTNET_NOLOGO": "1",
        "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
        "LANG": "C.UTF-8",
    }
    if "DOTNET_ROOT" in os.environ:
        env["DOTNET_ROOT"] = os.environ["DOTNET_ROOT"]
    subprocess.run(
        [
            "dotnet",
            "vstest",
            assembly,
            f"--TestCaseFilter:FullyQualifiedName={method}",
            f"--ResultsDirectory:{target}",
            "--Logger:trx;LogFileName=scenario.trx",
        ],
        cwd=traces.OWNER,
        env=env,
        stdin=subprocess.DEVNULL,
        check=True,
    )
    (report,) = target.rglob("*.trx")
    return report


@pytest.fixture(scope="module")
def settings(test_assembly: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return record(test_assembly, tmp_path_factory.mktemp("settings"), traces.INSTALL)


@pytest.fixture(scope="module")
def workers(test_assembly: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return record(test_assembly, tmp_path_factory.mktemp("workers"), traces.SPOOL)


pytestmark = pytest.mark.tlc


def test_upgrade_history(tmp_path: Path, settings: Path) -> None:
    observed = traces.outputs(settings, traces.INSTALL, only=True)
    rows = traces.installation(observed[traces.INSTALL])
    traces.check_upgrade(tmp_path, rows)


@pytest.mark.parametrize("age", traces.AGES)
def test_worker_history(tmp_path: Path, workers: Path, age: str) -> None:
    observed = traces.outputs(workers, traces.SPOOL, only=True)
    samples = traces.schedules(observed)[age]
    traces.check_worker(tmp_path, age, samples, legacy=False)


def test_different_edit(tmp_path: Path, settings: Path) -> None:
    line = traces.outputs(settings, traces.INSTALL, only=True)[traces.INSTALL]
    rows = traces.installation(line)
    rows[1]["edit"] = False
    expect_invariant(traces.upgrade(tmp_path, rows), "Matches")


def test_lost_upgrade_queue(tmp_path: Path, settings: Path) -> None:
    line = traces.outputs(settings, traces.INSTALL, only=True)[traces.INSTALL]
    data = json.loads(line.removeprefix("InstallationTrace "))
    assert data["Upgraded"]["queue"] is True
    data["Upgraded"]["queue"] = False
    rows = traces.installation("InstallationTrace " + json.dumps(data))
    assert {name for name, present in rows[2].items() if present} == {
        "binary",
        "extension",
        "edit",
    }
    expect_invariant(traces.upgrade(tmp_path, rows), "Matches")


@pytest.mark.parametrize(
    "fault",
    [
        "missing-report",
        "no-output",
        "empty",
        "prefix",
        "failed",
        "other",
        "truncated",
        "non-boolean",
        "missing-flag",
        "missing-cut",
    ],
)
def test_incomplete_installation_report(
    tmp_path: Path, settings: Path, fault: str
) -> None:
    report = tmp_path / "broken.trx"
    tree = ET.parse(settings)
    ns = traces.NS
    (result,) = tree.findall(f"{ns}Results/{ns}UnitTestResult")
    (output,) = result.findall(ns + "Output")
    (line,) = output.findall(ns + "StdOut")
    assert line.text
    if fault == "no-output":
        result.remove(output)
    elif fault == "empty":
        line.text = ""
    elif fault == "prefix":
        line.text = "X" + line.text[1:]
    elif fault == "failed":
        result.set("outcome", "Failed")
    elif fault == "other":
        result.set("testName", traces.INSTALL + "Other")
    elif fault == "truncated":
        line.text = line.text.rstrip()[:-1]
    elif fault != "missing-report":
        data = json.loads(line.text.removeprefix("InstallationTrace "))
        if fault == "non-boolean":
            data["Upgraded"]["queue"] = "true"
        elif fault == "missing-flag":
            del data["Upgraded"]["queue"]
        else:
            del data["Upgraded"]
        line.text = "InstallationTrace " + json.dumps(data)
    if fault != "missing-report":
        tree.write(report)
    with pytest.raises(ValueError, match="Incomplete:"):
        observed = traces.outputs(report, traces.INSTALL, only=True)
        traces.installation(observed[traces.INSTALL])


@pytest.mark.parametrize("method", [traces.INSTALL, traces.SPOOL])
@pytest.mark.parametrize("fault", ["inner", "stdout", "renamed", "alias", "markup"])
def test_ambiguous_trace(
    tmp_path: Path, settings: Path, workers: Path, method: str, fault: str
) -> None:
    ns = traces.NS
    tree = ET.parse(settings if method == traces.INSTALL else workers)
    (results,) = tree.findall(ns + "Results")
    row = results.findall(ns + "UnitTestResult")[0]
    (out,) = row.findall(f"{ns}Output/{ns}StdOut")
    if fault == "inner":
        failed = copy.deepcopy(row)
        failed.set("outcome", "Failed")
        ET.SubElement(row, ns + "InnerResults").append(failed)
    elif fault == "stdout":
        ET.SubElement(row, ns + "Extra").append(copy.deepcopy(out))
    elif fault == "markup":
        ET.SubElement(out, ns + "Extra")
    else:
        failed = copy.deepcopy(row)
        failed.set("testName", "other" if fault == "alias" else "other." + method)
        if fault == "renamed":
            failed.set("testId", "unknown")
            failed.set("executionId", "other-run")
        failed.set("outcome", "Failed")
        results.append(failed)
    target = tmp_path / "ambiguous.trx"
    tree.write(target)
    for only in (True, False):
        with pytest.raises(ValueError, match="Incomplete:"):
            traces.outputs(target, method, only=only)


def test_incomplete_upgrade(settings: Path) -> None:
    line = traces.outputs(settings, traces.INSTALL, only=True)[traces.INSTALL]
    data = json.loads(line.removeprefix("InstallationTrace "))
    with pytest.raises(ValueError, match="duplicate installation field"):
        traces.installation(line.replace('"edit":', '"edit":false,"edit":', 1))
    data["UpgradeFailed"]["edit"] = 1
    with pytest.raises(ValueError, match="eight installation flags"):
        traces.installation("InstallationTrace " + json.dumps(data))
    del data["UpgradeFailed"]
    with pytest.raises(ValueError, match="installation cut"):
        traces.installation("InstallationTrace " + json.dumps(data))


@pytest.mark.parametrize(
    "fault", ["failed", "duplicate", "truncated", "age", "missing", "swapped"]
)
def test_incomplete_worker_report(tmp_path: Path, workers: Path, fault: str) -> None:
    tree = ET.parse(workers)
    ns = traces.NS
    (results,) = tree.findall(ns + "Results")
    one, other = results.findall(ns + "UnitTestResult")
    if fault == "failed":
        one.set("outcome", "Failed")
    elif fault == "duplicate":
        results.append(copy.deepcopy(one))
    elif fault == "missing":
        results.remove(other)
    elif fault == "swapped":
        one.set("executionId", other.attrib["executionId"])
    else:
        (out,) = one.findall(f"{ns}Output/{ns}StdOut")
        assert out.text
        if fault == "truncated":
            out.text = out.text.rsplit(None, 1)[0]
        else:
            (peer,) = other.findall(f"{ns}Output/{ns}StdOut")
            out.text, peer.text = peer.text, out.text
    report = tmp_path / "incomplete.trx"
    tree.write(report)
    with pytest.raises(ValueError, match="Incomplete:"):
        traces.schedules(traces.outputs(report, traces.SPOOL, only=True))


@pytest.mark.parametrize("case", ["divergence", "age-only", "overlap"])
def test_worker_boundary(tmp_path: Path, case: str) -> None:
    # Recorded pre-fix schedule: age alone put a live worker's file back.
    old: list[str] = [
        "ready-0",
        "working-1",
        "ready-1",
        "working-2",
        "absent-1",
        "absent-0",
    ]
    run = traces.worker(
        tmp_path, "3600", old, legacy=case != "divergence", safety=case == "overlap"
    )
    if case == "age-only":
        expect_states(run, 10)
    else:
        expect_invariant(run, "Matches" if case == "divergence" else "OneInFlight")
