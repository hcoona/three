"""Exercise ENG-003 and ENG-004 with local .NET tools and Git worktrees."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

import pytest

from repo.tests.worktrees import copy_catalog_modules, copy_working_files

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "repo/tests/fixtures"
PROJECT = Path("eng/src/Probe.csproj")
PROGRAM = PROJECT.with_name("Program.cs")
APP = "eng.exe" if os.name == "nt" else "eng"
QUERIES = (("context", "src/File with spaces.cs"), ("verify", "catalog"))


def write_rule(root: Path, rule: str) -> None:
    (root / PROGRAM).write_text(
        f"""using System.Reflection;
using System.Text.Json;
Console.WriteLine(JsonSerializer.Serialize(new {{
    rule = "{rule}", assembly = Assembly.GetExecutingAssembly().Location,
    cwd = Environment.CurrentDirectory, args
}}));
""",
        encoding="utf-8",
    )


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


@pytest.fixture
def workspace(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    monkeypatch.setenv("NUGET_PACKAGES", str(tmp_path / "packages"))
    monkeypatch.setenv("DOTNET_NOLOGO", "1")
    root = git_worktree
    (root / PROJECT).parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "global.json", root / "global.json")
    (root / "NuGet.Config").write_text(
        "<configuration><packageSources><clear /></packageSources></configuration>",
        encoding="utf-8",
    )
    (root / PROJECT).write_text(
        """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net11.0</TargetFramework>
    <Version>0.1.0</Version>
    <PackAsTool>true</PackAsTool>
    <ToolCommandName>eng</ToolCommandName>
    <PackageId>Example.DeliveryProbe</PackageId>
    <ImplicitUsings>enable</ImplicitUsings>
  </PropertyGroup>
