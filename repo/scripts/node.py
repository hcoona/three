"""Verify pnpm members and the Vitest cases selected before execution."""

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

from . import assessment, node_diagnostics, node_execution
from .trace_input import unique

if TYPE_CHECKING:
    from .ci import Verdict

TEST = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")


def decode(data: bytes, source: str) -> object:
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"Invalid JSON in {source}: {exc}") from exc


def read_json(path: Path) -> object:
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ValueError(f"Cannot read {path}: {exc}") from exc
    return decode(data, str(path))


def test_files(root: Path) -> set[Path]:
    names = subprocess.check_output(
        [
            "git",
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            "*.test.*",
            "*.spec.*",
        ],
        cwd=root,
    )
    return {
        root / os.fsdecode(name)
        for name in names.split(b"\0")
        if TEST.search(os.fsdecode(name))
    }


def versions(root: Path, name: str = "node") -> list[str]:
    """Take the requested versions from the project, not the executable."""
    data = subprocess.check_output(
        ["mise", "ls", "--project", "--json", name], cwd=root
    )
    items = decode(data, "mise ls " + name)
    if not isinstance(items, list) or not items:
        raise ValueError(f"Declare {name} versions in mise.toml and lock them.")
    selected = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("version"), str):
            raise ValueError(f"Invalid {name} inventory.")
        version = item["version"]
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or version in selected:
            raise ValueError(f"Missing or duplicate {name} version: {version}")
        selected.append(version)
    return selected


def environment(root: Path, version: str) -> dict[str, str]:
    binary = subprocess.check_output(
        ["mise", "which", f"--tool=node@{version}", "node"], cwd=root, text=True
    ).strip()
    if not Path(binary).is_file():
        raise ValueError(f"Missing Node {version}.")
    path = os.pathsep.join([str(Path(binary).parent), os.environ["PATH"]])
    from .ci import worker_environment

    env = {**worker_environment(), "CI": "true", "PATH": path}
    manager = subprocess.check_output(
        ["mise", "which", "pnpm"], cwd=root, text=True
    ).strip()
    found = shutil.which("pnpm", path=path)
    if not found or not Path(manager).is_file() or not Path(found).samefile(manager):
        raise ValueError("Member PATH does not select the project's pnpm.")
    actual = subprocess.check_output(
        ["node", "--version"], cwd=root, env=env, text=True
    ).strip()
    if actual != f"v{version}":
        raise ValueError(f"Expected Node {version}, got {actual}.")
    return env


def required(root: Path) -> bool:
    return (root / "pnpm-workspace.yaml").exists() or bool(test_files(root))


def members(root: Path, listing: object) -> list[Path]:
    """Use pnpm's own resolution; never treat the workspace as a member."""
    if not isinstance(listing, list):
        raise ValueError("Expected pnpm workspace list.")
    found: set[Path] = set()
    for entry in listing:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError("Missing pnpm project path.")
        path = Path(entry["path"])
        if (
            path in found
            or not path.is_relative_to(root)
            or path.resolve() != path
            or str(path) != entry["path"]
        ):
            raise ValueError(f"Unexpected pnpm project: {path}")
        found.add(path)
    found.discard(root)
    if not found:
        raise ValueError("No pnpm members selected.")
    return sorted(found)


def ambiguous_case_file(relative: Path) -> bool:
    # The first :: separates the file from the native title.
    return "::" in relative.as_posix() + ":"


def selected_cases(owner: Path, listing: object) -> tuple[set[Path], list[str]]:
    selected: set[Path] = set()
    expected = []
    if not isinstance(listing, list):
        raise ValueError("Expected a Vitest list.")
    for item in listing:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("file"), str)
            or not isinstance(item.get("name"), str)
            or not item["name"]
        ):
            raise ValueError("Invalid Vitest discovery entry.")
        path = Path(item["file"])
        relative = path.relative_to(owner / "tests")
        if ".." in relative.parts or not relative.parts or str(path) != item["file"]:
            raise ValueError("Test outside the owner's test directory.")
        if ambiguous_case_file(relative):
            raise ValueError("Ambiguous Vitest file name.")
        selected.add(path)
        expected.append(f"{relative.as_posix()}::{item['name']}")

    return selected, expected


