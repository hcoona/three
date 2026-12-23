"""PLATFORM-009: freeze the observations, hand them off once and publish only that decision."""

import hashlib
import json
import subprocess
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from . import bootstrap
from .trace_input import unique

if TYPE_CHECKING:
    from .ci import Verdict


def encode(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("ascii")


def document(data: bytes) -> dict:
    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError) as error:
        raise ValueError("Unreadable assessment record.") from error
    if not isinstance(value, dict):
        raise ValueError("Missing assessment document.")
    return value


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class Ledger:
    """Commit at each producer boundary, not by copying the proposed final report."""

    commits: tuple[str, ...] = ()
    full_history: bool = False
    sections: dict[str, str] = field(default_factory=dict)
    expansion: dict[str, str] = field(default_factory=dict)
    tools: dict[str, str] = field(default_factory=dict)
    inputs: dict[str, str] = field(default_factory=dict)
    selections: dict[str, str] = field(default_factory=dict)
    outcomes: dict[str, str] = field(default_factory=dict)
    subtests: dict[str, str] = field(default_factory=dict)
    setups: dict[str, dict[str, str]] = field(default_factory=dict)
    references: dict[str, str] = field(default_factory=dict)
    deliveries: dict[str, str] = field(default_factory=dict)
    node_runtimes: dict[str, str] = field(default_factory=dict)
    node_listings: dict[str, str] = field(default_factory=dict)
    codes: dict[str, list[int]] = field(default_factory=dict)
    failures: set[str] = field(default_factory=set)
    gaps: set[str] = field(default_factory=set)

    def history(self, commits: list[str], full: bool) -> None:
        self.commits = tuple(commits)
        self.full_history = full

    def process(self, name: str, code: int) -> None:
        values = self.codes.setdefault(name, [])
        if code not in values:
            values.append(code)

    def admit(self, name: str, record: object) -> None:
        """Bind each verified native command record or pytest worker list at admission."""
        self.deliveries.setdefault(name, digest(encode(record)))

    def refer(self, name: str, links: dict) -> None:
        """Keep the exact projected links, including repeated observations without a route."""
        self.references.setdefault(name, digest(encode(links)))

    def seal(self, section: str, value: object) -> None:
        self.sections.setdefault(section, digest(encode(value)))

    def checkpoint(self, job: Verdict, stage: str) -> None:
        fields, parts = {
            "scope": (
                ("trace", "basisLinks", "decisionDeclarations", "plan", "impact"),
                ("commits",),
            ),
            "python": (("pytestExecutions", "subtests"), ("python",)),
            "dotnet": (
                ("dotnetSetup", "dotnetExecutions", "nativeLocations"),
                ("frameworks", "builds"),
            ),
            "node": (
                ("nodeSetup", "nodeExecutions", "nodeDiagnostics", "nodeTitles"),
                ("members", "commands", "nodeVersions"),
            ),
            "ruby": (("rubyExecutions",), ()),
            "links": (("requirements",), ()),
        }[stage]
        current = job.observations({})
        for key in fields:
            if key in current:
                self.seal(key, current[key])
        for key in parts:
            self.expansion.setdefault(key, digest(encode(current["expansion"][key])))
        for table, contents in ((self.inputs, job.inputs), (self.tools, job.tools)):
            for key, value in contents.items():
                if key not in table:
                    table[key] = digest(encode(value))
        self.failures.update(job.failures)
        self.gaps.update(job.gaps)

    def order(self, root: Path, request: dict[str, str], entry: Path) -> dict:
        return {
            "checkout": str(root),
            "request": request.copy(),
            "invocation": uuid.uuid4().hex,
            "tool": str(entry),
            "assemblyHash": bootstrap.digest(entry),
            "fullHistory": self.full_history,
            "commits": list(self.commits),
            "sections": self.sections,
            "expansion": self.expansion,
            "inputs": self.inputs,
            "tools": self.tools,
            "selections": self.selections,
            "outcomes": self.outcomes,
            "subtests": self.subtests,
            "references": self.references,
            "setups": self.setups,
            "deliveries": self.deliveries,
            "nodeRuntimes": self.node_runtimes,
            "nodeListings": self.node_listings,
            "codes": self.codes,
        }


def snapshot(job: Verdict, request: dict[str, str]) -> dict:
    data = job.observations(request.copy())
    findings = {
        "failures": sorted(job.ledger.failures | set(data.pop("failures"))),
        "gaps": sorted(job.ledger.gaps | set(data.pop("gaps"))),
    }
    data["findings"] = findings
    job.ledger.seal("findings", findings)
    return data


