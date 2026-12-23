"""PLATFORM-008. One attempt's selected .NET targets, actual processes and TRX."""

import hashlib
import json
import subprocess
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING

from . import bootstrap, dotnet_setup, process_receipt, trx

if TYPE_CHECKING:
    from .ci import Verdict

type Tool = tuple[Path, str]


def order_for(project: dict, target: dict, cases: list[str]) -> dict:
    methods = target.get("methods", {})
    return deepcopy(
        {
            **{
                k: project[k]
                for k in (
                    "checkout",
                    "candidate",
                    "attempt",
                    "invocation",
                    "project",
                    "projectHash",
                    "host",
                )
            },
            **{
                k: target[k]
                for k in (
                    "framework",
                    "directory",
                    "assembly",
                    "targetHash",
                    "payloadHash",
                    "runner",
                )
            },
            "restoreHash": project["restore"]["hash"],
            "buildHash": target["build"]["hash"],
            "listCommand": target["listing"]["command"],
            "listingHash": target["listing"]["hash"],
            "methodsCommand": methods.get("command", []),
            "methodsHash": methods.get("hash", ""),
            "cases": cases,
        }
    )


def command(order: dict) -> list[str]:
    host = order["host"]["path"]
    assembly = order["assembly"]
    directory = order["directory"]
    if order["runner"] == "vstest":
        return [
            host,
            "vstest",
            assembly,
            "--Logger:trx;LogFileName=tests.trx",
            f"--ResultsDirectory:{directory}",
        ]
    return [
        host,
        assembly,
        "--results-directory",
        directory,
        "--report-trx",
        "--report-trx-filename",
        "tests.trx",
    ]


def dispatch(
    job: Verdict, name: str, work: Path, order: dict, tool: Tool | None
) -> None:
    from .ci import build_info, eng_payload

    if name in job.dotnet_executions:
        raise ValueError("Repeated .NET execution.")
    report = work / "tests.trx"
    marker = work / "test.started"
    if any(p.exists() or p.is_symlink() for p in (marker, report)):
        raise ValueError("Occupied .NET execution slot.")
    record: dict = {"order": order, "admitted": False}
    job.dotnet_executions[name] = record
    label = "eng " + name
    root = Path(order["checkout"])
    argv = command(order)
    process = None
    data = b""
    if tool:
        entry, selected = tool
        with job.checking(label):
            observed = build_info(entry)
            if observed != selected:
                raise ValueError("Changed job CLI before .NET execution.")
            job.inputs[label] = eng_payload(observed)
            order.update(tool=str(entry), assemblyHash=bootstrap.digest(entry))
            data = json.dumps(order).encode()
            dotnet_setup.write(work / "selection.json", data)
            process = subprocess.Popen(
                [order["host"]["path"], entry, "execute", "dotnet"],
                cwd=root,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            )
    reply = b""
    if process is None:
        # Only a definite pre-dispatch failure permits diagnostics.
        job.gaps.add(label)
        record["diagnostic"] = True
        marker.touch(exist_ok=False)
        job.exit(name, subprocess.run(argv, cwd=root).returncode)
    else:
        with job.checking(label):
            try:
                with process:
                    reply, _ = process.communicate(data)
            finally:
                if process.returncode is not None:
                    job.exit(label, process.returncode)
                    record["exit"] = process.returncode
    output = None
    with job.checking(name + " output"):
        if marker.is_symlink() or not marker.is_file():
            raise ValueError("Missing .NET dispatch marker.")
        output = dotnet_setup.read_output(report)
        record["observedHash"] = hashlib.sha256(output).hexdigest()
    if process is not None:
        with job.checking(label):
            process_receipt.receive(
                job,
                name,
                record,
                reply,
                output,
                operation="dotnet",
                required=True,
                command=argv,
                path=order["project"],
            )
    if not record["admitted"]:
        job.gaps.add(label)
    if output is not None and (
        process is None or process_receipt.attributable(record, marker, data)
    ):
        with job.checking(name + " TRX"):
            trx.project(
                job,
                name,
                Path(order["assembly"]),
                order["runner"],
                order["cases"],
                output,
            )