def compare(
    owner: Path, listing: object, report: object, verdict: Verdict, name: str
) -> set[Path]:
    """Join the dynamic list to reporter output by file and nested case name."""
    selected, expected = selected_cases(owner, listing)
    if not isinstance(report, dict) or not isinstance(report.get("testResults"), list):
        raise ValueError("Missing Vitest results.")
    foreign = False
    observed = []
    titles: dict[str, str] = {}
    malformed = False
    for file in report["testResults"]:
        if not isinstance(file, dict) or not isinstance(file.get("name"), str):
            malformed = True
            continue
        try:
            file["name"].encode("utf-8")
        except UnicodeEncodeError:
            malformed = True
            continue
        path = Path(file["name"])
        if (
            not path.is_relative_to(owner / "tests")
            or ".." in path.parts
            or str(path) != file["name"]
            or path == owner / "tests"
        ):
            foreign = True
            malformed = True
            continue
        relative = path.relative_to(owner / "tests").as_posix()
        if path not in selected:
            verdict.gaps.add(f"{name} {relative}")
        if file.get("status") == "failed":
            verdict.failures.add(f"{name} {relative}")
            if file.get("message"):
                node_diagnostics.record(
                    verdict,
                    name,
                    "file",
                    relative,
                    node_diagnostics.describe(owner, relative, [file["message"]]),
                )
        elif file.get("status") != "passed":
            verdict.gaps.add(f"{name} {relative}")
        # This is a local file even when its case IDs cannot be encoded
        # unambiguously. Keep the file failure and its own diagnostic.
        if ambiguous_case_file(Path(relative)):
            malformed = True
            if file.get("status") == "failed" and not file.get("message"):
                node_diagnostics.record(
                    verdict, name, "file", relative, {"detail": "unavailable"}
                )
            continue
        assertions = file.get("assertionResults")
        if not isinstance(assertions, list):
            malformed = True
            assertions = []
        failed_case = False
        for case in assertions:
            match case:
                case {
                    "title": str(title),
                    "ancestorTitles": list(parts),
                    "status": str(status),
                } if all(isinstance(p, str) for p in parts):
                    item = relative + "::" + " > ".join([*parts, title])
                case _:
                    malformed = True
                    continue
            try:
                item.encode("utf-8")
            except UnicodeEncodeError:
                malformed = True
                continue
            # Vitest flattens both a literal "a > b" and b under a to
            # the same discovery name. Only the reporter knows the leaf.
            if not title or titles.setdefault(item, title) != title:
                titles[item] = ""
                malformed = True
            observed.append((item, status))
            if status == "failed":
                failed_case = True
                node_diagnostics.record(
                    verdict,
                    name,
                    "assertion",
                    item,
                    node_diagnostics.describe(
                        owner, relative, case.get("failureMessages")
                    ),
                )
        if (
            file.get("status") == "failed"
            and not file.get("message")
            and not failed_case
        ):
            node_diagnostics.record(
                verdict, name, "file", relative, {"detail": "unavailable"}
            )
    # An aggregate can include failures from foreign files. Those
    # cannot implicate this suite. Keep the attributable rows above.
    if not foreign and report.get("success") is False:
        verdict.failures.add(name)
    elif report.get("success") is not True:
        verdict.gaps.add(name)
    verdict.node_titles[name] = titles
    verdict.ledger.refer(name, titles)
    verdict.coverage(name, expected, observed)
    if malformed:
        verdict.gaps.add(name + " invalid Vitest result")
    return selected


def check_types(
    owner: Path, files: set[Path], verdict: Verdict, label: str, output: str
) -> None:
    """Only the type checker knows its effective input set after extends/imports."""
    listed = set()
    for line in output.splitlines():
        if Path(line).is_absolute():
            listed.add(Path(line))
        else:
            print(line)
    verdict.inputs[label] = sorted(path.relative_to(owner).as_posix() for path in files)
    for path in files:
        relative = path.relative_to(owner).as_posix()
        if path not in listed:
            verdict.gaps.add(f"{label} {relative}")
            continue
        source = path.read_text(encoding="utf-8-sig")
        if re.search(r"(?m)^\s*//\s*@ts-nocheck\b", source) or (
            path.suffix in {".js", ".jsx", ".mjs", ".cjs"}
            and not source.startswith("// @ts-check\n")
        ):
            verdict.gaps.add(f"{label} unchecked {relative}")


STEPS = ("lint", "typecheck", "test", "build", "test:delivery")


