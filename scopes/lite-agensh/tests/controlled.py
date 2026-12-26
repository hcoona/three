"""Supplemental controlled scenarios. The PR job keeps its own full native run."""

import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from repo.scripts import ci, native_locations, trx
from repo.scripts.trace_input import unique

from . import settlement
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
        env={**os.environ, "LITE_V2_TEST_CHECK_CAPTURE": str(tmp_path / "check-tree")},
        check=False,
    )
    return result.returncode


def projection(raw: bytes, assembly: Path) -> tuple[bytes, list[str]]:
    """Keep TRX case evidence without machine names, paths, logs or stack traces."""
    xml = ET.fromstring(raw, parser=ET.XMLParser(target=trx.ReportTree()))
    if xml.tag != trx.NS + "TestRun":
        raise ValueError("Unexpected controlled test report")
    # Reach each permitted field through its own path from this run.
    # In particular, a displaced Results table is not a fresh root.
    edges: dict[tuple[str, str], tuple[str, ...]] = {
        ("TestRun", "TestDefinitions"): (),
        ("TestDefinitions", "UnitTest"): ("id",),
        ("UnitTest", "Execution"): ("id",),
        ("UnitTest", "TestMethod"): ("codeBase",),
        ("TestRun", "Results"): (),
        ("Results", "UnitTestResult"): (
            "testId",
            "executionId",
            "outcome",
            "duration",
            "testName",
        ),
        ("UnitTestResult", "InnerResults"): (),
        ("InnerResults", "UnitTestResult"): ("testId", "executionId", "outcome"),
        ("TestRun", "ResultSummary"): ("outcome",),
        ("ResultSummary", "Counters"): (
            "total",
            "executed",
            "passed",
            "failed",
            "notExecuted",
            "skipped",
        ),
    }

    def transfer(source: ET.Element, target: ET.Element) -> None:
        parent = source.tag.removeprefix(trx.NS)
        for child in source:
            key = child.tag.removeprefix(trx.NS)
            fields = edges.get((parent, key))
            if fields is None or child.tag != trx.NS + key:
                continue
            attributes = {k: v for k, v in child.items() if k in fields}
            if key == "TestMethod":
                attributes = (
                    {"codeBase": assembly.name}
                    if attributes.get("codeBase") == str(assembly)
                    else {}
                )
            transfer(child, ET.SubElement(target, child.tag, attributes))

    clean = ET.Element(trx.NS + "TestRun")
    transfer(xml, clean)
    # This supplemental artifact requires one physical row, before
    # general CI folds repeated identical outcomes into one observation.
    direct = xml.findall(f"{trx.NS}Results/{trx.NS}UnitTestResult")
    counts = Counter(row.get("testId", "") for row in direct)
    counts.update(row.get("testId", "") for row in trx.inner_results(direct))
    repeated = [uid for uid, count in counts.items() if count > 1]
    return ET.tostring(clean, encoding="utf-8", xml_declaration=True), repeated


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checkout() -> tuple[str, bool]:
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    changes = subprocess.check_output(
        ["git", "status", "--porcelain", "-z", "--untracked-files=normal"], cwd=ROOT
    )
    return head, bool(changes)


def run(
    work: Path, folder: Path, platform: str, *, candidate: str | None = None
) -> None:
    folder.mkdir(parents=True)
    files: dict[str, str] = {}
    receipt: dict = {
        "attempt": folder.parent.name,
        "platform": sys.platform,
        "profile": platform,
        "files": files,
        "passed": False,
        "stage": "checkout",
    }
    job = ci.Verdict()

    def retain(name: str, data: bytes):
        files[name] = digest(data)
        with (folder / name).open("xb") as output:
            output.write(data)

    try:
        head, dirty = checkout()
        receipt.update(head=head, dirty=dirty)
        if candidate is not None and (dirty or head != candidate):
            raise ValueError("Expected a clean checkout of the supplied candidate")
        receipt["stage"] = "build"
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
        samples = work.resolve() / "check-tree"
        samples.mkdir()
        code = execute(app, filters, work)
        receipt["exit"] = code
        job.exit(LABEL, code)
        receipt["stage"] = "report"
        tree: dict[str, dict] = {}
        receipt["checkTree"] = tree
        for method in settlement.METHODS:
            observation = settlement.read(samples, method)
            if observation is None:
                job.gaps.add(f"{LABEL} observation {method}")
            else:
                tree[method] = observation

        report = (work / "controlled.trx").read_bytes()
        receipt["trxHash"] = digest(report)
        cleaned, repeated = projection(report, app)
        retain("controlled.trx", cleaned)
        job.gaps.update(f"{LABEL} duplicate result {uid}" for uid in repeated)
        trx.project(job, LABEL, app, "mtp", ids, report)
        receipt["stage"] = "reconcile"
        for method, observation in tree.items():
            uids = [uid for uid in ids if rows[uid] == f"CheckTreeTests.{method}"]
            if len(uids) != 1 or (
                job.outcomes[LABEL].get(uids[0]) == ["passed"]
                and not settlement.matches(observation)
            ):
                job.gaps.add(f"{LABEL} observation {method}")
        assert not job.failures and not job.gaps, (code, job.failures, job.gaps)
        receipt["stage"] = "retention"
        assert digest(app.read_bytes()) == receipt["assemblyHash"]
        assert all(
            digest((folder / name).read_bytes()) == value
            for name, value in files.items()
        )
        if not dirty:
            receipt["stage"] = "checkout"
            if checkout() != (head, False):
                raise ValueError("Controlled checkout changed during execution")
            receipt["candidate"] = head
        receipt.update(passed=True, stage="complete")
    except Exception as exc:
        # Keep the failed stage and process status, never the stack or environment.
        receipt["error"] = type(exc).__name__
        if receipt["stage"] != "reconcile":
            job.gaps.add(f"{LABEL} {receipt['stage']}")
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
