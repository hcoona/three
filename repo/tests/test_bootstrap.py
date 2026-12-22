"""PLATFORM-002: independent native observations and launch decisions."""

import json
import os
import py_compile
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from repo.scripts import bootstrap, ci
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import (
    ROOT,
    copy_catalog_modules,
    copy_working_files,
    install_tool,
)

PROJECT = Path("scopes/eng/src/eng.csproj")
TASK = ["mise", "run", "--quiet", "--raw", "eng", "--"]


def checkout(root: Path) -> Path:
    copy_working_files(
        ROOT,
        root,
        "repo/scripts",
        "scopes/eng/src",
        ".editorconfig",
        ".gitignore",
        "mise.toml",
        "mise.lock",
        "pyproject.toml",
        "uv.lock",
        "global.json",
    )
    copy_catalog_modules(root)
    (root / "repo/repoCatalog.pkl").write_text(
        'amends "verification/catalog/Catalog.pkl"\n'
        "components {\n"
        '  ["scopes/eng"] { primaryProject = "src/eng.csproj" }\n'
        '  ["scopes/orders"] { primaryProject = "pyproject.toml" }\n'
        "}\n"
    )
    caller = root / "scopes/orders/sub directory"
    caller.mkdir(parents=True)
    (caller.parent / "pyproject.toml").write_text("[project]\nname = 'Order.Tools'\n")
    (caller / "file $ with spaces.txt").write_text("business")
    git(root, "config", "user.name", "Bootstrap probe")
    git(root, "config", "user.email", "probe@example.invalid")
    git(root, "add", ".")
    git(root, "commit", "-qm", "test: Register a Reader")
    return caller


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True)


def instrument(tmp: Path) -> dict[str, str]:
    # Observe actual subprocess arguments outside the launcher. Do not
    # replace dotnet, the CLI or the child environment with a test double.
    (tmp / "sitecustomize.py").write_text(
        """import json, os, pathlib, sys
def record(event, args):
    if event == "subprocess.Popen":
        with pathlib.Path(__file__).with_name("calls").open("a") as log:
            print(json.dumps([os.fsdecode(v) for v in args[1]]), file=log)
        if len(args[1]) > 1 and pathlib.Path(args[1][1]).name == "eng.dll":
            if pathlib.Path(__file__).with_name("no-launch").exists():
                raise PermissionError("Launch prevented")
sys.addaudithook(record)
"""
    )
    return {
        **os.environ,
        "PYTHONPATH": str(tmp),
        "MISE_TRUSTED_CONFIG_PATHS": str(tmp),
        "XDG_CACHE_HOME": str(tmp / "cache"),
        "PATH": str(tmp / "old/tools") + os.pathsep + os.environ["PATH"],
    }