def prepare(
    root: Path,
    version: str,
    env: dict[str, str],
    request: dict[str, str],
    setup: dict,
    verdict: Verdict,
) -> dict:
    """Read the actual tools and pnpm roster inside this disposable clone."""
    tools = {}
    for executable in ("node", "pnpm"):
        value = subprocess.check_output(
            [executable, "--version"], cwd=root, env=env, text=True
        ).strip()
        if executable == "node":
            if value != "v" + version:
                raise ValueError(f"Different Node version in clone: {value}")
            value = version
        if not value:
            raise ValueError("Missing Node tool version.")
        tools[executable] = node_execution.program(executable, value, env)
    runtime = {
        "checkout": str(root),
        "invocation": root.name.removeprefix("checkout-"),
        "candidate": request["candidate"],
        "attempt": request["attempt"],
        **tools,
    }
    verdict.ledger.node_runtimes.setdefault(
        version, assessment.digest(assessment.encode(runtime))
    )
    setup["runtime"] = runtime
    if tools["pnpm"]["version"] != verdict.tools.get("pnpm"):
        raise ValueError("Missing or mismatched project pnpm version.")

    def setup_exit(stage: str, code: int) -> None:
        # Do not turn a failed setup process into an unissued script exit.
        setup[stage + "Exit"] = code
        if code:
            label = f"node {version} {stage}"
            verdict.failures.add(label)
            node_diagnostics.record(verdict, label, "setup", "", {"detail": "job-log"})
            raise ValueError(f"pnpm {stage} exited {code}.")

    install = subprocess.run(
        ["pnpm", "install", "--frozen-lockfile"], cwd=root, env=env
    )
    setup_exit("install", install.returncode)
    result = subprocess.run(
        ["pnpm", "-r", "list", "--depth", "-1", "--json"],
        cwd=root,
        env=env,
        stdout=subprocess.PIPE,
    )
    setup_exit("members", result.returncode)
    selected = members(root, decode(result.stdout, "pnpm list"))
    return {"runtime": runtime, "paths": selected}


def direct_delivery(owner: Path, script: str) -> str | None:
    """Request a file binding only for a literal invocation of a present file."""
    direct = re.fullmatch(r"node (?:\./)?(tests/[a-zA-Z0-9._/-]+)", script)
    if not direct or {"", ".", ".."}.intersection(direct[1].split("/")):
        return None
    path = owner / direct[1]
    try:
        present = path.is_file() and path.resolve(strict=True) == path
    except OSError:
        # Do not prevent the package's own command from reporting a failure.
        return None
    return direct[1] if present else None


