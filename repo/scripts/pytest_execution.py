"""PLATFORM-005: join one eng worker batch to the sealed pytest selection."""

import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

from .trace_input import unique

if TYPE_CHECKING:
    from .ci import Verdict


FIRST = ("repository", "independent")
SECOND = ("models", "companion")
PEERS = ("independent", "companion")


def suite_for(slot: str, project: str) -> str:
    if slot == "isolated":
        return "python " + project
    return "models" if slot in PEERS else slot


def select(verdict: Verdict, project: str, cases: list) -> dict[str, list[str]]:
    """Bind both logical suites before dispatch, preserving discovery order."""
    shared = project == "."
    assignments: dict[str, list[str]] = (
        {"repository": [], "models": []} if shared else {"isolated": []}
    )
    logical: dict[str, list[str]] = {
        suite_for(slot, project): [] for slot in assignments
    }
    seen = set()
    for row in cases:
        if (
            not isinstance(row, list)
            or len(row) != 2
            or not all(isinstance(v, str) and v for v in row)
        ):
            raise ValueError("Invalid pytest case.")
        node, slot = row
        if node in seen or (slot not in assignments and not (shared and slot in PEERS)):
            raise ValueError(f"Ambiguous pytest assignment: {row}")
        seen.add(node)
        assignments.setdefault(slot, []).append(node)
        logical[suite_for(slot, project)].extend(
            f"{node} {p}" for p in ("setup", "call", "teardown")
        )
    for suite, phases in logical.items():
        print(f"{suite}: {len(phases) // 3} tests selected", flush=True)
        verdict.select(suite, phases)
        if not phases or verdict.selections.get(suite) != phases:
            verdict.gaps.add(suite + " selection")
    # Do not even start unqualified diagnostics for a partial late pair.
    if "companion" in assignments and not all(
        assignments.get(s) for s in FIRST + SECOND
    ):
        raise ValueError("A companion needs all four pytest slots.")
    return assignments


def document(data: bytes) -> dict:
    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except RecursionError as error:
        raise ValueError("Excessively nested pytest record.") from error
    if not isinstance(value, dict):
        raise ValueError("Expected an object from the pytest adapter.")
    return value


