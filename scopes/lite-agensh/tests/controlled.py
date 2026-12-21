"""Supplemental controlled scenarios. The PR job keeps its own full native run."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from repo.scripts import ci, native_locations, trx
from repo.scripts.trace_input import unique

from .test_inputs import ROOT, SCENARIOS

LABEL = "LiteAgensh.Tests"
LINUX_ONLY = "ProposalInterleavingTests.ProposalDetailKeepsImmutableLabelsOrRejectsWithoutDelivery"


def options(platform: str) -> list[str]:
    if platform == "linux":
        return []
    if platform == "win32":
        return ["--filter", f"FullyQualifiedName!={LABEL}.{LINUX_ONLY}"]
    raise ValueError("Controlled qualification requires Linux or Windows.")


def required(platform: str) -> dict[str, str]:
    cases = json.loads(
        Path(__file__).with_name("controlled-cases.json").read_bytes(),
        object_pairs_hook=unique,
    )
    assert len(cases[LINUX_ONLY]) == 2
    rows = {}
    for method, ids in cases.items():
        assert ids
        for uid in ids:
            assert uid not in rows
            rows[uid] = method
    if platform == "win32":
        return {uid: method for uid, method in rows.items() if method != LINUX_ONLY}
    return rows


def identities(raw: bytes) -> dict[str, str]:
    found = native_locations.discover_mtp(raw)
    assert not found.ambiguous
    rows = {}
    for case in found.cases:
        kind = case["type"]
        uid = case["uid"]
        assert kind["namespace"] == LABEL and uid not in rows
        rows[uid] = kind["typeName"] + "." + kind["methodName"]
    return rows


def build(tmp_path: Path) -> Path:
    output = tmp_path / "bin"
    subprocess.run(
        [
            "dotnet",
            "build",
            SCENARIOS,
            "-c",
            "Release",
            "-p:RestoreLockedMode=true",
            "--artifacts-path",
            tmp_path / "build",
            "-o",
            output,
        ],
        cwd=ROOT,
        check=True,
    )
    return output / (LABEL + ".dll")


def listing(app: Path, filters: list[str]) -> bytes:
    return subprocess.check_output(
        ["dotnet", app, *filters, "--list-tests", "json"], cwd=ROOT
    )


def execute(app: Path, filters: list[str], tmp_path: Path) -> int:
    result = subprocess.run(
        [
            "dotnet",
            app,
            *filters,
            "--report-trx",
            "--report-trx-filename",
            "controlled.trx",
            "--results-directory",
            tmp_path,
        ],
        cwd=ROOT,
        check=False,
    )
    return result.returncode


def projection(raw: bytes, assembly: Path) -> bytes:
    """Keep TRX case evidence without machine names, paths, logs or stack traces."""
    xml = ET.fromstring(raw, parser=ET.XMLParser(target=trx.ReportTree()))
    keys = {
        "TestDefinitions": (),
        "Results": (),
        "UnitTest": ("id",),
        "Execution": ("id",),
        "TestMethod": ("codeBase",),
        "UnitTestResult": ("testId", "executionId", "outcome", "duration", "testName"),
        "ResultSummary": ("outcome",),
        "Counters": ("total", "executed", "passed", "failed", "notExecuted", "skipped"),
    }

    def transfer(source: ET.Element, target: ET.Element) -> None:
        for child in source:
            key = child.tag.removeprefix(trx.NS)
            if key in keys and child.tag == trx.NS + key:
                attributes = {k: v for k, v in child.items() if k in keys[key]}
                if key == "TestMethod":
                    attributes = (
                        {"codeBase": assembly.name}
                        if attributes.get("codeBase") == str(assembly)
                        else {}
                    )
                transfer(child, ET.SubElement(target, child.tag, attributes))

    clean = ET.Element(trx.NS + "TestRun")
    transfer(xml, clean)
    return ET.tostring(clean, encoding="utf-8", xml_declaration=True)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(work: Path, folder: Path, platform: str) -> None:
    folder.mkdir(parents=True)
    files: dict[str, str] = {}
    receipt: dict = {
        "attempt": folder.parent.name,
        "platform": sys.platform,
        "profile": platform,
        "files": files,
        "passed": False,
        "stage": "build",
    }
    job = ci.Verdict()

    def retain(name: str, data: bytes):
        files[name] = digest(data)
        with (folder / name).open("xb") as output:
            output.write(data)

    try:
        receipt["candidate"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        receipt["sdk"] = subprocess.check_output(
            ["dotnet", "--version"], cwd=ROOT, text=True
        ).strip()
        app = build(work)
        receipt["buildExit"] = 0
        receipt["assemblyHash"] = digest(app.read_bytes())
        receipt["stage"] = "discovery"
        filters = options(platform)
        raw = listing(app, filters)
        receipt["discoveryExit"] = 0
        receipt["listingHash"] = digest(raw)
        rows = identities(raw)
        retain(
            "discovery.json", json.dumps({"filter": filters, "cases": rows}).encode()
        )
        assert rows == required(platform), "Unexpected controlled scenarios"
        ids = list(rows)
        job.select(LABEL, ids)

        receipt["stage"] = "execution"
        assert digest(app.read_bytes()) == receipt["assemblyHash"]
        code = execute(app, filters, work)
        receipt["exit"] = code
        job.exit(LABEL, code)
        receipt["stage"] = "report"
        report = (work / "controlled.trx").read_bytes()
        receipt["trxHash"] = digest(report)
        retain("controlled.trx", projection(report, app))
        trx.project(job, LABEL, app, "mtp", ids, report)
        receipt["stage"] = "reconcile"
        assert not job.failures and not job.gaps, (code, job.failures, job.gaps)
        assert digest(app.read_bytes()) == receipt["assemblyHash"]
        assert all(
            digest((folder / name).read_bytes()) == value
            for name, value in files.items()
        )
        receipt.update(passed=True, stage="complete")
    except Exception as exc:
        # Keep the failed stage and process status, never the stack or environment.
        receipt["error"] = type(exc).__name__
        if isinstance(exc, subprocess.CalledProcessError):
            receipt["commandExit"] = exc.returncode
        raise
    finally:
        receipt.update(
            outcomes=job.outcomes.get(LABEL, {}),
            failures=sorted(job.failures),
            gaps=sorted(job.gaps),
        )
        with (folder / "receipt.json").open("x") as stream:
            json.dump(receipt, stream, sort_keys=True)
