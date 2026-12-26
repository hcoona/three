"""Controlled TRX projections. Optional manual replays read one explicit private file."""

import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from repo.scripts import trx
from repo.tests.tlc import expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
PROJECT = "Hcoona.CodingAgentNotifier.Tests"
INSTALL = (
    PROJECT
    + ".UserCommandServiceTests.UpgradeCleansLocalAndRetriesAfterSettingsFailure"
)
SPOOL = (
    PROJECT + ".CopilotCliNotificationServiceTests."
    "StartupRecoverySettlesTheEventWhileAnotherWorkerIsSending"
)
AGES = ("0", "3600")
SCHEDULES = {f"{SPOOL}(ageSeconds: {age})": age for age in AGES}
CUTS = ("BeforeUpgrade", "UpgradeFailed", "Upgraded", "Uninstalled")
FIELDS = {"binary", "legacy", "hook", "extension", "desktop", "server", "edit", "queue"}
NS = trx.NS


def outputs(report: Path, method: str, *, only: bool = False) -> dict[str, str]:
    """Bind by exact case and require the output of its passing native execution."""
    if method not in {INSTALL, SPOOL}:
        raise ValueError("Unknown trace method")
    expected = {INSTALL} if method == INSTALL else set(SCHEDULES)
    short = method.rsplit(".", 1)[1]
    try:
        run = ET.parse(report, parser=ET.XMLParser(target=trx.ReportTree())).getroot()
    except (OSError, ET.ParseError, ValueError, LookupError) as error:
        raise ValueError("Incomplete: cannot read native report") from error
    if (
        run.tag != NS + "TestRun"
        or not trx.flat_report(run)
        or len(run.findall(NS + "TestDefinitions")) != 1
        or len(run.findall(NS + "Results")) != 1
    ):
        raise ValueError("Incomplete: expected one flat TRX")

    definitions = {}
    seen = set()
    for test in run.findall(f"{NS}TestDefinitions/{NS}UnitTest"):
        name = test.get("name", "")
        executions = test.findall(NS + "Execution")
        sources = test.findall(NS + "TestMethod")
        if len(executions) != 1 or len(sources) != 1:
            raise ValueError("Incomplete: expected one execution and source")
        key = test.get("id"), executions[0].get("id")
        if not all(key) or key in seen:
            raise ValueError("Incomplete: ambiguous execution identity")
        seen.add(key)
        source = sources[0]
        if not only and short not in name and source.get("name") != short:
            continue
        if (
            name not in expected
            or name in definitions
            or f"{source.get('className')}.{source.get('name')}" != method
        ):
            raise ValueError("Incomplete: unexpected trace definition")
        definitions[name] = key
    if set(definitions) != expected:
        raise ValueError("Incomplete: missing trace definitions")

    found = {}
    for result in run.findall(f"{NS}Results/{NS}UnitTestResult"):
        name = result.get("testName", "")
        identity = result.get("testId"), result.get("executionId")
        if not only and short not in name and identity not in definitions.values():
            continue
        rows = result.findall(f"{NS}Output/{NS}StdOut")
        if (
            name not in expected
            or name in found
            or definitions[name] != identity
            or result.get("outcome") != "Passed"
            or len(rows) != 1
            or result.findall(".//{*}StdOut") != rows
            or len(rows[0]) != 0
        ):
            raise ValueError("Incomplete: failed or ambiguous native trace")
        found[name] = (rows[0].text or "").strip()
    if set(found) != expected:
        raise ValueError("Incomplete: missing native trace")
    return found


def unique(pairs: list[tuple[str, object]]) -> dict:
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Incomplete: duplicate installation field")
    return data


def installation(line: str) -> list[dict]:
    prefix = "InstallationTrace "
    if not line.startswith(prefix):
        raise ValueError("Incomplete: missing installation output")
    try:
        samples = json.loads(line[len(prefix) :], object_pairs_hook=unique)
    except json.JSONDecodeError as error:
        raise ValueError("Incomplete: invalid installation trace") from error
    if not isinstance(samples, dict) or tuple(samples) != CUTS:
        raise ValueError("Incomplete: missing or reordered installation cut")
    for row in samples.values():
        if (
            not isinstance(row, dict)
            or row.keys() != FIELDS
            or not all(type(value) is bool for value in row.values())
        ):
            raise ValueError("Incomplete: expected eight installation flags")
    return list(samples.values())


def schedules(lines: dict[str, str]) -> dict[str, list[str]]:
    if lines.keys() != SCHEDULES.keys():
        raise ValueError("Incomplete: missing worker schedule")
    traces = {}
    for name, age in SCHEDULES.items():
        words = lines[name].split()
        if (
            len(words) != 8
            or words[:2] != ["SpoolTrace", age]
            or not all(
                re.fullmatch("(ready|working|absent|both)-[012]", item)
                for item in words[2:]
            )
        ):
            raise ValueError("Incomplete: expected six labeled worker samples")
        traces[age] = words[2:]
    return traces


def upgrade(tmp_path: Path, rows: list[dict]):
    return run_tlc(
        OWNER,
        tmp_path,
        "InstallRows",
        "InstallationReplay",
        fingerprint=0,
        replay=rows,
        timeout=90,
    )


def worker(tmp_path: Path, age: str, samples: list[str], *, legacy: bool, safety: bool):
    return run_tlc(
        OWNER,
        tmp_path,
        "SpoolRows",
        "SpoolSafety" if safety else "SpoolReplay",
        replay=[{"aged": age == "3600", "legacy": legacy, "samples": samples}],
        fingerprint=0,
        timeout=30,
    )


def check_worker(tmp_path: Path, age: str, samples: list[str], *, legacy: bool) -> None:
    # Check the projection before asking if the projected behavior is safe.
    for safety in (False, True):
        folder = tmp_path / ("safety" if safety else "projection")
        folder.mkdir()
        run = worker(folder, age, samples, legacy=legacy, safety=safety)
        expect_states(run, 10)


def check_upgrade(tmp_path: Path, rows: list[dict]) -> None:
    run = upgrade(tmp_path, rows)
    expect_states(run, 16, branches=1)
    assert "Checking temporal properties for the complete state space" in run.stdout


# Explicit pytest entry points, never a source of current CI evidence.
@pytest.mark.tlc
@pytest.mark.parametrize("age", AGES)
def test_recorded_workers(tmp_path: Path, age: str) -> None:
    traces = schedules(outputs(Path(os.environ["NOTIFIER_TRX"]), SPOOL))
    check_worker(
        tmp_path, age, traces[age], legacy=os.environ.get("NOTIFIER_AGE_ONLY") == "1"
    )


@pytest.mark.tlc
def test_recorded_upgrade(tmp_path: Path) -> None:
    found = outputs(Path(os.environ["NOTIFIER_TRX"]), INSTALL)
    check_upgrade(tmp_path, installation(found[INSTALL]))
