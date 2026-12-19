"""PLATFORM-006. Bind native member steps to the selected supervisor and runtime."""

import hashlib
import json
import shutil
import subprocess
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from . import bootstrap, node_diagnostics
from .trace_input import unique

if TYPE_CHECKING:
    from .ci import Verdict


@contextmanager
def prerequisites(verdict: Verdict, version: str | None = None) -> Generator[None]:
    """An unsuccessful tool or checkout probe did not run a member command."""
    name = f"node {version}" if version else "node selection"
    with verdict.checking(name):
        try:
            yield
        except subprocess.CalledProcessError as error:
            label = name + " prerequisite"
            if version:
                verdict.node_setup.setdefault(version, {})["prerequisiteExit"] = (
                    error.returncode
                )
            verdict.failures.add(label)
            node_diagnostics.record(
                verdict,
                label,
                "setup",
                "",
                {"detail": "job-log", "nativeExit": error.returncode},
            )
            raise ValueError(f"Prerequisite exited {error.returncode}.") from error


def program(name: str, version: str, env: dict[str, str]) -> dict[str, str]:
    path = shutil.which(name, path=env["PATH"])
    if not path or not Path(path).is_absolute():
        raise ValueError(f"Unavailable Node tool: {name}")
    return {"path": path, "version": version, "digest": bootstrap.digest(Path(path))}


def output_path(work: Path, order: dict) -> Path | None:
    if order["step"] == "test":
        return work / "results.json"
    if order["files"]:
        return work / "types.txt"
    return None


def observe(path: Path | None) -> bytes | None:
    if path is None:
        return None
    if path.is_symlink() or not path.is_file():
        raise ValueError("No regular Node result file.")
    data = path.read_bytes()
    if not data:
        raise ValueError("Empty Node result file.")
    return data


def receive(
    verdict: Verdict, label: str, record: dict, reply: bytes, output: bytes | None
) -> None:
    """Match the actual response and bytes used for projection, even on a failed command."""
    if not record["order"].get("tool") or not record["order"].get("assemblyHash"):
        raise ValueError("No selected tool for Node execution.")
    try:
        document = json.loads(reply.decode("utf-8"), object_pairs_hook=unique)
    except RecursionError as exc:
        raise ValueError("Invalid nested Node response.") from exc
    # Establish the subject before using even a failure. An outer
    # envelope error must neither discard its exit nor hide a conflict
    # between the receipt and the bytes actually supplied.
    match document:
        case {"nodeExecution": {"order": actual} as receipt} if (
            actual == record["order"]
        ):
            pass
        case _:
            raise ValueError("Missing or foreign Node receipt.")
    code = receipt.get("nativeExit")
    if type(code) is int:
        verdict.exit(label, code)
    if "receipt" in record:
        record["admitted"] = False
        raise ValueError("Repeated Node receipt.")
    status = document.get("status")
    diagnostics = document.get("diagnostics")
    if status in ("failed", "incomplete", "ok"):
        record["status"] = status
    facts: dict = {}
    if type(code) is int:
        facts["nativeExit"] = code
    if type(receipt.get("drained")) is bool:
        facts["drained"] = receipt["drained"]
    if (
        isinstance(digest := receipt.get("outputHash"), str)
        and len(digest) == 64
        and all(c in "0123456789abcdef" for c in digest)
    ):
        facts["outputHash"] = digest
    record["receipt"] = facts
    # An unusable seal leaves the same diagnostic evidence as a lost
    # answer. Only an attributable mismatch excludes the output itself.
    if (
        output is not None
        and "outputHash" in facts
        and facts["outputHash"] != hashlib.sha256(output).hexdigest()
    ):
        record["rejectedOutput"] = True
        raise ValueError("Different native output bytes.")
    required = record["order"]["step"] == "test" or bool(record["order"]["files"])
    expected = {"order", "nativeExit", "drained"}
    if required:
        expected.add("outputHash")
    if (
        document.keys() != {"nodeExecution", "status", "diagnostics"}
        or not isinstance(diagnostics, list)
        or receipt.keys() != expected
        or type(code) is not int
        or not 0 <= code < 128
        or receipt["drained"] is not True
        or (output is not None) != required
        or ("outputHash" in facts) != required
        or type(record.get("exit")) is not int
        or record["exit"] != int(bool(code))
        or status != ("failed" if code else "ok")
        or len(diagnostics) != int(bool(code))
        or not all(
            isinstance(d, dict)
            and d.get("code") == "node-failed"
            and d.get("path") == actual["member"]
            and isinstance(d.get("message"), str)
            for d in diagnostics
        )
    ):
        raise ValueError("Incomplete Node command or changed native output.")
    record["admitted"] = True


def diagnose(
    owner: Path, order: dict, artifact: Path | None, env: dict[str, str]
) -> int:
    """Independent work before any supervisor dispatch. Never an authorization."""
    args = ["pnpm", "run", order["step"]]
    if order["step"] == "test":
        args.extend(["--reporter=json", f"--outputFile={artifact}"])
    if order["files"] and artifact is not None:
        with artifact.open("xb") as output:
            return subprocess.run(
                [*args, "--listFiles", "--pretty", "false"],
                cwd=owner,
                env=env,
                stdout=output,
            ).returncode
    return subprocess.run(args, cwd=owner, env=env).returncode