def verify(
    root: Path,
    work: Path,
    verdict: Verdict,
    version: str,
    env: dict[str, str],
    *,
    tool: tuple[Path, str] | None,
    request: dict[str, str],
) -> None:
    """Run only inside a disposable checkout. Seal every member before dispatch."""
    if not (root / "pnpm-workspace.yaml").is_file():
        raise ValueError("Node tests require pnpm-workspace.yaml.")
    missing = test_files(root)
    setup: dict = {"discovery": {}}
    verdict.node_setup[version] = setup
    prepared = prepare(root, version, env, request, setup, verdict)
    runtime = prepared["runtime"]
    paths = prepared["paths"]
    names = [path.relative_to(root).as_posix() for path in paths]
    verdict.expansion.members[version] = names.copy()
    roster: list[dict] = []
    manifests = {}
    for member, owner in zip(names, paths, strict=True):
        name = f"node {version} {member}"
        with verdict.checking(name):
            data = (owner / "package.json").read_bytes()
            manifest = decode(data, "package.json")
            if not isinstance(manifest, dict) or not isinstance(
                scripts := manifest.get("scripts", {}), dict
            ):
                raise ValueError("Invalid package scripts.")
            files = sorted(
                p.relative_to(owner).as_posix()
                for p in missing
                if p.is_relative_to(owner / "tests")
            )
            if files and "typecheck" not in scripts:
                verdict.gaps.add(f"{name} typecheck")
            steps = [step for step in STEPS if step in scripts]
            verdict.expansion.commands[name] = steps.copy()
            manifests[member] = scripts
            roster.append(
                {
                    "path": member,
                    "manifestHash": hashlib.sha256(data).hexdigest(),
                    "steps": steps,
                    "tests": files,
                }
            )

    setup["members"] = roster
    work.mkdir(parents=True)
    with (work.parent / "roster.json").open("x", encoding="utf-8") as stream:
        json.dump({"runtime": runtime, "members": roster}, stream)
    for index, source in enumerate(roster):
        member = source["path"]
        owner = root / member
        directory = work / str(index)
        directory.mkdir()
        for step in source["steps"]:
            label = f"node {version} {member} {step}"
            with verdict.checking(label):
                script = manifests[member][step]
                if not isinstance(script, str) or not script.strip():
                    raise ValueError("Invalid member script.")
                order: dict = {
                    "runtime": runtime,
                    "member": member,
                    "step": step,
                    "manifestHash": source["manifestHash"],
                    "cases": [],
                    "listingHash": "",
                    "files": source["tests"] if step == "typecheck" else [],
                }
                listing = None
                step_tool = tool
                if step == "test":
                    if script != "vitest run":
                        raise ValueError("Expected test script: vitest run")
                    listing, digest, encodable = discover(
                        owner, directory, env, setup, member, verdict, label
                    )
                    _, cases = selected_cases(owner, listing)
                    verdict.select(label, cases)
                    if (
                        not encodable
                        or not cases
                        or len(set(cases)) != len(cases)
                        or verdict.selections.get(label) != cases
                    ):
                        # No qualifying order. Still observe unique failures
                        # in the native run, just as with a missing supervisor.
                        verdict.gaps.add(label + " selection")
                        step_tool = None
                    order.update(cases=cases.copy(), listingHash=digest)
                elif step == "test:delivery":
                    # The supervisor verifies this claim against the actual manifest.
                    verdict.inputs[label] = []
                    if delivery := direct_delivery(owner, script):
                        order["deliveryFile"] = delivery
                        verdict.inputs[label] = [member + "/" + delivery]
                    verdict.ledger.inputs.setdefault(
                        label,
                        assessment.digest(assessment.encode(verdict.inputs[label])),
                    )
                output = node_execution.dispatch(
                    verdict, label, owner, directory, env, order, step_tool
                )
                if step == "test" and output is not None:
                    selected = compare(
                        owner,
                        listing,
                        report_data(output, verdict, label),
                        verdict,
                        label,
                    )
                    if verdict.node_executions[label]["admitted"]:
                        missing.difference_update(selected)
                if order["files"] and output is not None:
                    check_types(
                        owner,
                        {owner / f for f in order["files"]},
                        verdict,
                        label,
                        output.decode("utf-8"),
                    )
    for path in missing:
        verdict.gaps.add(
            f"node {version} selection {path.relative_to(root).as_posix()}"
        )


def discover(
    owner: Path,
    work: Path,
    env: dict[str, str],
    setup: dict,
    member: str,
    verdict: Verdict,
    label: str,
) -> tuple[list, str, bool]:
    selection = work / "cases.json"
    # Static parsing misses tests registered by helpers, including doctests.
    process = subprocess.run(
        ["pnpm", "exec", "vitest", "list", "--no-static-parse", f"--json={selection}"],
        cwd=owner,
        env=env,
    )
    setup["discovery"][member] = process.returncode
    if process.returncode:
        failure = label + " discovery"
        verdict.failures.add(failure)
        node_diagnostics.record(
            verdict, failure, "discovery", "", {"detail": "job-log"}
        )
        raise ValueError(f"Vitest discovery exited {process.returncode}.")
    raw = node_execution.observe(selection)
    if raw is None:
        raise ValueError("Missing Vitest list.")
    digest = hashlib.sha256(raw).hexdigest()
    verdict.ledger.node_listings.setdefault(label, digest)
    listing = decode(raw, "Vitest list")
    if not isinstance(listing, list):
        raise ValueError("Expected a Vitest list.")
    # A JavaScript string can contain an unpaired surrogate. It must
    # not veto diagnostics for a different case, or become a new ID
    # by encoding with replacement.
    usable = []
    for row in listing:
        if (
            isinstance(row, dict)
            and isinstance(row.get("file"), str)
            and isinstance(row.get("name"), str)
        ):
            try:
                row["file"].encode("utf-8")
                row["name"].encode("utf-8")
            except UnicodeEncodeError:
                continue
            path = Path(row["file"])
            if path.is_relative_to(owner / "tests") and ambiguous_case_file(
                path.relative_to(owner / "tests")
            ):
                continue
        usable.append(row)
    return usable, digest, len(usable) == len(listing)


def report_data(data: bytes, verdict: Verdict, label: str) -> object:
    """Ambiguous fields cannot contribute. Keep unrelated case findings."""

    def fields(pairs: list[tuple[str, object]]) -> dict:
        result = {}
        for key, value in pairs:
            if key in result:
                verdict.gaps.add(label + " duplicate Vitest field")
                value = None
            result[key] = value
        return result

    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=fields)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Invalid Vitest results.") from exc