def complete(
    job: Verdict, name: str, setup: dict, target: dict, tool: Tool | None
) -> bool:
    from .ci import eng_payload

    if not tool or name not in job.dotnet_executions:
        return False
    entry, selected = tool
    payload = eng_payload(selected)
    record = job.dotnet_executions[name]
    order = order_for(setup, target, job.selections[name])
    order.update(
        tool=str(entry),
        assemblyHash=next(
            row.split("  ", 1)[0] for row in payload if row.endswith("  eng.dll")
        ),
    )
    receipt = record.get("receipt", {})
    code = receipt.get("nativeExit")
    label = "eng " + name
    return (
        target["listing"]["exit"] == 0
        and (target["runner"] == "mtp" or target["methods"]["exit"] == 0)
        and job.inputs.get(name) == target["inputs"]
        and record.get("admitted") is True
        and record["order"] == order
        and job.inputs.get(label) == payload
        and type(record["exit"]) is type(job.exits[label]) is int
        and record["exit"] == job.exits[label] == (1 if code else 0)
        and record["status"] == ("failed" if code else "ok")
        and type(code) is int
        and 0 <= code < 128
        and type(job.exits[name]) is int
        and code == job.exits[name]
        and receipt.get("drained") is True
        and receipt["command"] == command(order)
        and receipt["outputHash"] == record["observedHash"]
        and order["cases"]
        and set(order["cases"]) == job.outcomes[name].keys()
    )


def close(
    job: Verdict, root: Path, request: dict, tool: Tool | None, projects: set[str]
) -> None:
    """Close from the selected projects and restored frameworks, not received suites."""
    wanted = set()
    targets = set()
    for path in projects:
        setup = job.dotnet_setup.get(path, {})
        frameworks = job.expansion.frameworks.get(path, [])
        if (
            not frameworks
            or dotnet_setup.fingerprint(setup)
            != job.ledger.setups.get("native " + path)
            or setup.get("project") != path
            or setup.get("checkout") != str(root)
            or setup.get("candidate") != request["candidate"]
            or setup.get("attempt") != request["attempt"]
            or setup.get("host", {}).get("version") != job.tools.get("dotnet --version")
            or setup.get("restore", {}).get("exit") != 0
            or setup.get("frameworks") != frameworks
            or setup.get("targets", {}).keys() != set(frameworks)
        ):
            job.gaps.add("native " + path + " setup")
        for framework in frameworks:
            name = f"native {path} [{framework}]"
            targets.add(name)
            target = setup.get("targets", {}).get(framework, {})
            kind = job.expansion.builds.get(name)
            if (
                kind not in ("helper", "tests")
                or dotnet_setup.fingerprint(target) != job.ledger.setups.get(name)
                or target.get("kind") != kind
                or target.get("framework") != framework
                or target.get("build", {}).get("exit") != 0
            ):
                job.gaps.add(name + " build")
            if kind == "tests":
                wanted.add(name)
                try:
                    if not complete(job, name, setup, target, tool):
                        job.gaps.add("eng " + name)
                except KeyError, ValueError, TypeError:
                    job.gaps.add("eng " + name)
    for path in (job.dotnet_setup.keys() | job.expansion.frameworks.keys()) - projects:
        job.gaps.add("unexpected restore " + path)
    for extra in job.expansion.builds.keys() - targets:
        job.gaps.add(extra + " unexpected build")
    seen = job.dotnet_executions.keys() | {
        k.removeprefix("eng ")
        for k in job.exits
        if k.startswith(("native ", "eng native "))
    }
    for extra in seen - wanted:
        job.gaps.add(extra + " unexpected .NET execution")
