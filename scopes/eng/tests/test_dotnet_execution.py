"""ENG-012: run the actual supervisor with controlled physical inputs."""

import hashlib
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT, install_tool

ENG = ROOT / "scopes/eng"
PROJECT = "scopes/eng/tests/Eng.Tests/Eng.Tests.csproj"


def digest(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def environment(base: Path, fault=""):
    path = base / "host/dotnet"
    path.parent.mkdir(parents=True)
    path.write_bytes(
        b"#!/usr/bin/env python3\n" + (ENG / "tests/fixtures/Dotnet.py.in").read_bytes()
    )
    path.chmod(0o700)
    real = shutil.which("dotnet")
    assert real
    return {
        **os.environ,
        "PATH": str(path.parent) + os.pathsep + os.environ["PATH"],
        "REAL_HOST": real,
        "NET_FAULT": fault,
        "NET_LOG": str(base / "commands"),
    }


def git(root, *args):
    return subprocess.check_output(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
        cwd=root,
        text=True,
    ).strip()


def setup(base: Path, entry: Path, kind="vstest") -> tuple[dict, dict[str, str]]:
    base.mkdir()
    root = base / "working copy"
    root.mkdir()
    git(root, "init", "-q")
    project = root / PROJECT
    project.parent.mkdir(parents=True)
    project.write_text("<Project />\n")
    git(root, "add", ".")
    git(root, "commit", "-qm", "test: Prepare Target")
    env = environment(base, "absentFailed" if kind == "both" else kind)
    host = base / "host/dotnet"
    invocation = uuid.uuid4().hex
    home = base / ("project-" + invocation)
    work = home / "1"
    work.mkdir(parents=True)
    vs = kind != "mtp"
    app = home / "bin/net11.0/Same.dll"
    app.parent.mkdir(parents=True)
    dep = app.with_name("Price.dll")
    dep.write_bytes(b"library")
    app.write_bytes(b"eleven")
    sibling = home / "bin/net10.0/Same.dll"
    sibling.parent.mkdir()
    sibling.write_bytes(b"ten")
    shared = dict(
        MSBuildProjectFullPath=str(project),
        Configuration="Release",
        RestoreLockedMode="true",
        NETCoreSdkVersion="11.0.101",
        ArtifactsPath=str(home),
    )
    restore = {
        "Properties": dict(
            **shared, TargetFrameworks="net10.0;net11.0", TargetFramework=""
        )
    }
    build = {
        "Properties": dict(
            **shared,
            TargetFramework="net11.0",
            TargetPath=str(app),
            IsTestProject=str(kind != "helper"),
            UsingMSTestSdk="",
            IsTestingPlatformApplication="",
        ),
        "Items": {
            "PackageReference": [{"Identity": "xunit.runner.visualstudio"}]
            if vs
            else [],
            "Compile": [],
        },
    }
    (home / "restore.json").write_text(json.dumps(restore))
    (work / "build.json").write_text(json.dumps(build))
    (work / "payload.json").write_text(
        json.dumps({f.name: digest(f) for f in (app, dep)}, sort_keys=True)
    )
    methods = work / "names.txt"
    listing = work / "listing.txt"
    if vs:
        methods.write_text("Prices.Read\n")
        listing.write_text(
            "VSTest version 18.12.0 (x64)\n\nThe following Tests are available:\n    Prices.Read\n"
        )
    else:
        listing.write_text(json.dumps({"schemaVersion": 1, "tests": [{"uid": "id"}]}))
    order: dict = dict(
        checkout=str(root),
        candidate=git(root, "rev-parse", "HEAD"),
        attempt="one",
        invocation=invocation,
        directory=str(work),
        project=PROJECT,
        projectHash=digest(project),
        framework="net11.0",
        host=dict(path=str(host), digest=digest(host), version="11.0.101"),
        tool=str(entry),
        assemblyHash=digest(entry),
        restoreHash=digest(home / "restore.json"),
        buildHash=digest(work / "build.json"),
        assembly=str(app),
        targetHash=digest(app),
        payloadHash=digest(work / "payload.json"),
        runner="vstest" if vs else "mtp",
        listCommand=[str(host), "vstest", str(app), "--ListTests"]
        if vs
        else [str(host), str(app), "--list-tests", "json"],
        methodsCommand=[
            str(host),
            "vstest",
            str(app),
            "--ListFullyQualifiedTests",
            f"--ListTestsTargetPath:{methods}",
        ]
        if vs
        else [],
        listingHash=digest(listing),
        methodsHash=digest(methods) if vs else "",
        cases=["Prices.Read" if vs else "id"],
    )
    if kind == "framework":
        order["framework"] = "net10.0"
    if kind == "host":
        order["host"]["version"] = "11.0.100"
    if kind == "tool":
        order["assemblyHash"] = "0" * 64
    if kind == "checkout":
        git(root, "commit", "--allow-empty", "-qm", "test: Same Tree")
    if kind == "project":
        project.write_text("<Project/>")
    if kind == "runner":
        order["runner"] = "mtp"
    if kind == "listing":
        listing.write_text("other")
    if kind == "payload":
        dep.write_bytes(b"stale")
    if kind == "discovery":
        order["listCommand"][2] = str(sibling)
    if kind == "execution":
        order["assembly"] = str(sibling)
        order["targetHash"] = digest(sibling)
    if kind == "marker":
        (work / "test.started").touch()
    if kind == "report":
        (work / "tests.trx").write_text("prior")
    (work / "selection.json").write_bytes(json.dumps(order).encode())
    return order, env


def run(order, env, *, installed=None, stderr=subprocess.PIPE):
    command = [installed] if installed else [env["REAL_HOST"], order["tool"]]
    return subprocess.run(
        [*command, "execute", "dotnet"],
        env=env,
        cwd=order["checkout"],
        input=json.dumps(order).encode(),
        stdout=subprocess.PIPE,
        stderr=stderr,
        timeout=45,
    )


def calls(base):
    path = base / "commands"
    return (
        [json.loads(s) for s in path.read_text().splitlines()] if path.is_file() else []
    )


@pytest.mark.tlc
def test_dotnet_oracle(eng_assembly: Path, tmp_path: Path):
    output = tmp_path / "observations"
    expect_states(
        run_tlc(
            ENG,
            tmp_path,
            "DotnetOracle",
            "DotnetOracle",
            trace=output,
            participants=(ROOT / "repo",),
        ),
        120,
        branches=1,
    )
    remaining = set(
        "mtp vstest failed absent both interrupted badLog launch tool host checkout project framework runner payload listing discovery execution marker report helper".split()
    )
    for line in output.read_text().splitlines():
        kind, ran, failed, complete = json.loads("[" + line[2:-2] + "]")
        remaining.remove(kind)
        base = tmp_path / kind
        order, env = setup(base, eng_assembly, kind)
        work = Path(order["directory"])
        if kind == "badLog":
            with Path("/dev/full").open("wb") as stream:
                result = run(order, env, stderr=stream.fileno())
        else:
            result = run(order, env)
        doc = json.loads(result.stdout)
        reply = doc.get("dotnetExecution", {})
        actual = [(cwd, cmd) for cwd, cmd in calls(base) if cmd[1:] != ["--version"]]
        assert (
            len(actual),
            int(bool(reply.get("nativeExit"))),
            int(bool(reply) and doc["status"] != "incomplete"),
        ) == (ran, failed, complete), (kind, doc, actual)
        assert result.returncode == int(not complete or failed)
        if ran:
            assert reply["order"] == order and actual == [
                (order["checkout"], reply["command"])
            ]
            assert reply["drained"] == (kind != "badLog")
            assert "Native test" not in result.stdout.decode()
            if kind not in ("absent", "both"):
                assert reply["outputHash"] == digest(work / "tests.trx")
        elif kind == "launch":
            assert (work / "test.started").is_file() and "nativeExit" not in reply
        else:
            assert not reply
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize("fault", ["IgnoreTarget", "ReuseResult", "CloseOnExit"])
def test_dotnet_fault(tmp_path: Path, fault: str):
    expect_invariant(
        run_tlc(ENG, tmp_path, "DotnetOracle", fault, participants=(ROOT / "repo",)),
        "ExactTarget",
    )


@pytest.mark.parametrize(
    "fault", ["afterSeal", "linked", "host", "restore", "inner", "extra", "method"]
)
def test_target_substitution(tmp_path: Path, eng_assembly: Path, fault: str):
    order, env = setup(tmp_path / "target", eng_assembly)
    work = Path(order["directory"])
    if fault == "afterSeal":
        order["cases"].append("Prices.New")
    elif fault == "linked":
        (work / "tests.trx").symlink_to(tmp_path / "absent")
    elif fault == "host":
        with Path(order["host"]["path"]).open("a") as f:
            f.write("\n")
    elif fault == "restore":
        (work.parent / "restore.json").write_text("{}")
    elif fault == "inner":
        (work / "build.json").write_text("{}")
    elif fault == "extra":
        Path(order["assembly"]).with_name("Other.dll").touch()
    else:
        (work / "names.txt").write_text("Other")
    result = run(order, env)
    assert result.returncode == 1 and "dotnetExecution" not in json.loads(result.stdout)
    assert not (work / "test.started").exists()


def test_installed_dotnet_target(tmp_path: Path):
    installed = install_tool(
        ROOT, tmp_path / "install", Path("scopes/eng/src/eng.csproj"), "eng"
    )
    (assembly,) = installed.parent.rglob("eng.dll")
    order, env = setup(tmp_path / "target", assembly, "mtp")
    result = run(order, env, installed=installed)
    assert (
        result.returncode == 0
        and json.loads(result.stdout)["dotnetExecution"]["nativeExit"] == 0
    )
    assert run(order, env, installed=installed).returncode == 1
    assert (
        len([cmd for _, cmd in calls(tmp_path / "target") if "--report-trx" in cmd])
        == 1
    )


def test_original_target_path(tmp_path: Path, eng_assembly: Path):
    # The command, discoveries, hash and payload all agree on the other
    # executable. Only the independent inner build still says net11.
    base = tmp_path / "target"
    order, env = setup(base, eng_assembly)
    work = Path(order["directory"])
    other = work.parent / "bin/net10.0/Same.dll"
    order["assembly"] = str(other)
    order["targetHash"] = digest(other)
    order["listCommand"][2] = order["methodsCommand"][2] = str(other)
    (work / "payload.json").write_text(json.dumps({other.name: digest(other)}))
    order["payloadHash"] = digest(work / "payload.json")
    (work / "selection.json").write_bytes(json.dumps(order).encode())
    result = run(order, env)
    assert result.returncode == 1 and "dotnetExecution" not in json.loads(result.stdout)
    assert not (work / "test.started").exists() and not any(
        "--Logger:trx;LogFileName=tests.trx" in cmd for _, cmd in calls(base)
    )


def test_non_executable_predecessor(eng_assembly: Path, tmp_path: Path):
    order, env = setup(tmp_path / "target", eng_assembly)
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    (ignored / "dotnet").write_text("not an executable")
    env["PATH"] = str(ignored) + os.pathsep + env["PATH"]
    assert shutil.which("dotnet", path=env["PATH"]) == order["host"]["path"]
    result = run(order, env)
    assert (
        result.returncode == 0
        and json.loads(result.stdout)["dotnetExecution"]["command"][0]
        == order["host"]["path"]
    )