def dispatch(
    verdict: Verdict,
    label: str,
    owner: Path,
    work: Path,
    env: dict[str, str],
    order: dict,
    tool: tuple[Path, str] | None,
) -> bytes | None:
    """One process, one immutable native snapshot. Never repeat a sent order."""
    from .ci import build_info, eng_payload

    if label in verdict.node_executions:
        raise ValueError(f"Repeated Node step: {label}")
    artifact = output_path(work, order)
    if artifact and (artifact.exists() or artifact.is_symlink()):
        raise ValueError("Use a fresh Node result path.")
    record: dict = {"order": order, "admitted": False}
    verdict.node_executions[label] = record
    process = None
    if tool:
        entry, selected = tool
        with verdict.checking("eng " + label):
            observed = build_info(entry)
            if observed != selected:
                raise ValueError(
                    "Selected CLI path or payload changed before Node use."
                )
            verdict.inputs["eng " + label] = eng_payload(observed)
            order.update(tool=str(entry), assemblyHash=bootstrap.digest(entry))
            process = subprocess.Popen(
                ["dotnet", entry, "execute", "node"],
                cwd=owner,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            )
    if process is None:
        # The request was not sent. Retain independent findings, not a second verdict.
        verdict.gaps.add("eng " + label)
        verdict.exit(label, diagnose(owner, order, artifact, env))
        return observe(artifact)

    reply = b""
    with verdict.checking("eng " + label):
        try:
            with process:
                reply, _ = process.communicate(json.dumps(order).encode())
        finally:
            if process.returncode is not None:
                record["exit"] = process.returncode
                verdict.exit("eng " + label, process.returncode)
    data = None
    with verdict.checking(label + " output"):
        data = observe(artifact)
    with verdict.checking("eng " + label):
        receive(verdict, label, record, reply, data)
    # No answer: a fresh, clone-specific output can still diagnose a
    # failure. Positive evidence of a different output excludes it.
    if not record["admitted"]:
        verdict.gaps.add("eng " + label)
    return None if record.get("rejectedOutput") else data


def close(
    verdict: Verdict, request: dict[str, str], tool: tuple[Path, str] | None
) -> None:
    """Same final join for test-node and CI, with no implicit plan locally."""
    from .ci import eng_payload

    wanted = set()
    matrix = verdict.expansion
    payload = eng_payload(tool[1]) if tool else []
    entry_hash = next(
        (r.split("  ", 1)[0] for r in payload if r.endswith("  eng.dll")), None
    )
    for version in verdict.node_versions:
        setup = verdict.node_setup.get(version, {})
        runtime = setup.get("runtime", {})
        members = matrix.members.get(version, [])
        if (
            not members
            or setup.get("installExit") != 0
            or setup.get("membersExit") != 0
            or runtime.get("attempt") != request["attempt"]
            or runtime.get("candidate") != request["candidate"]
            or runtime.get("node", {}).get("version") != version
            or not verdict.tools.get("pnpm")
            or runtime.get("pnpm", {}).get("version") != verdict.tools.get("pnpm")
            or [r["path"] for r in setup.get("members", [])] != members
        ):
            verdict.gaps.add(f"node {version} setup")
        for member in members:
            prefix = f"node {version} {member}"
            steps = matrix.commands.get(prefix)
            source = next(
                (m for m in setup.get("members", []) if m["path"] == member), None
            )
            if steps is None or not source or source["steps"] != steps:
                verdict.gaps.add(prefix + " commands")
                continue
            for step in steps:
                label = f"{prefix} {step}"
                wanted.add(label)
                record = verdict.node_executions.get(label, {})
                order = record.get("order", {})
                if (
                    record.get("admitted") is not True
                    or order.get("runtime") != runtime
                    or order.get("member") != member
                    or order.get("step") != step
                    or order.get("manifestHash") != source["manifestHash"]
                    or tool is None
                    or order.get("tool") != str(tool[0])
                    or order.get("assemblyHash") != entry_hash
                    or verdict.inputs.get("eng " + label) != payload
                    or record.get("exit") != verdict.exits.get("eng " + label)
                    or record.get("receipt", {}).get("nativeExit")
                    != verdict.exits.get(label)
                    or label not in verdict.exits
                    or "eng " + label not in verdict.exits
                    or (
                        step == "test"
                        and (
                            not order.get("cases")
                            or order.get("cases") != verdict.selections.get(label)
                            or set(order["cases"])
                            != verdict.outcomes.get(label, {}).keys()
                            or setup.get("discovery", {}).get(member) != 0
                        )
                    )
                    or (
                        step == "typecheck"
                        and (
                            order.get("files") != source["tests"]
                            or source["tests"]
                            and verdict.inputs.get(label) != source["tests"]
                        )
                    )
                ):
                    verdict.gaps.add("eng " + label)
                if label in verdict.failures and label not in verdict.node_diagnostics:
                    node_diagnostics.record(
                        verdict, label, "process", "", {"detail": "job-log"}
                    )
    for extra in (
        verdict.node_executions.keys()
        | {
            k.removeprefix("eng ")
            for k in verdict.exits
            if k.startswith(("node ", "eng node "))
        }
    ) - wanted:
        verdict.gaps.add(extra + " unexpected Node command")
    for version in verdict.node_setup.keys() - set(verdict.node_versions):
        verdict.gaps.add("unexpected Node setup " + version)
