"""Separate platform applicability from outcome and delivery evidence."""

import json
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from repo.scripts import ci, trx

from . import controlled, settlement


def test_platform_discovery(tmp_path: Path) -> None:
    # Exercise the real Windows exclusion on Linux, not a Windows result.
    assembly = controlled.build(tmp_path)
    seen = {}
    for platform in ("linux", "win32"):
        raw = controlled.listing(assembly, controlled.options(platform))
        seen[platform] = controlled.identities(raw)
        assert seen[platform] == controlled.required(platform)
    assert len(seen["linux"]) >= 64
    forwarded = "11268fb3-0eaa-8829-90b7-0bff52497d8a"
    assert (
        seen["linux"][forwarded]
        == seen["win32"][forwarded]
        == ("CoordinatorPipeTests.ForwardingChecksTheTurnAndDrainsSilentClients")
    )
    checks = {
        "1378922a-20fb-81d5-9fd8-50f391671ee1": STOP,
        "1f691650-caae-849b-8585-2ec277008c93": FIRST,
        "14ecdb4b-77b1-812c-91a9-79de666a8af3": ISOLATED,
        "19346cc0-d101-8819-b455-f7b965dc75dc": PROBE,
        "164789a5-3b44-8735-a8ce-67fcf31efdc6": "ReleaseFailureStillWaitsForOwnedWork",
    }
    for uid, name in checks.items():
        assert seen["linux"][uid] == seen["win32"][uid] == "CheckTreeTests." + name
    assert seen["linux"].keys() - seen["win32"].keys() == {
        "1c7f00a5-fa0e-8ead-b460-985b9cac954a",
        "109c02c6-5d2e-84ee-b2d8-72531e6bc8f8",
    }


FIRST = "ParentExitAloneCannotAdmitTheNextCommand"
STOP = "DeadlineStopsTheTreeAndTheAttempt"
ISOLATED = "ExplicitIsolationSettlesBeforeTheNextCommand"
PROBE = "OutputOwnershipIsIndependentOfTheChildLease"


def observations(work: Path, fault: str) -> None:
    passed = {"status": "Passed", "exit": 0}
    expired = {"status": "TimedOut", "exit": None}
    normal: dict[str, object] = {
        "ready": True,
        "scope": "Stopped",
        "released": True,
        "continued": True,
        "verdict": "Passed",
        "commands": [passed, passed],
    }
    timeout: dict[str, object] = {
        "commands": [expired],
        "verdict": "Failed",
        "continued": False,
    }
    records: dict[str, dict[str, object]] = {
        FIRST: {"method": FIRST, **normal},
        STOP: {"method": STOP, **normal, **timeout},
        ISOLATED: {"method": ISOLATED, **normal},
        PROBE: {
            "method": PROBE,
            "default": [False, True],
            "isolated": [True, True],
            "connected": [False, False],
        },
    }
    mutations: dict[str, tuple[str, dict[str, object]]] = {
        "busy": (ISOLATED, {"scope": "Active"}),
        "lease-missing": (ISOLATED, {"released": False}),
        "no-marker": (ISOLATED, {"continued": False}),
        "bad-command": (
            ISOLATED,
            {"commands": [passed, {"status": "Passed", "exit": 3}]},
        ),
        "attempted": (STOP, {"commands": [expired, {"status": "Failed", "exit": 3}]}),
        "connected": (PROBE, {"connected": [False, True]}),
        "private": (FIRST, {"path": "private"}),
        "substituted": (FIRST, {"method": ISOLATED}),
        "first-timeout": (FIRST, timeout),
        "first-failed": (FIRST, timeout),
        "second-timeout": (FIRST, {**timeout, "commands": [passed, expired]}),
        "false-exit": (
            FIRST,
            {"commands": [passed, {"status": "Passed", "exit": False}]},
        ),
    }
    if fault in mutations:
        subject, fields = mutations[fault]
        records[subject].update(fields)
    if fault in {"command-missing", "combined"}:
        del records[FIRST]
    for name, record in records.items():
        body = json.dumps(record)
        if fault == "repeated" and name == FIRST:
            body = '{"ready":false,' + body[1:]
        (work / (name + ".json")).write_text(body, encoding="utf-8")