def deliver(directory: Path, binding: bytes, body: bytes, record: dict) -> bytes:
    """Do not run a second command after a missing or interrupted response."""
    from .ci import worker_environment

    order = record["order"]
    directory.mkdir()
    with (directory / "order.json").open("xb") as stream:
        stream.write(binding)
    process = subprocess.Popen(
        ["dotnet", order["tool"], "assess"],
        cwd=order["checkout"],
        env={**worker_environment(), "CI_ASSESS_WORK": str(directory)},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    try:
        with process:
            answer, _ = process.communicate(body)
    finally:
        if process.returncode is not None:
            record["exit"] = process.returncode
            print("Assessment exited", process.returncode, flush=True)
    return answer


def labels(value: object) -> set[str]:
    if (
        not isinstance(value, list)
        or not all(isinstance(v, str) and v for v in value)
        or len(set(value)) != len(value)
    ):
        raise ValueError("Invalid assessment findings.")
    return set(value)


def receive(
    directory: Path, binding: bytes, body: bytes, record: dict, answer: bytes
) -> dict:
    """Validate the handoff, never recompute a verdict from native data."""
    from .dotnet_setup import read_output

    if (
        read_output(directory / "order.json") != binding
        or not (directory / "assess.started").is_file()
        or (directory / "assess.started").is_symlink()
        or read_output(directory / "decision.json") + b"\n" != answer
    ):
        raise ValueError("Different or missing assessment delivery.")
    reply = document(answer)
    order = record["order"]
    match reply:
        case {
            "status": str(status),
            "diagnostics": list(diagnostics),
            "assessment": {
                "request": request,
                "invocation": ticket,
                "orderHash": seal,
                "evidenceHash": observed,
                "scopeKnown": bool(known),
                "passed": bool(passed),
                "checks": dict(checks),
                "failures": failed,
                "gaps": missing,
            } as decision,
        } if (
            len(reply) == 3
            and len(decision) == 9
            and request == order["request"]
            and ticket == order["invocation"]
            and seal == digest(binding)
            and observed == digest(body)
            and encode(order) == binding
        ):
            pass
        case _:
            raise ValueError("Invalid or foreign assessment.")
    failures = labels(failed)
    gaps = labels(missing)
    # Require a summary for each supplied process and suite. Only
    # the assessor can determine additional work owed by the plan.
    observations = document(body)
    summaries = {
        "scope",
        "collection",
        "bindings",
        "integrity",
        *order["codes"],
        *observations["selected"],
        *observations["outcomes"],
    }
    if not summaries <= checks.keys():
        raise ValueError("Missing assessment summaries.")
    sets = {"failures": set(), "gaps": set()}
    for check in checks.values():
        if not isinstance(check, dict) or check.keys() != sets.keys():
            raise ValueError("Invalid assessment summary.")
        for key, values in sets.items():
            values.update(labels(check[key]))
    expected = []
    if failures:
        expected.append("checks-failed")
    if gaps:
        expected.append("evidence-incomplete")
    findings = observations["findings"]
    if (
        sets["failures"] != failures
        or sets["gaps"] != gaps
        or not labels(findings["failures"]) <= failures
        or not labels(findings["gaps"]) <= gaps
        or (not known and not gaps)
        or passed != (status == "ok")
        or status != ("incomplete" if gaps else "failed" if failures else "ok")
        or type(record.get("exit")) is not int
        or record["exit"] != (0 if passed else 1)
        or len(diagnostics) != len(expected)
        or {
            d.get("code")
            for d in diagnostics
            if isinstance(d, dict) and isinstance(d.get("message"), str)
        }
        != set(expected)
    ):
        raise ValueError("Inconsistent assessment delivery.")
    return decision


def live(root: Path, request: dict[str, str], order: dict, selected: str) -> None:
    from .ci import build_info, check_checkout, incoming

    if request != order["request"] or build_info(Path(order["tool"])) != selected:
        raise ValueError("Changed assessment request or tool.")
    check_checkout(root, request["candidate"])
    commits, full = incoming(root, request["base"], request["head"])
    if (
        full != order["fullHistory"]
        or set(commits) != set(order["commits"])
        or len(commits) != len(order["commits"])
    ):
        raise ValueError("Changed incoming history at assessment use.")


def publish(
    root: Path,
    work: Path,
    job: Verdict,
    selected: str | None,
    request: dict[str, str],
    report: Path | None,
) -> int:
    from .ci import ENG_ENTRY, build_info, eng_payload

    record: dict = {"admitted": False}
    entry = work / ENG_ENTRY
    order = None
    with job.checking("assessment"):
        if not selected or build_info(entry) != selected:
            raise ValueError("Selected assessment tool unavailable.")
        job.inputs["eng build assessment"] = eng_payload(selected)
        job.ledger.inputs["eng build assessment"] = digest(
            encode(job.inputs["eng build assessment"])
        )
        order = job.ledger.order(root, request, entry)
    body = encode(snapshot(job, request))
    data = document(body)
    failures = data["findings"]["failures"]
    gaps = data["findings"]["gaps"]
    code = 1
    if order is not None and selected:
        binding = encode(order)
        record["order"] = order
        directory = work / ("assessment-" + order["invocation"])
        try:
            answer = deliver(directory, binding, body, record)
            decision = receive(directory, binding, body, record, answer)
            live(root, request, order, selected)
            if body != encode(snapshot(job, request)):
                raise ValueError("Changed evidence at assessment use.")
        except (
            OSError,
            ValueError,
            TypeError,
            RecursionError,
            subprocess.CalledProcessError,
        ) as error:
            print(f"assessment: {error}", flush=True)
            gaps = sorted(set(gaps) | {"assessment"})
        else:
            record.update(admitted=True, decision=decision)
            failures = decision["failures"]
            gaps = decision["gaps"]
            code = record["exit"]
    data.update(assessment=record, failures=failures, gaps=gaps)
    publication = encode(data) + b"\n"
    result = job.save(report, request, publication=publication)
    if (
        (report is not None and report != result)
        or result.is_symlink()
        or result.read_bytes() != publication
    ):
        raise ValueError("Changed evidence publication.")
    print(f"Evidence: {result}")
    print("Failures:", json.dumps(failures))
    print("Gaps:", json.dumps(gaps))
    return code
