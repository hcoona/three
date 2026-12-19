"""Verify pnpm members and the Vitest cases selected before execution."""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .ci import Verdict

TEST = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")


def decode(data: bytes, source: str) -> object:
    try:
        return json.loads(data)
    except ValueError as exc:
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


def versions(root: Path) -> list[str]:
    """All Node versions selected by the project must be available."""
    data = subprocess.check_output(
        ["mise", "ls", "--project", "--json", "node"], cwd=root
    )
    items = decode(data, "mise ls node")
    if not isinstance(items, list) or not items:
        raise ValueError("Declare Node runtimes in mise.toml and lock them.")
    selected = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("version"), str):
            raise ValueError("Invalid Node runtime inventory.")
        version = item["version"]
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or version in selected:
            raise ValueError(f"Missing or duplicate Node version: {version}")
        selected.append(version)
    return selected


def environment(root: Path, version: str) -> dict[str, str]:
    binary = subprocess.check_output(
        ["mise", "which", f"--tool=node@{version}", "node"], cwd=root, text=True
    ).strip()
    if not Path(binary).is_file():
        raise ValueError(f"Missing Node {version}.")
    path = os.pathsep.join([str(Path(binary).parent), os.environ["PATH"]])
    env = {**os.environ, "CI": "true", "PATH": path}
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
        path = Path(entry["path"]).resolve()
        if path in found or not path.is_relative_to(root):
            raise ValueError(f"Unexpected pnpm project: {path}")
        found.add(path)
    found.discard(root)
    if not found:
        raise ValueError("No pnpm members selected.")
    return sorted(found)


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
        if ".." in relative.parts:
            raise ValueError("Test outside the owner's test directory.")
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
    if report.get("success") is False:
        verdict.failures.add(name)
    elif report.get("success") is not True:
        verdict.gaps.add(name)
    observed = []
    for file in report["testResults"]:
        if (
            not isinstance(file, dict)
            or not isinstance(file.get("name"), str)
            or not isinstance(file.get("assertionResults"), list)
        ):
            raise ValueError("Invalid Vitest file result.")
        relative = Path(file["name"]).relative_to(owner / "tests")
        if file.get("status") == "failed":
            verdict.failures.add(f"{name} {relative}")
        elif file.get("status") != "passed":
            verdict.gaps.add(f"{name} {relative}")
        for case in file["assertionResults"]:
            if (
                not isinstance(case, dict)
                or not isinstance(case.get("title"), str)
                or not isinstance(case.get("ancestorTitles"), list)
                or not all(isinstance(part, str) for part in case["ancestorTitles"])
                or not isinstance(case.get("status"), str)
            ):
                raise ValueError("Invalid Vitest assertion result.")
            title = " > ".join([*case["ancestorTitles"], case["title"]])
            observed.append((f"{relative.as_posix()}::{title}", case["status"]))
    verdict.coverage(name, expected, observed)
    return selected


def check_types(
    owner: Path, files: set[Path], verdict: Verdict, label: str, env: dict[str, str]
) -> None:
    """Only the type checker knows its effective input set after extends/imports."""
    result = subprocess.run(
        ["pnpm", "run", "typecheck", "--listFiles", "--pretty", "false"],
        cwd=owner,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    verdict.exit(label, result.returncode)
    listed = set()
    for line in result.stdout.splitlines():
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


def verify(
    root: Path, work: Path, verdict: Verdict, version: str, env: dict[str, str]
) -> None:
    """Run only inside a disposable checkout."""
    if not (root / "pnpm-workspace.yaml").is_file():
        raise ValueError("Node tests require pnpm-workspace.yaml.")
    missing = test_files(root)
    for command in (["node", "--version"], ["pnpm", "--version"]):
        subprocess.run(command, cwd=root, env=env, check=True)
    subprocess.run(
        ["pnpm", "install", "--frozen-lockfile"], cwd=root, env=env, check=True
    )
    projects = subprocess.check_output(
        ["pnpm", "-r", "list", "--depth", "-1", "--json"], cwd=root, env=env
    )
    selected = members(root, decode(projects, "pnpm list"))
    verdict.expansion.members[version] = [
        member.relative_to(root).as_posix() for member in selected
    ]
    for index, owner in enumerate(selected):
        name = f"node {version} {owner.relative_to(root).as_posix()}"
        with verdict.checking(name):
            manifest = read_json(owner / "package.json")
            if not isinstance(manifest, dict) or not isinstance(
                scripts := manifest.get("scripts", {}), dict
            ):
                raise ValueError("Invalid package scripts.")
            tests = {file for file in missing if file.is_relative_to(owner / "tests")}
            if tests and "typecheck" not in scripts:
                verdict.gaps.add(f"{name} typecheck")
            steps = [
                s
                for s in ("lint", "typecheck", "test", "build", "test:delivery")
                if s in scripts
            ]
            verdict.expansion.commands[name] = steps.copy()
            for step in steps:
                label = f"{name} {step}"
                with verdict.checking(label):
                    if step == "test":
                        if scripts[step] != "vitest run":
                            raise ValueError("Expected test script: vitest run")
                        missing.difference_update(
                            vitest(owner, work / str(index), verdict, label, env)
                        )
                    elif step == "typecheck" and tests:
                        check_types(owner, tests, verdict, label, env)
                    else:
                        if step == "test:delivery":
                            verdict.inputs[label] = [
                                (owner / arg).relative_to(root).as_posix()
                                for arg in scripts[step].split()
                                if arg.removeprefix("./").startswith("tests/")
                            ]
                        run = subprocess.run(["pnpm", "run", step], cwd=owner, env=env)
                        verdict.exit(label, run.returncode)
    for path in missing:
        verdict.gaps.add(
            f"node {version} selection {path.relative_to(root).as_posix()}"
        )


def vitest(
    owner: Path, work: Path, verdict: Verdict, label: str, env: dict[str, str]
) -> set[Path]:
    work.mkdir(parents=True)
    selection = work / "cases.json"
    report = work / "results.json"
    # Static parsing misses tests registered by helpers, including doctests.
    subprocess.run(
        [
            "pnpm",
            "exec",
            "vitest",
            "list",
            "--no-static-parse",
            f"--json={selection}",
        ],
        cwd=owner,
        env=env,
        check=True,
    )
    listing = read_json(selection)
    verdict.select(label, selected_cases(owner, listing)[1])
    result = subprocess.run(
        ["pnpm", "run", "test", "--reporter=json", f"--outputFile={report}"],
        cwd=owner,
        env=env,
    )
    verdict.exit(label, result.returncode)
    return compare(owner, listing, read_json(report), verdict, label)