@pytest.mark.parametrize("platform", ["linux", "win32"])
@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "short",
        "swapped",
        "duplicate",
        "duplicate-result",
        "duplicate-failure",
        "inner-failure",
        "inner-repeat",
        "inner-run",
        "inner-wrapper",
        "missing",
        "missing-failed",
        "skip",
        "failed",
        "exit",
        "changed",
        "command-missing",
        "private",
        "repeated",
        "substituted",
        "first-timeout",
        "second-timeout",
        "false-exit",
        "connected",
        "combined",
        "first-failed",
        "busy",
        "lease-missing",
        "no-marker",
        "attempted",
        "bad-command",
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
    if fault == "first-failed":
        uid = "1f691650-caae-849b-8585-2ec277008c93"
        assert expected[uid] == "CheckTreeTests." + FIRST
        expected[uid] = expected.pop(uid)  # The TRX fixture fails its last case.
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
        if fault not in {"missing", "missing-failed"}:
            report(
                app,
                expected,
                "failed" if fault in {"combined", "first-failed"} else fault,
                work / "controlled.trx",
            )
        observations(work / "check-tree", fault)
        return int(
            fault
            in {
                "failed",
                "exit",
                "missing-failed",
                "duplicate-failure",
                "combined",
                "first-failed",
            }
        )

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
    assert record["exit"] == int(
        fault
        in {
            "failed",
            "exit",
            "missing-failed",
            "duplicate-failure",
            "combined",
            "first-failed",
        }
    )
    if fault in {"missing", "missing-failed"}:
        assert record["stage"] == "report"
        assert set(record["checkTree"]) == {FIRST, STOP, ISOLATED, PROBE}
        assert record["gaps"] == ["LiteAgensh.Tests report"]
        assert record["failures"] == (
            ["LiteAgensh.Tests"] if fault == "missing-failed" else []
        )
        return
    evidence = (output / "controlled.trx").read_bytes()
    assert b"private" not in evidence and str(assembly.parent).encode() not in evidence
    recovered = ci.Verdict()
    label = "LiteAgensh.Tests"
    recovered.select(label, list(expected))
    trx.project(recovered, label, Path(assembly.name), "mtp", list(expected), evidence)
    assert record["outcomes"] == recovered.outcomes[label]
    last = list(expected)[-1]
    check_observations(record, fault, label, last)
    if fault in {"failed", "duplicate-failure"}:
        assert label + " " + last in record["failures"]
    if fault in {"duplicate-result", "duplicate-failure"}:
        # General CI counts the repeated observation once. The supplemental
        # artifact contract also requires exactly one physical row per ID.
        assert not recovered.gaps
        assert record["gaps"] == [label + " duplicate result " + last]
    if fault.startswith("inner-"):
        assert record["stage"] == "reconcile" and not record["passed"]
        assert (
            label + " structure" in record["gaps"]
            and label + " structure" in recovered.gaps
        )
        assert (label + " duplicate result " + last in record["gaps"]) == (
            fault not in {"inner-run", "inner-wrapper"}
        )
        if fault == "inner-failure":
            assert record["outcomes"][last] == ["failed", "passed"]
            assert record["failures"] == [label + " " + last]
        else:
            assert record["outcomes"][last] == ["passed"] and not record["failures"]
        assert record["failures"] == sorted(recovered.failures)
        if fault in {"inner-run", "inner-wrapper"}:
            (marker,) = ET.fromstring(evidence).iter(trx.NS + "InnerResults")
            assert not list(marker) and not marker.attrib
    if fault == "skip":
        assert label + " " + last in record["gaps"]