def test_checkout_bootstrap(
    git_worktree: Path, tmp_path: Path, eng_assembly: Path
) -> None:
    root = git_worktree
    caller = checkout(root)
    env = instrument(tmp_path)
    env.pop("VIRTUAL_ENV", None)
    calls = tmp_path / "calls"
    query = ("context", "file $ with spaces.txt")
    verify = ("verify", "catalog", "--include-scopes")
    broken = False

    def invoke(
        cwd: Path, *args: str, builds: int = 0, stop: bytes = b"", edited: bool = False
    ) -> Path:
        calls.unlink(missing_ok=True)
        result = subprocess.run([*TASK, *args], cwd=cwd, env=env, capture_output=True)
        assert calls.exists(), result.stderr
        commands = [json.loads(row) for row in calls.read_text().splitlines()]
        native = [cmd[1:] for cmd in commands if Path(cmd[0]).stem == "dotnet"]
        assert sum(cmd[0] == "build" for cmd in native) == builds, (commands, result)
        assert all(cmd[0] not in {"tool", "pack", "run"} for cmd in native)
        assert all(Path(cmd[0]).stem != "eng" for cmd in commands)
        if not builds:
            for cmd in native:
                assert "-restore" not in cmd
                assert not any(arg.startswith("-target:") for arg in cmd)
        runs = [cmd for cmd in native if Path(cmd[0]).name == "eng.dll"]
        if stop:
            assert result.returncode and not result.stdout and stop in result.stderr, (
                result
            )
            assert len(runs) == int(stop == b"Launch prevented")
            return Path()
        (run,) = runs
        assert run[1:] == list(args)
        entry = Path(run[0])
        assert entry.is_absolute() and not entry.is_relative_to(root)
        if edited:
            assert result.returncode == 0, result
            assert json.loads(result.stdout)["context"]["owner"]["id"] == "order_tools"
            return entry
        direct = subprocess.run(
            ["dotnet", eng_assembly, *args], cwd=cwd, capture_output=True
        )
        assert result.returncode == direct.returncode, result
        assert result.stdout == direct.stdout, (result, direct)
        if args == verify:
            response = json.loads(result.stdout)
            if broken:
                assert response["status"] == "incomplete"
                assert response["diagnostics"][0]["code"] == "catalog-evaluation"
            else:
                assert response["status"] == "ok", response
                assert response["scopes"]
        # mise and build messages may frame the native diagnostic.
        assert direct.stderr in result.stderr, result
        return entry

    a = invoke(caller, *query, builds=1)
    assert a.is_file(), (
        "Expected a reusable checkout build. Check the project and lock against "
        "RECIPE in repo/scripts/bootstrap.py; see repo/docs/05-design/bootstrap.md#reuse-profile."
    )
    # Put a working same-version A on PATH after the cold start.
    old = install_tool(root, tmp_path / "old", PROJECT, "eng")
    assert shutil.which("eng", path=env["PATH"]) == str(old)
    for args in (("--help",), ("--", "bad option"), ("script-policy",), verify):
        assert invoke(caller, *args) == a
    (caller / query[1]).write_text("other business")
    git(root, "commit", "-qam", "test: Change Only Business Code")
    assert invoke(caller, *query) == a
    review = tmp_path / "other checkout"
    git(root, "worktree", "add", "-q", "--detach", str(review), "HEAD")
    other = review / caller.relative_to(root)
    catalog = review / "repo/repoCatalog.pkl"
    original = catalog.read_bytes()
    broken = True
    catalog.write_text("broken")
    assert invoke(other, *verify) == a
    broken = False
    catalog.write_bytes(original)
    assert invoke(other, *verify) == a

    reader = root / PROJECT.parent / "ProjectInspector.cs"
    source = reader.read_bytes()
    stamp = reader.stat()
    assert source.count(b'Replace(id, "-")') == 1
    reader.write_bytes(source.replace(b'Replace(id, "-")', b'Replace(id, "_")'))
    os.utime(reader, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert stamp.st_size == reader.stat().st_size
    assert stamp.st_mtime_ns == reader.stat().st_mtime_ns
    b = invoke(caller, *query, builds=1, edited=True)
    assert b != a and b.read_bytes() != a.read_bytes()
    assert invoke(caller, *query, edited=True) == b
    stale = subprocess.check_output(["eng", *query], cwd=caller, env=env)
    assert json.loads(stale)["context"]["owner"]["id"] == "order-tools"
    assert invoke(other, *query) == a
    reader.write_bytes(source)
    assert invoke(caller, *query) == a

    # Neither Git nor a top-level source glob sees this compiler input.
    ignored = reader.parent / "Nested/Ignored.cs"
    ignored.parent.mkdir()
    (root / ".git/info/exclude").write_text("Ignored.cs\n")
    ignored.write_text("#error ignored build input\n")
    git(root, "check-ignore", "-q", str(ignored))
    invoke(caller, *query, builds=1, stop=b"ignored build input")
    ignored.unlink()

    # Only the shared input changes. Keep A on PATH and in the cache.
    targets = root / "Directory.Build.targets"
    targets.write_text(
        '<Project><ItemGroup><Compile Remove="ProjectInspector.cs" />'
        '<Compile Include="$(MSBuildThisFileDirectory)repo/rule.in" />'
        "</ItemGroup></Project>"
    )
    rule = root / "repo/rule.in"
    rule.write_bytes(source)
    assert not invoke(caller, *query, builds=1).exists()
    rule.write_bytes(source.replace(b'Replace(id, "-")', b'Replace(id, "_")'))
    assert not invoke(caller, *query, builds=1, edited=True).exists()
    rule.unlink()
    targets.write_text(
        '<Project><Target Name="Drop" AfterTargets="Build">'
        '<Delete Files="$(TargetDir)Tomlyn.dll" /></Target></Project>'
    )
    invoke(caller, "--help", builds=1, stop=b"Tomlyn.dll")
    targets.unlink()

    lock = reader.with_name("packages.lock.json")
    good = lock.read_bytes()
    content = json.loads(good)
    content["dependencies"]["net11.0"]["Tomlyn"]["requested"] = "[1.*, )"
    mismatch = json.dumps(content)
    lock.write_text(mismatch)
    invoke(caller, *query, builds=1, stop=b"NU1004")
    assert lock.read_text() == mismatch
    lock.write_bytes(good)
    assert invoke(caller, *query) == a

    guard = tmp_path / "no-launch"
    guard.touch()
    invoke(caller, *query, stop=b"Launch prevented")
    guard.unlink()

    dependency = a.with_name("eng.deps.json")
    dependency.write_bytes(dependency.read_bytes() + b" ")
    invoke(caller, *query, stop=b"payload")
    assert subprocess.check_output(["eng", *query], cwd=caller, env=env) == stale
    (a.parent.parent / "receipt.json").write_bytes(b"{")
    invoke(caller, *query, stop=b"receipt.json")
    assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=root)


