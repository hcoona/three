"""Separate platform applicability from outcome and delivery evidence."""

import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from repo.scripts import ci, trx

from . import controlled


def test_platform_discovery(tmp_path: Path) -> None:
    # Exercise the real Windows exclusion on Linux, not a Windows result.
    assembly = controlled.build(tmp_path)
    seen = {}
    for platform in ("linux", "win32"):
        raw = controlled.listing(assembly, controlled.options(platform))
        seen[platform] = controlled.identities(raw)
        assert seen[platform] == controlled.required(platform)
    assert len(seen["linux"]) >= 53
    assert seen["linux"].keys() - seen["win32"].keys() == {
        "1c7f00a5-fa0e-8ead-b460-985b9cac954a",
        "109c02c6-5d2e-84ee-b2d8-72531e6bc8f8",
    }


@pytest.mark.parametrize("platform", ["linux", "win32"])
@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "short",
        "swapped",
        "duplicate",
        "missing",
        "skip",
        "failed",
        "exit",
        "changed",
    ],
)
def test_platform_delivery(
    tmp_path: Path, platform: str, fault: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Use controlled facts to vary one observation at the launch boundary."""
    assembly = tmp_path / "LiteAgensh.Tests.dll"
    assembly.write_bytes(b"assembly")
    monkeypatch.setattr(controlled, "build", lambda work: assembly)
    expected = controlled.required(platform)
    cases = [
        {
            "uid": uid,
            "type": {
                "namespace": "LiteAgensh.Tests",
                "typeName": method.split(".")[0],
                "methodName": method.split(".")[1],
            },
        }
        for uid, method in expected.items()
    ]
    if fault == "short":
        cases.pop()
    if fault == "swapped":
        cases[0]["uid"] = "unrelated"
    if fault == "duplicate":
        cases.append(cases[0])
    packet = json.dumps({"schemaVersion": 1, "tests": cases}).encode()
    monkeypatch.setattr(controlled, "listing", lambda app, options: packet)
    output = tmp_path / "evidence/native"
    calls = []

    def execute(app, options, work):
        calls.append(options)
        assert json.loads((output / "discovery.json").read_bytes())["cases"] == expected
        if fault == "changed":
            (output / "discovery.json").write_bytes(b"{}")
        if fault != "missing":
            report(app, expected, fault, work / "controlled.trx")
        return 1 if fault in {"failed", "exit"} else 0

    monkeypatch.setattr(controlled, "execute", execute)
    if fault == "none":
        controlled.run(tmp_path, output, platform)
    else:
        with pytest.raises((AssertionError, ValueError, FileNotFoundError)):
            controlled.run(tmp_path, output, platform)
    record = json.loads((output / "receipt.json").read_bytes())
    assert record["platform"] == sys.platform
    assert record["profile"] == platform and record["attempt"] == "evidence"
    assert ("error" in record) == (fault != "none")
    assert record["passed"] == (fault == "none")
    if fault in {"short", "swapped", "duplicate"}:
        assert not calls and record["stage"] == "discovery"
        return
    assert calls == [controlled.options(platform)]
    assert record["exit"] == int(fault in {"failed", "exit"})
    if fault == "missing":
        assert record["stage"] == "report"
        return
    evidence = (output / "controlled.trx").read_bytes()
    assert b"private" not in evidence and str(assembly.parent).encode() not in evidence
    recovered = ci.Verdict()
    label = "LiteAgensh.Tests"
    recovered.select(label, list(expected))
    trx.project(recovered, label, Path(assembly.name), "mtp", list(expected), evidence)
    assert record["outcomes"] == recovered.outcomes[label]
    last = list(expected)[-1]
    if fault == "failed":
        assert label + " " + last in record["failures"]
    if fault == "skip":
        assert label + " " + last in record["gaps"]


def report(assembly: Path, expected: dict[str, str], fault: str, path: Path):
    ns = trx.NS
    xml = ET.Element(ns + "TestRun", name="private")
    tests = ET.SubElement(xml, ns + "TestDefinitions")
    results = ET.SubElement(xml, ns + "Results")
    ids = list(expected)
    for uid in reversed(ids):
        definition = ET.SubElement(tests, ns + "UnitTest", id=uid)
        ET.SubElement(definition, ns + "Execution", id=uid)
        ET.SubElement(definition, ns + "TestMethod", codeBase=str(assembly))
        result = {"skip": "NotExecuted", "failed": "Failed"}.get(fault, "Passed")
        row = ET.SubElement(
            results,
            ns + "UnitTestResult",
            testId=uid,
            executionId=uid,
            computerName="private",
            outcome=result if uid == ids[-1] else "Passed",
        )
        ET.SubElement(row, ns + "Output").text = "private"
    summary = ET.SubElement(
        xml,
        ns + "ResultSummary",
        outcome="Failed" if fault == "failed" else "Completed",
    )
    ET.SubElement(
        summary,
        ns + "Counters",
        total=str(len(ids)),
        executed=str(len(ids)),
        passed=str(len(ids) - int(fault in {"skip", "failed"})),
        failed=str(int(fault == "failed")),
    )
    path.write_bytes(ET.tostring(xml))