def start(
    root: Path, work: Path, order: dict, env: dict[str, str]
) -> subprocess.Popen[bytes] | None:
    """Only a definite exec failure permits diagnostics without eng."""
    try:
        return subprocess.Popen(
            ["dotnet", order["tool"], "execute", "pytest"],
            cwd=root,
            env={
                **env,
                "CI_PYTEST_WORK": str(work),
                "CI_PYTEST_PYTHON": sys.executable,
            },
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
    except OSError as error:
        # No order has been sent. Only the caller of communicate can
        # initiate dispatch, never retry after that boundary.
        print(f"Supervisor not started: {error}", flush=True)
        return None


def exchange(
    process: subprocess.Popen[bytes],
    packet: bytes,
    during_wait: Callable[[], None] | None,
) -> bytes:
    if during_wait is None:
        return process.communicate(packet)[0]

    # Only the transport crosses threads. Keep the mutable observations,
    # their seals and the .NET -> Node -> Ruby sequence on the calling thread.
    with ThreadPoolExecutor(max_workers=1) as pump:
        try:
            delivery = pump.submit(process.communicate, packet)
        except RuntimeError as error:
            # A child already exists. Its context closes the pipes and
            # reaps it. Never send another order to recover this exchange.
            raise ValueError("Cannot start pytest transport.") from error
        during_wait()
        return delivery.result()[0]


def matched(work: Path, order: dict, row: dict, phases: bytes) -> bool:
    """Check the delivered facts against the order and this invocation's files."""
    slot = row["slot"]
    directory = work / slot
    session = row.get("session")
    if (
        not isinstance(session, dict)
        or row.get("drained") is not True
        or row.get("gaps") != []
    ):
        return False
    code = row.get("exit")
    cases = session.get("cases")
    return (
        row.keys()
        == {
            "slot",
            "ticket",
            "exit",
            "session",
            "startedMs",
            "endedMs",
            "phaseHash",
            "configurationHash",
            "drained",
            "failed",
            "gaps",
        }
        and type(code) is int
        and type(row["startedMs"]) is int
        and type(row["endedMs"]) is int
        and 0 <= row["startedMs"] <= row["endedMs"]
        and type(row["failed"]) is bool
        and (code == 0 or row["failed"])
        and session.keys()
        == {"ticket", "runtime", "cases", "modules", "finish", "returned", "phaseHash"}
        and isinstance(session["modules"], list)
        and bool(session["modules"])
        and all(
            isinstance(path, str) and Path(path).is_absolute()
            for path in session["modules"]
        )
        and session["modules"] == sorted(set(session["modules"]))
        and session["ticket"] == row["ticket"]
        and session["runtime"] == order["runtime"]
        and isinstance(cases, list)
        and all(isinstance(node, str) for node in cases)
        and Counter(cases) == Counter(order["assignments"][slot])
        and (
            slot != "companion"
            or set(session["modules"])
            == {
                str(Path(order["checkout"]) / node.partition("::")[0]) for node in cases
            }
        )
        and type(session["finish"]) is int
        and type(session["returned"]) is int
        and session["finish"] == session["returned"] == code
        and session == document((directory / "session.json").read_bytes())
        and isinstance(row["configurationHash"], str)
        and session["phaseHash"]
        == row["phaseHash"]
        == hashlib.sha256(phases).hexdigest()
    )


def receive(verdict: Verdict, work: Path, record: dict, answer: bytes) -> None:
    """No result or process exit can create or repair the requested slots."""
    order = record["order"]
    if not order.get("tool") or not order.get("assemblyHash") or "workers" in record:
        raise ValueError("Missing tool selection or repeated delivery.")
    project = order["project"]
    expected = order["assignments"]
    response = document(answer)
    batch = response.get("execution")
    if (
        not isinstance(batch, dict)
        or batch.keys() != {"order", "workers"}
        or batch["order"] != order
        or not isinstance(batch["workers"], list)
    ):
        print("Invalid pytest execution:", response.get("diagnostics"), flush=True)
        raise ValueError("Missing or foreign pytest execution.")
    workers = batch["workers"]
    record["workers"] = workers
    record["status"] = response.get("status")
    record["closed"] = {}
    slots = {}
    failed = False
    complete = True
    for row in workers:
        if (
            not isinstance(row, dict)
            or not isinstance(slot := row.get("slot"), str)
            or row.get("ticket") != order["invocation"] + ":" + slot
        ):
            complete = False
            continue
        physical = "python " + project if slot == "isolated" else slot
        if slot not in expected:
            physical = "unexpected pytest worker " + slot
        if type(code := row.get("exit")) is int:
            verdict.exit(physical, code)
        if row.get("failed") is True:
            verdict.failures.add(physical)
            failed = True
        if slot in slots or slot not in expected:
            record["closed"].pop(slot, None)
            complete = False
            continue
        slots[slot] = row
        try:
            phases = (work / slot / "phases.jsonl").read_bytes()
            if matched(work, order, row, phases):
                verdict.verified_phases[row["ticket"]] = phases
                record["closed"][slot] = {
                    key: row[key] for key in ("phaseHash", "configurationHash")
                }
                continue
        except (OSError, ValueError) as error:
            print(f"{physical}: {error}", flush=True)
        print(f"{physical}: incomplete session: {row.get('gaps')}", flush=True)
        verdict.gaps.add(physical + " session")
        complete = False

    if not complete or slots.keys() != expected.keys():
        raise ValueError("Incomplete pytest worker closure.")
    if project == "." and any(
        slots[first]["endedMs"] > slots[second]["startedMs"]
        for first in slots.keys() & set(FIRST)
        for second in slots.keys() & set(SECOND)
    ):
        raise ValueError("Overlapping pytest waves.")
    diagnostics = response.get("diagnostics")
    if (
        response.keys() != {"execution", "diagnostics", "status"}
        or record["exit"] != int(failed)
        or record["status"] != ("failed" if failed else "ok")
        or not isinstance(diagnostics, list)
        or len(diagnostics) != sum(row["failed"] for row in workers)
        or not all(
            isinstance(d, dict)
            and d.get("code") == "pytest-failed"
            and d.get("message")
            for d in diagnostics
        )
    ):
        raise ValueError("Inconsistent pytest execution status.")
    record["admitted"] = True
    label = "pytest execution" if project == "." else "pytest execution " + project
    verdict.ledger.admit(label, workers)


def observations(
    verdict: Verdict, work: Path, record: dict, configs: set[Path], used: set[Path]
) -> None:
    """Preserve current phase findings even on an interrupted handoff."""
    order = record["order"]
    root = Path(order["checkout"])
    reports: dict[str, list[str]] = defaultdict(list)
    links = record["configurations"] = {}
    for slot, nodes in order["assignments"].items():
        suite = suite_for(slot, order["project"])
        rows = reports[suite]
        expected = set(nodes)
        ticket = order["invocation"] + ":" + slot
        directory = work / slot
        calls = set()
        closure = record.get("closed", {}).get(slot)
        snapshot = verdict.verified_phases.pop(ticket, None)
        live = None
        with verdict.checking(f"pytest phases {slot} {order['project']}"):
            live = (directory / "phases.jsonl").read_bytes()
        if snapshot is not None and live != snapshot:
            verdict.gaps.add(f"{slot} {order['project']} changed phase journal")
            record["admitted"] = False
        if closure and (
            snapshot is None
            or hashlib.sha256(snapshot).hexdigest() != closure["phaseHash"]
        ):
            verdict.gaps.add(f"{slot} {order['project']} missing verified phases")
            record["admitted"] = False
            closure = None
        # Even deletion of the whole journal cannot erase a verified
        # failure. With no closure, retain current ticketed diagnostics.
        data = snapshot if snapshot is not None else live
        if data is not None:
            for number, line in enumerate(data.splitlines(), 1):
                try:
                    row = document(line)
                    if (
                        row.keys() != {"ticket", "node", "phase", "status", "child"}
                        or row["ticket"] != ticket
                    ):
                        raise ValueError("Foreign phase")
                    node, phase, status, child = (
                        row["node"],
                        row["phase"],
                        row["status"],
                        row["child"],
                    )
                    if (
                        not all(isinstance(v, str) for v in (node, phase, status))
                        or type(child) is not bool
                    ):
                        raise ValueError("Invalid phase")
                    if node not in expected:
                        if status == "failed":
                            verdict.failures.add(f"{suite} {node} {phase}")
                        raise ValueError("Wrong partition")
                    if not child and phase == "call":
                        calls.add(node)
                    rows.append(json.dumps([node, phase, status, child]))
                except ValueError:
                    verdict.gaps.add(
                        f"{slot} {order['project']} invalid phase {number}"
                    )
        report = directory / "tlc.jsonl"
        with verdict.checking("TLC configuration report"):
            data = report.read_bytes() if report.exists() else b""
            if closure is None:
                continue
            if hashlib.sha256(data).hexdigest() != closure["configurationHash"]:
                record["admitted"] = False
                raise ValueError("TLC journal changed after worker closure.")
            for number, line in enumerate(data.splitlines(), 1):
                try:
                    value = json.loads(line)
                except ValueError, RecursionError:
                    verdict.gaps.add(f"{slot} invalid TLC observation {number}")
                    continue
                match value:
                    case [str(actual), str(name), str(case)] if (
                        actual == ticket and case in calls
                    ):
                        path = Path(name)
                    case _:
                        verdict.gaps.add(f"{slot} unbound TLC observation {number}")
                        continue
                item = case + " call"
                if (
                    slot == "repository"
                    or not path.is_absolute()
                    or item not in verdict.selections.get(suite, [])
                ):
                    verdict.gaps.add(f"{slot} unselected TLC observation {case}")
                    continue
                if path in configs:
                    used.add(path)
                    key = path.relative_to(root).as_posix()
                    links.setdefault(slot, []).append([key, case])
                    verdict.model_cases.setdefault(key, []).append((suite, item))
    project = order["project"]
    label = "pytest execution" if project == "." else "pytest execution " + project
    verdict.ledger.refer(label, links)
    for suite, rows in reports.items():
        verdict.pytest_coverage(suite, verdict.selections.get(suite, []), rows)


def diagnose(
    verdict: Verdict, work: Path, order: dict, command: list[str], env: dict[str, str]
) -> None:
    """Only before dispatch, without a selected tool. Never qualifies a batch."""
    # Keep the existing serial diagnostic order unless a companion
    # requires both predecessors first.
    assignments = order["assignments"]
    for slot in FIRST + SECOND if "companion" in assignments else assignments:
        nodes = assignments[slot]
        if not nodes:
            continue
        project = order["project"]
        name = "python " + project if slot == "isolated" else slot
        with verdict.checking(name):
            directory = work / slot
            directory.mkdir()
            (directory / "assigned.json").write_text(
                json.dumps(nodes), encoding="utf-8"
            )
            worker = {
                **env,
                "CI_PYTEST_REPORT": str(directory / "phases.jsonl"),
                "CI_PYTEST_TICKET": order["invocation"] + ":" + slot,
            }
            if slot != "repository":
                worker["CI_TLC_REPORT"] = str(directory / "tlc.jsonl")
            args = (
                []
                if slot == "isolated"
                else ["-m", "not tlc" if slot == "repository" else "tlc"]
            )
            result = subprocess.run(
                [
                    *command,
                    *args,
                    "-o",
                    f"cache_dir={directory / 'cache'}",
                    "--basetemp",
                    str(directory / "tmp"),
                ],
                cwd=Path(order["checkout"]) / project,
                env=worker,
            )
            verdict.exit(name, result.returncode)