def check_observations(record: dict, fault: str, label: str, last: str) -> None:
    if fault in {
        "command-missing",
        "combined",
        "private",
        "repeated",
        "substituted",
        "false-exit",
    }:
        assert FIRST not in record["checkTree"]
        assert label + " observation " + FIRST in record["gaps"]
        assert "private" not in json.dumps(record)
    if fault in {"combined", "first-failed"}:
        assert record["failures"] == [label, label + " " + last]
    if fault == "first-failed":
        assert not record["gaps"] and record["stage"] == "reconcile"
        assert record["checkTree"][FIRST]["commands"] == [
            {"status": "TimedOut", "exit": None}
        ]
    if fault == "none":
        assert set(record["checkTree"]) == {FIRST, STOP, ISOLATED, PROBE}
        assert record["checkTree"][PROBE]["default"] == [False, True]
    if fault in {"first-timeout", "second-timeout", "connected"}:
        method = PROBE if fault == "connected" else FIRST
        assert label + " observation " + method in record["gaps"]
        if method == FIRST:
            rows = record["checkTree"][FIRST]["commands"]
            assert len(rows) == (1 if fault == "first-timeout" else 2)
            assert rows[-1] == {"status": "TimedOut", "exit": None}

    if fault in {"busy", "lease-missing", "no-marker", "attempted", "bad-command"}:
        method = STOP if fault == "attempted" else ISOLATED
        assert record["gaps"] == [label + " observation " + method]
        assert not record["failures"]
        if fault == "attempted":
            assert len(record["checkTree"][STOP]["commands"]) == 2
            assert not record["checkTree"][STOP]["continued"]


@pytest.mark.parametrize(
    "malformed", ["too-long", "invalid", "unknown", "wrong-type", "extra-field"]
)
def test_discard_malformed_sample(tmp_path: Path, malformed: str) -> None:
    observations(tmp_path, "none")
    path = tmp_path / (FIRST + ".json")
    data = json.loads(path.read_bytes())
    if malformed == "too-long":
        path.write_bytes(path.read_bytes().ljust(1025))
    elif malformed == "invalid":
        path.write_bytes(b"\xff")
    else:
        if malformed == "unknown":
            data["commands"][0]["status"] = "private"
        elif malformed == "wrong-type":
            data["released"] = 1
        else:
            data["commands"][0]["message"] = "private"
        path.write_text(json.dumps(data))
    assert settlement.read(tmp_path, FIRST) is None


def report(assembly: Path, expected: dict[str, str], fault: str, path: Path):
    repeated = fault in {"duplicate-result", "duplicate-failure"}
    if fault == "duplicate-failure":
        fault = "failed"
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
        if repeated and uid == ids[-1]:
            results.append(row)
        if fault.startswith("inner-") and uid == ids[-1]:
            inner = ET.SubElement(row, ns + "InnerResults", name="private")
            if fault == "inner-run":
                child = ET.SubElement(inner, ns + "TestRun", name="private")
                inner = ET.SubElement(child, ns + "Results")
            if fault == "inner-wrapper":
                inner = ET.SubElement(inner, ns + "Results")
            nested = ET.SubElement(
                inner,
                ns + "UnitTestResult",
                testId=uid,
                executionId=uid,
                testName="/home/private/work/scenario",
                duration="private",
                computerName="private",
                outcome="Passed" if fault == "inner-repeat" else "Failed",
            )
            ET.SubElement(nested, ns + "Output").text = str(assembly)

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


@pytest.mark.parametrize("edit", ["staged", "unstaged", "new"])
def test_dirty_receipt(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, edit: str
) -> None:
    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=git_worktree, text=True
        ).strip()

    source = git_worktree / "Case.cs"
    source.write_text("class Case {}")
    git("add", "Case.cs")
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-m",
        "Base",
    )
    if edit == "new":
        (git_worktree / "Another.cs").touch()
    else:
        source.write_text("class Changed {}")
        if edit == "staged":
            git("add", "Case.cs")
    monkeypatch.setattr(controlled, "ROOT", git_worktree)
    output = tmp_path / "evidence/native"

    def fail_build(work):
        raise FileNotFoundError

    monkeypatch.setattr(controlled, "build", fail_build)
    with pytest.raises(FileNotFoundError):
        controlled.run(tmp_path, output, "linux")
    record = json.loads((output / "receipt.json").read_bytes())
    assert "candidate" not in record and record["dirty"]
    assert record["head"] == git("rev-parse", "HEAD")
    pinned = tmp_path / "hosted/native"
    with pytest.raises(ValueError, match="clean checkout"):
        controlled.run(tmp_path, pinned, "linux", candidate=record["head"])
    rejected = json.loads((pinned / "receipt.json").read_bytes())
    assert rejected["gaps"] == ["LiteAgensh.Tests checkout"]
    assert "candidate" not in rejected and not rejected["passed"]