def test_launcher_ignores_timestamp_bytecode(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = git_worktree
    caller = checkout(root)
    env = instrument(tmp_path)
    env.pop("VIRTUAL_ENV", None)
    env.pop("PYTHONPYCACHEPREFIX", None)
    monkeypatch.setattr(sys, "pycache_prefix", None)
    recipe = root / "repo/scripts/bootstrap.py"
    warm = subprocess.check_output([*TASK, "--help"], cwd=caller, env=env)
    cache = tmp_path / "cache/eng"
    (receipt,) = cache.rglob("receipt.json")
    # Even if the task does not write bytecode, other consumers can.
    compiled = py_compile.compile(
        str(recipe),
        doraise=True,
        invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP,
    )
    assert compiled and Path(compiled).is_file()
    source = recipe.read_bytes()
    stamp = recipe.stat()
    assert source.count(b"-target:Build") == 1
    recipe.write_bytes(source.replace(b"-target:Build", b"-target:BadXX"))
    os.utime(recipe, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert (
        stamp.st_size == recipe.stat().st_size
        and stamp.st_mtime_ns == recipe.stat().st_mtime_ns
    )
    for command, cwd in (
        (TASK, caller),
        ([sys.executable, "-m", "repo.scripts", "--"], root),
    ):
        (tmp_path / "calls").unlink()
        result = subprocess.run(
            [*command, "--help"], cwd=cwd, env=env, capture_output=True
        )
        assert result.returncode and not result.stdout and b"BadXX" in result.stderr, (
            result
        )
        commands = [
            json.loads(line) for line in (tmp_path / "calls").read_text().splitlines()
        ]
        assert sum("-target:BadXX" in cmd for cmd in commands) == 1
        assert not any(Path(cmd[1]).name == "eng.dll" for cmd in commands)
        assert list(cache.rglob("receipt.json")) == [receipt]
    recipe.write_bytes(source)
    # A task that only isolates imports inside __main__ may have already
    # run cached entry code by the time the isolation takes effect.
    entry = recipe.with_name("__main__.py")
    py_compile.compile(
        str(entry),
        doraise=True,
        invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP,
    )
    stamp = entry.stat()
    code = entry.read_bytes()
    assert code.count(b"parents[2]") == 1
    entry.write_bytes(code.replace(b"parents[2]", b"parents[1]"))
    os.utime(entry, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    wrong = subprocess.run([*TASK, "--help"], cwd=caller, env=env, capture_output=True)
    assert (
        wrong.returncode
        and not wrong.stdout
        and b"Caller does not select" in wrong.stderr
    ), wrong
    entry.write_bytes(code)
    assert subprocess.check_output([*TASK, "--help"], cwd=caller, env=env) == warm
    assert list(cache.rglob("receipt.json")) == [receipt]

    # An unrelated native adapter is not part of the launch recipe.
    recipe.with_name("node_execution.py").unlink()
    assert subprocess.check_output([*TASK, "--help"], cwd=caller, env=env) == warm
    assert list(cache.rglob("receipt.json")) == [receipt]


def test_stale_entry_cannot_publish_a_stale_recipe(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = git_worktree
    caller = checkout(root)
    env = instrument(tmp_path)
    env.pop("VIRTUAL_ENV", None)
    env.pop("PYTHONPYCACHEPREFIX", None)
    monkeypatch.setattr(sys, "pycache_prefix", None)
    entry = root / "repo/scripts/__main__.py"
    recipe = entry.with_name("bootstrap.py")
    # Prime an older entry that relied on the ordinary import cache.
    current = entry.read_bytes()
    previous = (
        b"from pathlib import Path\nimport sys\nfrom . import bootstrap\n"
        b"sys.exit(bootstrap.launch(Path(__file__).resolve().parents[2], sys.argv[2:]))\n"
    )
    entry.write_bytes(previous.ljust(len(current)))
    for path in (entry, recipe):
        py_compile.compile(
            str(path),
            doraise=True,
            invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP,
        )
    for path, body in (
        (entry, current),
        (recipe, recipe.read_bytes().replace(b"-target:Build", b"-target:BadXX")),
    ):
        stamp = path.stat()
        assert stamp.st_size == len(body)
        path.write_bytes(body)
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    bare = [sys.executable, "-m", "repo.scripts", "--"]
    # No cleanup between calls: neither may publish or borrow a success.
    for command, cwd in ((bare, root), (TASK, caller)):
        result = subprocess.run(
            [*command, "--help"], cwd=cwd, env=env, capture_output=True
        )
        assert result.returncode and not result.stdout and b"BadXX" in result.stderr, (
            result
        )
        assert not list((tmp_path / "cache/eng").rglob("receipt.json"))


def test_runner_delimiter_only(git_worktree: Path) -> None:
    copy_working_files(ROOT, git_worktree, "repo/scripts")
    runner = [sys.executable, "-m", "repo.scripts"]
    for word in ("eng", "context", "verify"):
        result = subprocess.run([*runner, word], cwd=git_worktree, capture_output=True)
        assert result.returncode == 2 and b"invalid choice" in result.stderr
    wrong = subprocess.run(
        [*runner, "--", "--help"],
        cwd=git_worktree,
        capture_output=True,
        env={**os.environ, "MISE_ORIGINAL_CWD": str(ROOT)},
    )
    assert wrong.returncode and not wrong.stdout
    assert b"Caller does not select" in wrong.stderr


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault", ["AlwaysCompile", "TrustCacheEntry", "PublishFailedBuild", "TryPath"]
)
def test_bootstrap_fault(fault: str, tmp_path: Path) -> None:
    result = run_tlc(
        ROOT / "repo",
        tmp_path,
        "BootstrapOracle",
        fault,
        participants=(ROOT / "scopes/eng",),
    )
    expect_invariant(result, "ExactLaunch")


def write_store(work: Path, store: Path) -> None:
    assets = work / "eng/obj/eng/project.assets.json"
    assets.parent.mkdir(parents=True)
    assets.write_text(json.dumps({"packageFolders": {str(store): {}}}))


@pytest.mark.tlc
def test_bootstrap_oracle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    trace = tmp_path / "launches"
    result = run_tlc(
        ROOT / "repo",
        tmp_path,
        "BootstrapOracle",
        "BootstrapOracle",
        trace=trace,
        participants=(ROOT / "scopes/eng",),
    )
    expect_states(result, 33)
    transitions = {
        tuple(json.loads("[" + row[2:-2] + "]"))
        for row in trace.read_text().splitlines()
    }
    assert len(transitions) == 32
    vendor = tmp_path / "vendor.dll"
    vendor.write_bytes(b"dependency")
    attempts = []
    tool, effect = "", ""

    def sdk(command, **kwargs):
        # Control only the build process. Real directory, receipt and launch
        # selection, including the case where a failed build left an assembly.
        assert command[1] == "build" and kwargs["check"]
        attempts.append(tool)
        app = command[command.index("--output") + 1]
        app.mkdir()
        for name in ("eng.dll", "eng.deps.json", "eng.runtimeconfig.json"):
            (app / name).write_text(tool)
        if effect == "failed":
            raise subprocess.CalledProcessError(1, command)
        if effect == "missing":
            (app / "eng.dll").unlink()
        shutil.copyfile(vendor, app / vendor.name)
        items = {
            "ReferenceCopyLocalPaths": [
                {"FullPath": str(vendor), "DestinationSubPath": vendor.name}
            ],
            "MSBuildImportedProject": [],
            "ReferencePath": [],
            "Analyzer": [],
            "EditorConfigFiles": [],
            "Compile": [],
        }
        write_store(app.parents[1], tmp_path)
        native = {"Items": items, "Properties": {"AppHostSourcePath": ""}}
        (app.parents[1] / "resolved.json").write_text(json.dumps(native))
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(bootstrap, "nuget_store", lambda root, env: tmp_path)
    monkeypatch.setattr(subprocess, "run", sdk)

    def apply(cache: Path, requested: str, event: str) -> str:
        nonlocal tool, effect
        tool, effect = requested, event
        key = None if requested == "private" else requested
        work = cache / "scratch"
        work.mkdir()
        try:
            entry = bootstrap.acquire(ROOT, work, cache, key, {})
            return entry.read_text()
        except OSError, ValueError, subprocess.CalledProcessError:
            return "stop"
        finally:
            shutil.rmtree(work)

    for i, (prior, request, event, count, run, after) in enumerate(sorted(transitions)):
        cache = tmp_path / str(i)
        cache.mkdir()
        if prior != "empty":
            for ready in prior:
                assert apply(cache, ready, "ready") == ready
        if event == "damaged":
            (cache / request / "app" / vendor.name).write_text("changed")
        attempts.clear()
        selected = apply(cache, request, event)
        published = "".join(sorted(p.name for p in cache.iterdir())) or "empty"
        assert (attempts, selected, published) == ([request] * count, run, after), (
            prior,
            request,
            event,
        )


@pytest.mark.parametrize("schedule", ["interrupt", "other", "corrupt"])
def test_publication_boundary(
    schedule: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pause immediately before publication. Never consume a losing build."""
    cache = tmp_path / "cache"
    cache.mkdir()
    key = "same-input"
    external = tmp_path / "reference"
    external.write_bytes(b"reference")
    rename = Path.rename

    def start(name: str) -> Path:
        work = cache / name
        work.mkdir()
        return bootstrap.acquire(ROOT, work, cache, key, {})

    def build(root, work, env):
        entry = work / bootstrap.ENG_ENTRY
        entry.parent.mkdir(parents=True)
        entry.write_text(work.name)
        write_store(work, tmp_path)
        return entry, [str(external)]

    def publish(source, target):
        if target == cache / key and source.parent.name == "first":
            assert not target.exists()
            if schedule == "interrupt":
                raise InterruptedError("before rename")
            winner = start("second")
            assert winner.read_text() == "second"
            if schedule == "corrupt":
                winner.write_text("damaged")
        return rename(source, target)

    monkeypatch.setattr(bootstrap, "nuget_store", lambda root, env: tmp_path)
    monkeypatch.setattr(bootstrap, "build", build)
    monkeypatch.setattr(Path, "rename", publish)
    if schedule == "corrupt":
        with pytest.raises(ValueError, match="payload"):
            start("first")
        return
    if schedule == "interrupt":
        with pytest.raises(InterruptedError):
            start("first")
        assert not (cache / key).exists()
        entry = start("second")
    else:
        entry = start("first")
    assert entry.read_text() == "second"
    assert start("third") == entry
    external.write_bytes(b"different")
    with pytest.raises(ValueError, match="inputs"):
        start("fourth")


@pytest.mark.parametrize(
    ("selector", "failure"),
    [
        ("CompilerResponseFile", b"CS2007"),
        ("AppHostSourcePath", b"NETSDK1029"),
        ("RuntimeIdentifierGraphPath", b"MSB4018"),
        ("UserRuntimeConfig", b"MSB4018"),
        ("NuGetLockFilePath", b"NU1004"),
        ("packages.eng.lock.json", b"NU1004"),
    ],
)
def test_redirected_build_input(
    selector: str, failure: bytes, git_worktree: Path, tmp_path: Path
) -> None:
    """A constant path or property value does not pin its file's contents."""
    root = git_worktree
    caller = checkout(root)
    source = root / PROJECT.parent
    env = instrument(tmp_path)
    env.pop("VIRTUAL_ENV", None)
    external = tmp_path / "override.json"
    if selector == "CompilerResponseFile":
        reader = source / "ProjectInspector.cs"
        rule = 'normalized = PythonSeparators().Replace(id, "-").ToLowerInvariant();'
        alternate = rule.replace('"-"', '"_"')
        reader.write_text(
            reader.read_text().replace(
                rule, f"#if DIFFERENT_READER\n{alternate}\n#else\n{rule}\n#endif"
            )
        )
        external = tmp_path / "options.rsp"
        good, bad = "/define:DEFAULT_READER\n", "/deliberately_invalid_option\n"
    elif selector == "AppHostSourcePath":
        plan = tmp_path / "template.json"
        subprocess.run(
            [
                "dotnet",
                "msbuild",
                PROJECT,
                "-restore",
                "-p:RestoreLockedMode=true",
                f"-p:ArtifactsPath={tmp_path / 'plan'}",
                "-target:ResolveFrameworkReferences",
                "-getProperty:AppHostSourcePath,NETCoreSdkVersion",
                f"-getResultOutputFile:{plan}",
            ],
            cwd=root,
            check=True,
        )
        template = json.loads(plan.read_bytes())["Properties"]["AppHostSourcePath"]
        good, bad = Path(template).read_bytes(), b"not an apphost"
    elif selector == "RuntimeIdentifierGraphPath":
        rid = subprocess.check_output(
            [
                "dotnet",
                "msbuild",
                PROJECT,
                "-nologo",
                "-getProperty:NETCoreSdkRuntimeIdentifier",
            ],
            cwd=root,
            text=True,
        ).strip()
        alias = "probe-" + rid.rsplit("-", 1)[-1]
        env["AppHostRuntimeIdentifier"] = alias
        env["DOTNET_CLI_USE_MSBUILD_SERVER"] = "0"
        good = json.dumps({"runtimes": {alias: {"#import": [rid]}, rid: {}}})
        bad = "invalid"
    elif selector == "UserRuntimeConfig":
        good, bad = "{}\n", "{\n"
    else:
        if selector == "packages.eng.lock.json":
            external = source / selector
        good = (source / "packages.lock.json").read_text()
        invalid = json.loads(good)
        invalid["dependencies"]["net11.0"]["Tomlyn"]["requested"] = "[1.*, )"
        bad = json.dumps(invalid)
    if external.parent == tmp_path:
        env[selector] = str(external)

    def call():
        return subprocess.run(
            [*TASK, "context", "../pyproject.toml"],
            cwd=caller,
            env=env,
            capture_output=True,
        )

    external.write_bytes(good if isinstance(good, bytes) else good.encode())
    before = call()
    assert before.returncode == 0, before
    assert json.loads(before.stdout)["context"]["owner"]["id"] == "order-tools"
    if selector == "CompilerResponseFile":
        external.write_text("/define:DIFFERENT_READER\n")
        fresh = tmp_path / "reference"
        subprocess.run(
            [
                "dotnet",
                "build",
                PROJECT,
                "-c",
                "Release",
                "-p:RestoreLockedMode=true",
                "--artifacts-path",
                fresh,
                "--output",
                fresh / "app",
            ],
            cwd=root,
            env=env,
            check=True,
        )
        expected = subprocess.check_output(
            ["dotnet", fresh / "app/eng.dll", "context", "../pyproject.toml"],
            cwd=caller,
            env=env,
        )
        assert json.loads(expected)["context"]["owner"]["id"] == "order_tools"
        changed = call()
        assert changed.returncode == 0 and changed.stdout == expected, changed
    external.write_bytes(bad if isinstance(bad, bytes) else bad.encode())
    if selector == "RuntimeIdentifierGraphPath":
        fresh = tmp_path / "direct"
        control = subprocess.run(
            [
                "dotnet",
                "build",
                PROJECT,
                "--disable-build-servers",
                "-c",
                "Release",
                "-p:RestoreLockedMode=true",
                "--artifacts-path",
                fresh,
                "--output",
                fresh / "app",
            ],
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        assert control.returncode and b"ResolveAppHosts" in control.stdout, (
            control.stdout
        )
    blocked = call()
    assert blocked.returncode and not blocked.stdout, blocked
    assert failure in blocked.stderr, blocked
    assert not list((tmp_path / "cache/eng").rglob("receipt.json"))


def test_nonregular_receipt(git_worktree: Path, tmp_path: Path) -> None:
    env = instrument(tmp_path)
    env["MISE_ORIGINAL_CWD"] = str(checkout(git_worktree))
    command = [sys.executable, "-m", "repo.scripts", "--", "--help"]
    subprocess.run(command, cwd=git_worktree, env=env, check=True)
    (receipt,) = (tmp_path / "cache/eng").rglob("receipt.json")
    receipt.unlink()
    if os.name == "posix":
        os.mkfifo(receipt)
    else:
        receipt.mkdir()
    calls = tmp_path / "calls"
    calls.unlink()
    result = subprocess.run(
        command, cwd=git_worktree, env=env, capture_output=True, timeout=12
    )
    assert result.returncode and not result.stdout and b"receipt.json" in result.stderr
    # SDK property values can themselves contain the reference DLL name.
    commands = [json.loads(line) for line in calls.read_text().splitlines()]
    assert [command[:2] for command in commands] == [
        ["git", "rev-parse"],
        ["git", "rev-parse"],
        ["dotnet", "msbuild"],
        ["dotnet", "nuget"],
        ["dotnet", "nuget"],
    ]
    assert commands[-2][2:4] == ["config", "paths"]
    assert commands[-1][2:] == [
        "locals",
        "global-packages",
        "--list",
        "--force-english-output",
    ]


@pytest.mark.parametrize("mode", ["local", "job"])
def test_private_intermediates(
    mode: str, git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Output isolation alone permits a stale incremental compiler result."""
    root = git_worktree
    caller = checkout(root)
    source = root / PROJECT.parent / "ProjectInspector.cs"
    shared = (source.parent / "obj/forced") if mode == "job" else tmp_path / "fixed"
    monkeypatch.setenv("BaseIntermediateOutputPath", str(shared) + os.sep)
    env = instrument(tmp_path)
    query = ["context", "../pyproject.toml"]

    def reader(name: str) -> str:
        if mode == "job":
            work = tmp_path / name
            work.mkdir()
            if name == "bad":
                with pytest.raises(subprocess.CalledProcessError):
                    ci.build_eng(root, work)
                return "blocked"
            command = ["dotnet", ci.build_eng(root, work)]
        else:
            command = TASK
        result = subprocess.run(
            [*command, *query], cwd=caller, env=env, capture_output=True
        )
        if name == "bad":
            assert result.returncode and not result.stdout
            assert b"CS1029" in result.stderr
            return "blocked"
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)["context"]["owner"]["id"]

    stamp = source.stat()
    original = source.read_bytes()
    seen = [reader("initial")]
    source.write_bytes(original.replace(b'Replace(id, "-")', b'Replace(id, "_")'))
    os.utime(source, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert source.stat().st_size == stamp.st_size
    seen.append(reader("changed"))
    source.write_bytes(original + b"\n#error private build required\n")
    os.utime(source, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert seen == ["order-tools", "order_tools"]
    assert reader("bad") == "blocked"
    assert not shared.exists()


def test_job_owns_restore_and_output_paths(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = git_worktree
    checkout(root)
    outside = root / "unexpected"
    for name in (
        "IntermediateOutputPath",
        "MSBuildProjectExtensionsPath",
        "RestoreOutputPath",
        "OutDir",
        "BaseOutputPath",
    ):
        monkeypatch.setenv(name, str(outside / name) + os.sep)
    for name in (
        "GeneratedGlobalUsingsFile",
        "GeneratedAssemblyInfoFile",
        "TargetFrameworkMonikerAssemblyAttributesPath",
        "GeneratedMSBuildEditorConfigFile",
        "ProjectAssetsCacheFile",
        "ResolveAssemblyReferencesStateFile",
    ):
        monkeypatch.setenv(name, str(outside / name))
    outside.mkdir()
    monkeypatch.setenv("UseArtifactsIntermediateOutput", "false")
    monkeypatch.setenv("ProjectAssetsFile", str(outside / "project.assets.json"))
    work = tmp_path / "attempt"
    work.mkdir()
    assert ci.build_eng(root, work) == work / ci.ENG_ENTRY
    assert not list(outside.iterdir())
    assert not (root / PROJECT.parent / "obj").exists()
    assert (work / "eng/obj/eng/project.assets.json").is_file()
    assert (work / "eng/obj/eng/release/eng.dll").is_file()


def test_reject_per_file_redirect(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checkout(git_worktree)
    work = tmp_path / "job"
    work.mkdir()
    target = tmp_path / "misplaced.deps.json"
    monkeypatch.setenv("ProjectDepsFilePath", str(target))
    with pytest.raises(ValueError, match="ProjectDepsFilePath"):
        ci.build_eng(git_worktree, work)
    assert not target.exists()


def test_invalid_output_cannot_reuse_a_valid_selection(
    git_worktree: Path, tmp_path: Path
) -> None:
    caller = checkout(git_worktree)
    env = instrument(tmp_path)
    subprocess.run([*TASK, "--help"], cwd=caller, env=env, check=True)
    target = git_worktree / "outside.deps.json"
    env["ProjectDepsFilePath"] = str(target)
    result = subprocess.run([*TASK, "--help"], cwd=caller, env=env, capture_output=True)
    assert result.returncode and b"ProjectDepsFilePath" in result.stderr, result
    assert not target.exists() and not result.stdout


@pytest.mark.parametrize("mode", ["local", "job"])
def test_reference_assembly_is_private(
    mode: str, git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = git_worktree
    caller = checkout(root)
    destination = root / "repo/redirected.dll"
    monkeypatch.setenv("TargetRefPath", str(destination))
    if mode == "job":
        work = tmp_path / "direct"
        work.mkdir()
        ci.build_eng(root, work)
        assert not destination.exists()
        assert (work / "eng/obj/eng/release/ref/eng.dll").is_file()
    else:
        subprocess.run(
            [*TASK, "--help"], cwd=caller, env=instrument(tmp_path), check=True
        )
        assert not destination.exists()


def test_build_environment_is_not_the_command_environment(
    git_worktree: Path, tmp_path: Path
) -> None:
    root = git_worktree
    caller = checkout(root)
    env = instrument(tmp_path)
    env["OutsideRecipe"] = "present"
    project = root / PROJECT
    project.write_text(
        project.read_text().replace(
            "</Project>",
            """  <Target Name="CheckInputs" BeforeTargets="Build">
      <Error Condition="'$(OutsideRecipe)' != ''" Text="Inherited an undeclared input." />
  </Target>
</Project>""",
        )
    )
    program = project.with_name("Program.cs")
    source = program.read_text()
    program.write_text(
        source.replace(
            "var layout =",
            'Console.Error.WriteLine("caller=" + Environment.GetEnvironmentVariable("OutsideRecipe"));\n'
            "        var layout =",
        )
    )
    result = subprocess.run([*TASK, "--help"], cwd=caller, env=env, capture_output=True)
    assert result.returncode == 0 and b"caller=present" in result.stderr, result
    assert b"eng context" in result.stdout


def test_effective_nuget_config(
    git_worktree: Path, tmp_path: Path, eng_assembly: Path
) -> None:
    """Exercise the actual machine/user/project selection, not just project ancestors."""
    root = git_worktree
    checkout(root)
    if (ROOT / "nuget.config").exists():
        shutil.copyfile(ROOT / "nuget.config", root / "nuget.config")
    home = tmp_path / "user home"
    user = home / (".nuget/NuGet" if os.name != "nt" else "NuGet") / "NuGet.Config"
    user.parent.mkdir(parents=True)
    env = instrument(tmp_path)
    env.pop("NUGET_PACKAGES", None)
    env.update(
        HOME=str(home),
        USERPROFILE=str(home),
        APPDATA=str(home),
        DOTNET_CLI_HOME=str(home),
        DOTNET_NOLOGO="1",
        MISE_ORIGINAL_CWD=str(root),
    )
    # Point at the populated native store without copying a developer config.
    assets = eng_assembly.parents[1] / "obj/eng/project.assets.json"
    store = json.loads(assets.read_bytes())["project"]["restore"]["packagesPath"]
    package_config(user, Path(store))

    def run():
        return subprocess.run(
            [sys.executable, "-m", "repo.scripts", "--", "--help"],
            cwd=root,
            env=env,
            capture_output=True,
            timeout=90,
        )

    warm = run()
    assert warm.returncode == 0 and b"eng context" in warm.stdout, warm
    (receipt,) = (tmp_path / "cache/eng").rglob("receipt.json")

    blocked = tmp_path / "not a directory & file"
    blocked.touch()
    package_config(user, blocked)
    fresh = tmp_path / "control"
    reference = subprocess.run(
        [
            "dotnet",
            "build",
            PROJECT,
            "--disable-build-servers",
            "-p:RestoreLockedMode=true",
            "-c",
            "Release",
            "--artifacts-path",
            fresh,
            "--output",
            fresh / "app",
        ],
        cwd=root,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=90,
    )
    assert reference.returncode and b"error " in reference.stdout, reference
    (tmp_path / "calls").unlink()
    result = run()
    assert result.returncode and not result.stdout and b"error " in result.stderr, (
        result
    )
    assert [receipt] == list((tmp_path / "cache/eng").rglob("receipt.json"))
    assert not any(
        Path(json.loads(row)[1]).name == "eng.dll"
        for row in (tmp_path / "calls").read_text().splitlines()
    )

    package_config(user, Path(store))
    assert run().stdout == warm.stdout
    name = root / "scopes/eng/NuGet.Config"
    name.write_text("<configuration />")
    other = tmp_path / "compare"
    other.mkdir()
    entry, _ = bootstrap.build(root, other, env)
    actual = entry.parents[1] / "obj/eng/project.assets.json"
    selected = json.loads(actual.read_bytes())["project"]["restore"]["configFilePaths"]
    assert {user, name} <= set(map(Path, selected))
    assert Path(store) == bootstrap.nuget_store(root, bootstrap.build_environment(env))
    assert list(map(Path, selected)) == bootstrap.nuget_configs(
        root, bootstrap.build_environment(env)
    )
    added = bootstrap.input_key(root, tmp_path, env)
    assert added and added != receipt.parent.name
    name.unlink()
    assert bootstrap.input_key(root, tmp_path, env) == receipt.parent.name
    assert not (root / PROJECT.parent / "nuget.config").exists()


def package_config(file: Path, directory: Path) -> None:
    doc = ET.Element("configuration")
    settings = ET.SubElement(doc, "config")
    ET.SubElement(settings, "add", key="globalPackagesFolder", value=str(directory))
    ET.ElementTree(doc).write(file, encoding="utf-8")


def test_relative_store_across_worktrees(
    git_worktree: Path, tmp_path: Path, eng_assembly: Path
) -> None:
    """The same configuration bytes need not select the same package files."""
    root = git_worktree
    checkout(root)
    store_name = "store & packages"
    populated = tmp_path / store_name
    original = eng_assembly.parents[1] / "obj/eng/project.assets.json"
    spec = json.loads(original.read_bytes())
    source = Path(spec["project"]["restore"]["packagesPath"])
    for library in spec["libraries"].values():
        name = library["path"]
        shutil.copytree(source / name, populated / name)

    settings = root / "NuGet.Config"
    package_config(settings, Path("..") / store_name)
    assert b"&amp;" in settings.read_bytes()
    git(root, "add", settings.name)
    git(root, "commit", "-qm", "test: Select a Sibling Store")
    other = tmp_path / "another parent/checkout"
    git(root, "worktree", "add", "-q", "--detach", str(other), "HEAD")
    blocked = other.parent / store_name
    blocked.touch()
    assert (other / settings.name).read_bytes() == settings.read_bytes()

    env = instrument(tmp_path)
    env.pop("NUGET_PACKAGES", None)
    env.pop("VIRTUAL_ENV", None)
    command = [*TASK, "--help"]
    first = subprocess.run(command, cwd=root, env=env, capture_output=True)
    assert first.returncode == 0 and b"eng context" in first.stdout, first
    (receipt,) = (tmp_path / "cache/eng").rglob("receipt.json")

    fresh = tmp_path / "fresh"
    control = subprocess.run(
        [
            "dotnet",
            "build",
            PROJECT,
            "--disable-build-servers",
            "-p:RestoreLockedMode=true",
            "-c",
            "Release",
            "--artifacts-path",
            fresh,
            "--output",
            fresh / "app",
        ],
        cwd=other,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=90,
    )
    assert control.returncode and b"error " in control.stdout, control.stdout
    result = subprocess.run(
        command, cwd=other, env=env, capture_output=True, timeout=90
    )
    assert result.returncode and not result.stdout, result
    assert b"error " in result.stderr
    assert [receipt] == list((tmp_path / "cache/eng").rglob("receipt.json"))
    assert subprocess.check_output(command, cwd=root, env=env) == first.stdout
