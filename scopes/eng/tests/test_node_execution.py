"""ENG-011: use the real CLI, Git and process boundary with deterministic member tools."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT, install_tool

ENG = ROOT / "scopes/eng"
STEPS = ["lint", "typecheck", "test", "build", "test:delivery"]
VERSION = "26.0.0"
FILE = "tests/example.test.ts"
ITEM = "example.test.ts::first"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
        cwd=root,
        text=True,
    ).strip()


def member(root: Path, steps: list[str] = STEPS) -> Path:
    owner = root / "reader"
    (owner / "tests").mkdir(parents=True)
    (root / "pnpm-workspace.yaml").write_text("packages: [reader]\n")
    (root / "input").write_text("committed")
    (owner / FILE).touch()
    (owner / "tests/consumer.mjs").touch()
    manifest = {
        "scripts": {
            key: {"test": "vitest run", "test:delivery": "node tests/consumer.mjs"}.get(
                key, "command"
            )
            for key in steps
        }
    }
    (owner / "package.json").write_text(json.dumps(manifest))
    return owner


def programs(work: Path, version: str = VERSION, fault: str = "") -> dict[str, str]:
    folder = work / "native programs"
    folder.mkdir(exist_ok=True)
    for name in ("node", "pnpm"):
        target = folder / name
        if not target.exists():
            target.write_bytes(
                b"#!/usr/bin/env python3\n"
                + (ENG / "tests/fixtures/Member.py.in").read_bytes()
            )
            target.chmod(0o700)
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GIT_", "CI_", "PYTEST_"))
    }
    return {
        **env,
        "PATH": str(folder)
        + os.pathsep
        + str(Path(sys.executable).parent)
        + os.pathsep
        + env["PATH"],
        "VERSION": version,
        "CALLS": str(work / "calls"),
        "FAULT": fault,
        "CI": "true",
    }


def calls(work: Path) -> list:
    log = work / "calls"
    return (
        [json.loads(line) for line in log.read_text().splitlines()]
        if log.exists()
        else []
    )


def setup(
    work: Path,
    tool: Path,
    step: str = "test",
    *,
    plain: bool = False,
    algorithm: str = "sha1",
) -> tuple[dict, dict]:
    work.mkdir(exist_ok=True)
    token = uuid.uuid4().hex
    root = work / ("checkout-" + token)
    root.mkdir()
    git(root, "init", "-q", "--object-format=" + algorithm)
    owner = member(root)
    git(root, "add", ".")
    git(root, "commit", "-qm", "test: Prepare Member")
    directory = work / "reports/0"
    directory.mkdir(parents=True)
    listing = json.dumps([{"file": str(owner / FILE), "name": "first"}]).encode()
    (directory / "cases.json").write_bytes(listing)
    runtime: dict = {
        "checkout": str(root),
        "candidate": git(root, "rev-parse", "HEAD"),
        "attempt": "current",
        "invocation": token,
    }
    env = programs(work)
    for name, version in (("node", VERSION), ("pnpm", "12.0.0")):
        path = work / "native programs" / name
        runtime[name] = {
            "path": str(path),
            "version": version,
            "digest": sha(path.read_bytes()),
        }
    member_row = {
        "path": "reader",
        "tests": [] if plain else [FILE],
        "steps": STEPS,
        "manifestHash": sha((owner / "package.json").read_bytes()),
    }
    (work / "roster.json").write_text(
        json.dumps({"runtime": runtime, "members": [member_row]})
    )
    order = {
        "runtime": runtime,
        "member": "reader",
        "step": step,
        "tool": str(tool),
        "assemblyHash": sha(tool.read_bytes()),
        "manifestHash": member_row["manifestHash"],
        "files": member_row["tests"] if step == "typecheck" else [],
        "cases": [ITEM] if step == "test" else [],
        "listingHash": sha(listing) if step == "test" else "",
    }
    return order, env


def execute(
    order, env, *, installed=None, entry=None, stderr=subprocess.PIPE, data=None
):
    return subprocess.run(
        [
            *([installed] if installed else ["dotnet", entry or order["tool"]]),
            "execute",
            "node",
        ],
        cwd=Path(order["runtime"]["checkout"]) / "reader",
        env=env,
        stdout=subprocess.PIPE,
        stderr=stderr,
        input=json.dumps(order).encode() if data is None else data,
        timeout=60,
    )


@pytest.mark.tlc
def test_node_oracle(eng_assembly: Path, tmp_path: Path):
    output = tmp_path / "scenarios"
    expect_states(
        run_tlc(
            ENG,
            tmp_path,
            "NodeOracle",
            "NodeOracle",
            trace=output,
            participants=(ROOT / "repo",),
        ),
        148,
        branches=1,
    )
    remaining = {
        "lint",
        "build",
        "delivery",
        "types",
        "plain",
        "test",
        "failed",
        "noOutput",
        "failedMissing",
        "badLog",
        "runtime",
        "pnpm",
        "manifest",
        "listing",
        "checkout",
        "tool",
        "launch",
    }
    for row in output.read_text().splitlines():
        kind, ran, failed, complete = json.loads("[" + row[2:-2] + "]")
        remaining.remove(kind)
        step = {
            "types": "typecheck",
            "plain": "typecheck",
            "delivery": "test:delivery",
            "build": "build",
            "lint": "lint",
        }.get(kind, "test")
        work = tmp_path / kind
        order, env = setup(work, eng_assembly, step, plain=kind == "plain")
        root = Path(order["runtime"]["checkout"])
        env["FAULT"] = kind if kind not in ("build", "types") else ""
        if kind == "manifest":
            with (root / "reader/package.json").open("a") as stream:
                stream.write(" ")
        if kind == "listing":
            order["cases"] = ["example.test.ts::other"]
        if kind == "checkout":
            tree = git(root, "rev-parse", "HEAD^{tree}")
            other = git(root, "commit-tree", tree, "-m", "same tree")
            git(root, "update-ref", "HEAD", other)
        if kind == "tool":
            order["assemblyHash"] = "0" * 64
        if kind == "pnpm":
            with (work / "native programs/pnpm").open("a") as stream:
                stream.write("\n")
        if kind == "badLog":
            with Path("/dev/full").open("wb") as full:
                result = execute(order, env, stderr=full.fileno())
        else:
            result = execute(order, env)
        answer = json.loads(result.stdout)
        receipt = answer.get("nodeExecution", {})
        commands = [args for _, _, _, args in calls(work) if args[0] == "run"]
        assert (
            len(commands),
            int(receipt.get("nativeExit", 0) != 0),
            int(answer["status"] != "incomplete" and bool(receipt)),
        ) == (ran, failed, complete), (kind, answer)
        assert result.returncode == int(not complete or failed)
        if kind == "launch":
            assert (work / "reports/0/test.started").exists()
            assert not (work / "native programs/pnpm").stat().st_mode & 0o111
            assert receipt["order"] == order and "nativeExit" not in receipt
            assert answer["status"] == "incomplete"
        if ran:
            assert receipt["order"] == order and receipt["nativeExit"] == failed
            assert receipt["drained"] == (kind != "badLog")
            if step == "test":
                file = work / "reports/0/results.json"
                assert commands == [
                    ["run", "test", "--reporter=json", f"--outputFile={file}"]
                ]
                if kind not in ("noOutput", "failedMissing"):
                    assert receipt["outputHash"] == sha(file.read_bytes())
                else:
                    assert "outputHash" not in receipt
            elif kind == "types":
                assert commands == [
                    ["run", "typecheck", "--listFiles", "--pretty", "false"]
                ]
                assert (work / "reports/0/types.txt").read_text().strip() == str(
                    root / "reader" / FILE
                )
            else:
                assert commands == [["run", step]] and "outputHash" not in receipt
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault", ["TrustRuntime", "TrustNodeList", "ExitFirst", "AnyOutput"]
)
def test_node_fault(fault: str, tmp_path: Path):
    expect_invariant(
        run_tlc(ENG, tmp_path, "NodeOracle", fault, participants=(ROOT / "repo",)),
        "ExactStep",
    )


@pytest.mark.parametrize("algorithm", ["sha1", "sha256"])
def test_node_rejects_substitution(algorithm: str, tmp_path: Path, eng_assembly: Path):
    original, env = setup(tmp_path, eng_assembly, algorithm=algorithm)
    for fault in (
        "extra",
        "attempt",
        "unknown",
        "owner",
        "assembly",
        "duplicate",
        "truncated",
        "path",
        "files",
        "noCases",
        "prior",
    ):
        order = json.loads(json.dumps(original))
        if fault == "attempt":
            order["runtime"]["attempt"] = "stale"
        if fault == "prior":
            order["runtime"]["invocation"] = uuid.uuid4().hex
        if fault == "owner":
            order["member"] = "missing/../reader"
        if fault == "unknown":
            order["step"] = "publish"
        if fault == "assembly":
            order["tool"] += ".other"
        if fault == "files":
            order["files"] = [FILE]
        if fault == "noCases":
            order["cases"].clear()
        if fault == "path":
            order["runtime"]["node"]["path"] += "-other"
        if fault == "extra":
            order["command"] = "run build"
        data = json.dumps(order).encode()
        if fault == "duplicate":
            data = b'{"step":"lint",' + data[1:]
        if fault == "truncated":
            data = data[:-7]
        result = execute(original, env, data=data)
        assert result.returncode == 1 and "nodeExecution" not in json.loads(
            result.stdout
        ), fault
    assert not [r for r in calls(tmp_path) if r[3][0] == "run"]
    slot = tmp_path / "reports/0/test.started"
    # Test report freshness before occupying the launch slot. Either
    # guard must work when the other condition is absent.
    stale = slot.with_name("results.json")
    stale.write_bytes(b"old")
    assert execute(original, env).returncode == 1
    assert stale.read_bytes() == b"old" and not slot.exists()
    assert not [r for r in calls(tmp_path) if r[3][0] == "run"]
    stale.unlink()
    slot.touch()
    assert execute(original, env).returncode == 1
    assert not [r for r in calls(tmp_path) if r[3][0] == "run"]
    slot.unlink()
    result = execute(
        original, {**env, "FAULT": "long" if algorithm == "sha1" else "reverse"}
    )
    assert json.loads(result.stdout)["status"] == "ok" and result.returncode == 0
    assert result.stderr.count(bytes([1])) == result.stderr.count(bytes([2])) == 150000
    assert execute(original, env).returncode == 1
    assert len([r for r in calls(tmp_path) if r[3][0] == "run"]) == 1


def test_node_skips_non_executable_predecessors(eng_assembly: Path, tmp_path: Path):
    order, env = setup(tmp_path, eng_assembly)
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    env["PATH"] = str(ignored) + os.pathsep + env["PATH"]
    for name in ("node", "pnpm"):
        (ignored / name).write_text("not an executable")
        assert shutil.which(name, path=env["PATH"]) == order["runtime"][name]["path"]
    result = execute(order, env)
    assert result.returncode == 0, result
    assert json.loads(result.stdout)["nodeExecution"]["order"] == order
    assert sum(args[0] == "run" for _, _, _, args in calls(tmp_path)) == 1


def test_node_delivery_is_the_actual_invocation(eng_assembly: Path, tmp_path: Path):
    order, env = setup(tmp_path, eng_assembly, "test:delivery")
    order["deliveryFile"] = "tests/other.mjs"
    owner = Path(order["runtime"]["checkout"]) / order["member"]
    (owner / order["deliveryFile"]).touch()
    bad = execute(order, env)
    assert bad.returncode == 1 and "nodeExecution" not in json.loads(bad.stdout)
    assert not (tmp_path / "reports/0/test:delivery.started").exists()
    order["deliveryFile"] = "tests/consumer.mjs"
    good = execute(order, env)
    assert good.returncode == 0, good
    assert json.loads(good.stdout)["nodeExecution"]["order"] == order
    assert [a for _, _, _, a in calls(tmp_path) if a[0] == "run"] == [
        ["run", "test:delivery"]
    ]


def test_node_installed(tmp_path: Path):
    installed = install_tool(ROOT, tmp_path / "package", ENG / "src/eng.csproj", "eng")
    (assembly,) = installed.parent.rglob("eng.dll")
    order, env = setup(tmp_path / "member", assembly)
    result = execute(order, env, installed=installed)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert json.loads(result.stdout)["nodeExecution"]["order"] == order