</Project>
""",
        encoding="utf-8",
    )
    write_rule(root, "A")
    git(root, "config", "user.name", "Execution probe")
    git(root, "config", "user.email", "probe@example.invalid")
    git(root, "add", ".")
    git(root, "commit", "-qm", "test: Select A")
    return root


def observe(
    root: Path,
    *command: str,
    components: set[str] | None = None,
    packaged: bytes | None = None,
) -> str:
    caller = root / "nested directory"
    caller.mkdir(exist_ok=True)
    markers = set()
    for query in QUERIES:
        output = subprocess.check_output([*command, *query], cwd=caller, text=True)
        result = json.loads(output)
        assert Path(result["cwd"]).samefile(caller)
        assert result["args"] == list(query)
        if packaged is not None:
            assert Path(result["assembly"]).read_bytes() == packaged
        if components is None:
            markers.add(result["rule"])
        else:
            assert set(result["components"]) == components
            markers.add(result["module"])
    assert len(markers) == 1
    return markers.pop()


def build(root: Path, directory: Path) -> Path:
    before = git(root, "status", "--porcelain")
    output = directory / "app"
    subprocess.run(
        [
            "dotnet",
            "build",
            str(PROJECT),
            "-c",
            "Release",
            "--artifacts-path",
            directory,
            "--output",
            output,
        ],
        cwd=root,
        check=True,
    )
    assembly = output / "Probe.dll"
    assert assembly.is_file()
    assert git(root, "status", "--porcelain") == before
    return assembly


def run_checkout(root: Path) -> str:
    before = git(root, "status", "--porcelain")
    with tempfile.TemporaryDirectory(dir=root.parent) as fresh:
        assembly = build(root, Path(fresh))
        result = observe(root, "dotnet", str(assembly))
    assert git(root, "status", "--porcelain") == before
    return result


def install(
    root: Path,
    directory: Path,
    project: Path = PROJECT,
    package: str = "Example.DeliveryProbe",
) -> Path:
    feed = directory / "feed"
    tools = directory / "tools"
    subprocess.run(
        [
            "dotnet",
            "pack",
            str(project),
            *([] if project == PROJECT else ["-p:RestoreLockedMode=true"]),
            "-c",
            "Release",
            "--artifacts-path",
            directory / "artifacts",
            "--output",
            feed,
        ],
        cwd=root,
        check=True,
    )
    subprocess.run(
        [
            "dotnet",
            "tool",
            "install",
            package,
            "--source",
            feed,
            "--version",
            "0.1.0",
            "--tool-path",
            tools,
        ],
        cwd=root,
        env={**os.environ, "NUGET_PACKAGES": str(directory / "packages")},
        check=True,
    )
    return tools / APP


def packaged_assembly(directory: Path) -> bytes:
    (package,) = (directory / "feed").glob("*.nupkg")
    with ZipFile(package) as archive:
        (assembly,) = (
            name
            for name in archive.namelist()
            if name.startswith("tools/") and name.endswith("/Probe.dll")
        )
        return archive.read(assembly)


def test_installed_reader_across_commits(
    workspace: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copyfile(
        Path(__file__).with_name("fixtures") / "ReadCatalog.cs.in", workspace / PROGRAM
    )
    copy_catalog_modules(workspace)
    catalog = workspace / "repo/repoCatalog.pkl"
    original = (
        'amends "verification/catalog/Catalog.pkl"\n'
        'components { ["eng"] { primaryProject = "src/Probe.csproj" } }\n'
    )
    catalog.write_text(original, encoding="utf-8")
    git(workspace, "add", ".")
    git(workspace, "commit", "-qm", "test: Read the Catalog")
    installed = install(workspace, tmp_path / "reader")
    pkl = shutil.which("pkl")
    assert pkl is not None

    def read(root: Path, *components: str) -> str:
        # Give the installed tool Pkl but no SDK command on the search path.
        with monkeypatch.context() as env:
            env.setenv("PROBE_PKL", str(Path(pkl).resolve()))
            env.setenv("PATH", str(installed.parent))
            assert shutil.which("dotnet") is None
            return observe(root, str(installed), components=set(components))

    module = read(workspace, "eng")
    git(workspace, "switch", "-qc", "orders")
    orders = workspace / "Orders"
    orders.mkdir()
    shutil.copyfile(FIXTURES / "Project.csproj.in", orders / "Orders.csproj")
    git(workspace, "add", "Orders")
    git(workspace, "commit", "-qm", "test: Add Orders")
    assert read(workspace, "eng") == module

    registered = original.replace(
        '["eng"]', '["Orders"] { primaryProject = "Orders.csproj" }\n    ["eng"]'
    )
    catalog.write_text(registered, encoding="utf-8")
    git(workspace, "commit", "-qam", "test: Register Orders")
    assert read(workspace, "eng", "Orders") == module
    git(workspace, "switch", "-q", "main")
    assert read(workspace, "eng") == module
    git(workspace, "switch", "-q", "orders")
    assert read(workspace, "eng", "Orders") == module

    review = tmp_path / "review"
    git(workspace, "worktree", "add", "-q", "--detach", str(review), "HEAD")
    (review / "repo/repoCatalog.pkl").write_text(original, encoding="utf-8")
    assert read(review, "eng") == module
    assert read(workspace, "eng", "Orders") == module
    (review / "repo/repoCatalog.pkl").write_text("invalid syntax", encoding="utf-8")
    with pytest.raises(subprocess.CalledProcessError):
        read(review, "eng")
    assert read(workspace, "eng", "Orders") == module
    (review / "repo/repoCatalog.pkl").write_text(registered, encoding="utf-8")
    assert read(review, "eng", "Orders") == module


def test_checkout_with_an_older_installation(
    workspace: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    installed = install(workspace, tmp_path / "first")
    original = packaged_assembly(tmp_path / "first")
    monkeypatch.setenv("PATH", str(installed.parent), prepend=os.pathsep)
    assert observe(workspace, "eng", packaged=original) == "A"
    assert run_checkout(workspace) == "A"
    assert not git(workspace, "status", "--porcelain")

    source = workspace / PROGRAM
    before = source.stat()
    write_rule(workspace, "B")
    os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert source.stat().st_size == before.st_size
    assert source.stat().st_mtime_ns == before.st_mtime_ns
    assert run_checkout(workspace) == "B"
    assert observe(workspace, "eng", packaged=original) == "A"

    second = install(workspace, tmp_path / "second")
    rebuilt = packaged_assembly(tmp_path / "second")
    assert rebuilt != original
    assert observe(workspace, str(second), packaged=rebuilt) == "B"
    assert observe(workspace, str(installed), packaged=original) == "A"

    source.write_text("#error intentional failure\n", encoding="utf-8")
    with pytest.raises(subprocess.CalledProcessError) as failure:
        run_checkout(workspace)
    assert failure.value.cmd[1] == "build"


def test_revision_and_worktree_selection(workspace: Path, tmp_path: Path) -> None:
    git(workspace, "switch", "-qc", "candidate")
    write_rule(workspace, "B")
    git(workspace, "commit", "-qam", "test: Select B")
    revision = git(workspace, "rev-parse", "HEAD")
    candidate = build(workspace, tmp_path / "candidate")
    assert observe(workspace, "dotnet", str(candidate)) == "B"
    git(workspace, "switch", "-q", "main")
    assert run_checkout(workspace) == "A"

    review = tmp_path / "review"
    git(workspace, "worktree", "add", "-q", "--detach", str(review), revision)
    assert observe(review, "dotnet", str(candidate)) == "B"
    git(workspace, "switch", "-q", "candidate")
    assert git(workspace, "rev-parse", "HEAD") == git(review, "rev-parse", "HEAD")
    write_rule(workspace, "C")
    write_rule(review, "D")
    edited = build(workspace, tmp_path / "edited")
    assert observe(workspace, "dotnet", str(edited)) == "C"
    assert run_checkout(review) == "D"
    assert observe(workspace, "dotnet", str(edited)) == "C"


def test_edited_producer_preserves_shared_and_nested_inputs(
    git_worktree: Path, tmp_path: Path
) -> None:
    props = git_worktree / "Directory.Build.props"
    props.write_text("<Project />")
    git(git_worktree, "add", ".")
    props.write_text("<Project><!-- local edit --></Project>")
    nested = git_worktree / "eng/src/Commands/Extra.cs"
    nested.parent.mkdir(parents=True)
    nested.write_text("class Extra {}")
    (git_worktree / ".gitignore").write_text("bin/\n")
    (git_worktree / "bin").mkdir()
    (git_worktree / "bin/old.dll").touch()

    producer = tmp_path / "producer"
    copy_working_files(git_worktree, producer)
    for source in (props, nested):
        assert (producer / source.relative_to(git_worktree)).read_bytes() == (
            source.read_bytes()
        )
    assert not (producer / "bin").exists()


def test_installed_eng(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = git_worktree
    project = Path("scopes/eng/src/eng.csproj")
    # The worktree under inspection is separate from the package producer.
    (root / project.parent).mkdir(parents=True)
    shutil.copyfile(ROOT / project, root / project)
    shutil.copyfile(ROOT / "global.json", root / "global.json")
    copy_catalog_modules(root)

    catalog = root / "repo/repoCatalog.pkl"
    original = (
        'amends "verification/catalog/Catalog.pkl"\n'
        "components {\n"
        '  ["scopes/eng"] { primaryProject = "src/eng.csproj" }\n'
        '  ["Orders"] { primaryProject = "pyproject.toml" }\n'
        "}\n"
    )
    catalog.write_text(original, encoding="utf-8")
    orders = root / "Orders"
    caller = orders / "tests" / "nested directory"
    caller.mkdir(parents=True)
    (orders / "pyproject.toml").write_text("[project]\nname = 'Order.Tools'\n")
    (root / "AGENTS.md").touch()
    (orders / "tests/README.md").touch()
    name = "文件 with spaces" + ("" if os.name == "nt" else "\n") + ".py"
    target = caller / name
    target.write_text("raise RuntimeError('must never run')\n")
    git(root, "config", "user.name", "CLI acceptance")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "add", ".")
    git(root, "commit", "-qm", "test: Register Orders")

    def package(producer: Path, label: str) -> Path:
        directory = tmp_path / label
        app = install(producer, directory, project, "eng")
        (artifact,) = (directory / "feed").glob("*.nupkg")
        # Match the full package path: runtime-specific DLLs can share a name.
        installed = list((app.parent / ".store").rglob("*.dll"))
        names = set()
        with ZipFile(artifact) as archive:
            for path in archive.namelist():
                if path.startswith("tools/") and path.endswith(".dll"):
                    (file,) = (p for p in installed if p.match(path))
                    assert file.read_bytes() == archive.read(path)
                    names.add(Path(path).name)
        assert {
            "eng.dll",
            "Microsoft.Build.dll",
            "Tomlyn.dll",
            "YamlDotNet.dll",
        } <= names
        assert "Eng.Tests.dll" not in names
        return app

    def run(app: Path, *args: str, cwd: Path = caller, status: str = "ok"):
        result = subprocess.run([app, *args], cwd=cwd, capture_output=True)
        assert result.returncode == (0 if status == "ok" else 1), result
        assert not result.stderr
        body = json.loads(result.stdout.decode("utf-8"))
        assert body["status"] == status, body
        assert bool(body["diagnostics"]) == (status != "ok")
        return body

    first = package(ROOT, "first")
    monkeypatch.setenv("PATH", str(first.parent), prepend=os.pathsep)
    verify = ("verify", "catalog")
    query = ("context", name)
    baseline = {args: run(first, *args) for args in (verify, query)}
    assert "context" not in baseline[verify]
    expected = baseline[query]["context"]
    assert expected["path"] == target.relative_to(root).as_posix()
    assert expected["owner"]["id"] == "order-tools"
    assert expected["guidance"] == ["AGENTS.md", "Orders/tests/README.md"]
    assert expected == run(first, "context", str(target))["context"]
    assert run(first, "context", "../../pyproject.toml")["context"]["project"] == {
        "path": "pyproject.toml",
        "primary": True,
    }
    assert not git(root, "status", "--porcelain")

    # JOINT-001: use the installed reader, not a freshly built replacement.
    (root / "Shared").mkdir()
    (root / "Shared/contract.md").touch()
    joint = (
        original
        + 'jointContracts { ["Shared"] { participants { "eng"; "order-tools" } } }\n'
    )
    catalog.write_text(joint)
    assert run(first, *verify) == baseline[verify]
    lookup = ("context", "../../../Shared/contract.md")
    assert run(first, *lookup)["context"]["owner"] == {
        "kind": "joint-contract",
        "root": "Shared",
        "participants": ["eng", "order-tools"],
    }
    view = run(first, *verify, "--include-scopes")
    rows = {row["owner"]["root"]: row for row in view["scopes"]}
    assert rows["."]["projects"] == [] and "parentRoot" not in rows["."]
    assert rows["."]["assetRoot"] == "repo"
    assert (
        run(first, "context", "../../../repo/repoCatalog.pkl")["context"]["owner"]
        == rows["."]["owner"]
    )
    misplaced = run(first, "verify", "layout", status="failed")
    assert any(item["code"] == "invalid-layout" for item in misplaced["diagnostics"])
    assert "scopes" not in misplaced
    assert rows["Orders"]["parentRoot"] == rows["Shared"]["parentRoot"] == "."
    assert rows["Orders"]["contracts"] == {}
    assert rows["Orders"]["projects"] == [{"path": "pyproject.toml", "primary": True}]
    assert "contracts" not in rows["Shared"] and "directGroup" not in rows["Orders"]
    assert rows["Orders"]["eligibleTests"] == ["Orders/tests"]
    assert rows["Shared"]["eligibleTests"] == []
    assert rows["Shared"]["owner"] == run(first, *lookup)["context"]["owner"]
    catalog.write_text(joint.replace('"order-tools"', '"Order.Tools"'))
    assert "scopes" not in run(first, *verify, "--include-scopes", status="failed")
    for args in (verify, lookup):
        failed = run(first, *args, status="failed")
        assert failed["diagnostics"][0]["code"] == "invalid-participant"
    assert run(first, *query)["context"] == expected
    catalog.write_text(original)
    (root / "Shared/contract.md").unlink()
    (root / "Shared").rmdir()

    malformed = orders / "Malformed.csproj"
    malformed.write_text("<Project><NotAProject /></Project>")
    for args in (("context", "../../Malformed.csproj"), verify):
        failed = run(first, *args, status="incomplete")
        assert any(
            d["code"] == "invalid-declaration"
            and d["path"] == "Orders/Malformed.csproj"
            for d in failed["diagnostics"]
        )
    malformed.unlink()

    git(root, "switch", "-qc", "remove-registration")
    catalog.write_text(
        original.replace('  ["Orders"] { primaryProject = "pyproject.toml" }\n', "")
    )
    git(root, "commit", "-qam", "test: Drop Orders")
    assert "context" not in run(first, *query, status="failed")
    assert (
        run(first, *verify, status="failed")["diagnostics"][0]["code"]
        == "unregistered-project"
    )
    git(root, "switch", "-q", "main")
    review = tmp_path / "linked worktree"
    git(root, "worktree", "add", "-q", "--detach", str(review), "HEAD")
    other_caller = review / caller.relative_to(root)
    other_catalog = review / catalog.relative_to(root)
    other_catalog.write_text("invalid catalog")
    for args, result in baseline.items():
        failed = run(first, *args, cwd=other_caller, status="incomplete")
        assert "context" not in failed
        assert failed["diagnostics"][0]["code"] == "catalog-evaluation"
        assert run(first, *args) == result
    other_catalog.write_text(original)
    for args, result in baseline.items():
        assert run(first, *args, cwd=other_caller) == result

    # Only build A normalizes Order.Tools to the Node.js component's ID.
    # The conflict makes the choice of executable observable in both commands.
    peer = root / "Client"
    peer.mkdir()
    (peer / "package.json").write_text('{"name":"order-tools"}')
    catalog.write_text(
        original.replace(
            "components {",
            'components {\n  ["Client"] { primaryProject = "package.json" }',
        )
    )

    def check_conflict() -> None:
        for args in (verify, query):
            failed = run(first, *args, status="failed")
            assert "context" not in failed
            assert {d["code"] for d in failed["diagnostics"]} == {"identity-conflict"}

    check_conflict()

    # Change only the normalization rule in this throwaway copy. Both
    # packages share a version, and the first stays on the search path.
    producer = tmp_path / "edited producer"
    copy_working_files(ROOT, producer)
    reader = producer / project.parent / "ProjectInspector.cs"
    rule = reader.read_bytes()
    before = reader.stat()
    assert rule.count(b'Replace(id, "-")') == 1
    reader.write_bytes(rule.replace(b'Replace(id, "-")', b'Replace(id, "_")'))
    os.utime(reader, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert reader.stat().st_size == before.st_size
    assert reader.stat().st_mtime_ns == before.st_mtime_ns
    second = package(producer, "second")
    assert run(second, *query)["context"]["owner"]["id"] == "order_tools"
    assert run(second, *verify) == baseline[verify]
    reader.write_bytes(rule)
    check_conflict()
    assert expected == run(first, *query, cwd=other_caller)["context"]
