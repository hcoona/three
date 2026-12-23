"""Exercise GROUP-004 with the repository SDK, uv and pytest in disposable trees."""

import json
import os
import shutil
import subprocess
import sys
import tarfile
import tomllib
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def put(path: Path, contents: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contents + "\n", encoding="utf-8")


def test_patch_context_preserves_tab_indentation(git_worktree: Path) -> None:
    root = git_worktree
    shutil.copyfile(ROOT / ".gitattributes", root / ".gitattributes")
    patch = root / "App/patches/dependency.patch"
    patch.parent.mkdir(parents=True)
    context = b"@@ -1,2 +1,2 @@\n \tkeep();\n-\tstart();\n+\tawait start();\n"
    patch.write_bytes(context)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    check = ["git", "diff", "--cached", "--check"]
    subprocess.run(check, cwd=root, check=True)
    indexed = subprocess.check_output(
        ["git", "show", ":App/patches/dependency.patch"], cwd=root
    )
    assert indexed == context

    # The exception doesn't permit trailing spaces or cover product code.
    patch.write_bytes(context + b" context with trailing space \n")
    put(root / "App/example.js", " \tstart();")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    failed = subprocess.run(check, cwd=root, capture_output=True)
    assert failed.returncode != 0
    assert b"dependency.patch" in failed.stdout and b"example.js" in failed.stdout


def evaluate(project: Path) -> tuple[set[str], bool, str]:
    output = subprocess.check_output(
        [
            "dotnet",
            "msbuild",
            project.name,
            "-nologo",
            "-getItem:Compile,PackageVersion",
            "-getProperty:Nullable,ManagePackageVersionsCentrally,GenerateDocumentationFile",
        ],
        cwd=project.parent,
        env={**os.environ, "DOTNET_NOLOGO": "1"},
        text=True,
    )
    result = json.loads(output)
    props = result["Properties"]
    assert props["Nullable"] == "enable"
    assert props["ManagePackageVersionsCentrally"] == "true"
    items = result["Items"]
    versions = [
        item["Version"]
        for item in items["PackageVersion"]
        if item["Identity"] == "Example"
    ]
    assert len(versions) == 1
    files = {item["Identity"] for item in items["Compile"]}
    return files, props["GenerateDocumentationFile"] == "true", versions[0]


def test_library_defaults_end_at_the_source_directory(tmp_path: Path) -> None:
    shutil.copyfile(ROOT / "global.json", tmp_path / "global.json")
    put(
        tmp_path / "Directory.Build.props",
        "<Project><PropertyGroup><Nullable>enable</Nullable></PropertyGroup></Project>",
    )
    put(
        tmp_path / "Directory.Packages.props",
        """<Project>
  <PropertyGroup>
    <ManagePackageVersionsCentrally>true</ManagePackageVersionsCentrally>
  </PropertyGroup>
  <ItemGroup><PackageVersion Include="Example" Version="1.0.0" /></ItemGroup>
</Project>""",
    )
    orders = tmp_path / "Orders"
    for name, setting in {
        "Directory.Build.props": (
            "<PropertyGroup><GenerateDocumentationFile>true</GenerateDocumentationFile>"
            "</PropertyGroup>"
        ),
        "Directory.Packages.props": (
            '<ItemGroup><PackageVersion Update="Example" Version="2.0.0" /></ItemGroup>'
        ),
    }.items():
        put(
            orders / "src" / name,
            f"""<Project>
  <Import Project="$([MSBuild]::GetPathOfFileAbove('{name}', '$(MSBuildThisFileDirectory)../'))" />
  {setting}
</Project>""",
        )
    projects = (
        "Orders/src/Orders.csproj",
        "Orders/tests/Unit/Unit.csproj",
        "Orders/tests/Helper/Helper.csproj",
        "Orders/Rules/src/Rules.csproj",
        "Orders/Rules/tests/Child.csproj",
        "tests/Group.csproj",
    )
    template = Path(__file__).with_name("fixtures") / "Project.csproj.in"
    for path in projects:
        project = tmp_path / path
        project.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(template, project)
        put(project.with_suffix(".cs"), "// Compile input")

    def check_overrides(directory: Path) -> None:
        for path in projects:
            project = tmp_path / path
            overridden = project.is_relative_to(directory)
            assert evaluate(project) == (
                {project.with_suffix(".cs").name},
                overridden,
                "2.0.0" if overridden else "1.0.0",
            ), path

    check_overrides(orders / "src")
    # Moving the same files up exposes the override to tests and the nested library.
    for props in (orders / "src").glob("*.props"):
        props.rename(orders / props.name)
    check_overrides(orders)


def test_uv_consumer_and_library_share_one_lock(tmp_path: Path) -> None:
    """A dependency on a local workspace member must resolve from the sample."""
    sample = tmp_path / "Parser/demo"
    manifest = tmp_path / "Parser/pyproject.toml"
    put(
        manifest,
        '[project]\nname = "local-parser"\nversion = "1.0.0"\nrequires-python = ">=3.15"',
    )
    put(
        sample / "pyproject.toml",
        """[project]
name = "demo"
version = "1.0.0"
requires-python = ">=3.15"
dependencies = ["local-parser"]

[tool.uv.sources]
local-parser = { workspace = true }""",
    )

    def members(project: str) -> None:
        put(
            tmp_path / "pyproject.toml",
            f'[tool.uv.workspace]\nmembers = ["{project}", "Parser/demo"]',
        )

    lock = ["uv", "lock", "--offline", "--python", sys.executable]
    members("Parser")
    nested = subprocess.run(lock, cwd=tmp_path, text=True, capture_output=True)
    assert nested.returncode != 0
    assert "local-parser" in nested.stderr and "not a workspace member" in nested.stderr

    members("Parser/library")
    (tmp_path / "Parser/library").mkdir()
    manifest.rename(tmp_path / "Parser/library/pyproject.toml")
    subprocess.run(lock, cwd=tmp_path, check=True)
    subprocess.run([*lock, "--check"], cwd=sample, check=True)
    assert list(tmp_path.rglob("uv.lock")) == [tmp_path / "uv.lock"]


def test_python_archives_only_include_the_selected_module(tmp_path: Path) -> None:
    # Use uv's bundled backend without a second version pin or an index.
    with (ROOT / "mise.lock").open("rb") as stream:
        (uv,) = tomllib.load(stream)["tools"]["uv"]
    backend = f"uv_build=={uv['version']}"
    put(
        tmp_path / "pyproject.toml",
        '[tool.uv.workspace]\nmembers = ["Orders", "Orders/Rules"]',
    )
    for root, name, price in (("Orders", "orders", 9), ("Orders/Rules", "rules", 17)):
        put(
            tmp_path / root / "pyproject.toml",
            f'''[project]
name = "{name}"
version = "1.0.0"

[build-system]
requires = ["{backend}"]
build-backend = "uv_build"''',
        )
        put(tmp_path / root / "src" / name / "__init__.py", f"price = {price}")
        put(tmp_path / root / "tests/test_price.py", "def test_price(): pass")
    put(tmp_path / "Orders/docs/note.md", "# Private notes")
    expected = (tmp_path / "Orders/src/orders/__init__.py").read_bytes()
    subprocess.run(
        ["uv", "build", "--offline", "--no-cache", "--package", "orders"],
        cwd=tmp_path,
        check=True,
    )
    dist = tmp_path / "dist"
    (wheel_path,) = dist.glob("*.whl")
    with zipfile.ZipFile(wheel_path) as wheel:
        payload = [
            name
            for name in wheel.namelist()
            if not name.endswith("/") and not name.startswith("orders-1.0.0.dist-info/")
        ]
        assert payload == ["orders/__init__.py"]
        assert wheel.read("orders/__init__.py") == expected
    (sdist,) = dist.glob("*.tar.gz")
    with tarfile.open(sdist) as archive:
        files = [
            item.name.removeprefix("orders-1.0.0/") for item in archive if item.isfile()
        ]
        assert files.count("src/orders/__init__.py") == 1
        assert not any(name.startswith(("tests/", "Rules/", "docs/")) for name in files)
        module = archive.extractfile("orders-1.0.0/src/orders/__init__.py")
        assert module is not None and module.read() == expected


def collect_tests(orders: Path, *paths: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", *paths],
        cwd=orders,
        env={
            **os.environ,
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "PYTEST_ADDOPTS": "",
        },
        capture_output=True,
        text=True,
    )


def test_nested_owner_inside_suite_expands_pytest_collection(tmp_path: Path) -> None:
    orders = tmp_path / "Orders"
    rules = orders / "Rules"
    put(orders / "pyproject.toml", '[project]\nname = "orders"\nversion = "1.0"')
    put(rules / "pyproject.toml", '[project]\nname = "rules"\nversion = "1.0"')
    put(orders / "tests/test_local.py", "def test_order(): pass")
    put(rules / "tests/test_local.py", "def test_rule(): pass")
    args = ("--import-mode=importlib", "tests")
    separate = collect_tests(orders, *args)
    assert separate.returncode == 0
    assert "::test_order" in separate.stdout and "::test_rule" not in separate.stdout

    rules.rename(orders / "tests/Rules")
    nested = collect_tests(orders, *args)
    assert nested.returncode == 0
    assert "::test_order" in nested.stdout and "::test_rule" in nested.stdout


def test_pytest_scope_does_not_expand_when_a_suite_is_missing(tmp_path: Path) -> None:
    orders = tmp_path / "Orders"
    put(orders / "pyproject.toml", '[tool.pytest]\ntestpaths = ["tests"]')
    put(orders / "tests/test_order.py", "def test_order(): pass")
    put(orders / "Rules/tests/test_rule.py", "def test_rule(): pass")

    local = collect_tests(orders, "tests")
    assert local.returncode == 0
    assert "::test_order" in local.stdout and "::test_rule" not in local.stdout
    shutil.rmtree(orders / "tests")
    fallback = collect_tests(orders)
    assert fallback.returncode == 0 and "::test_rule" in fallback.stdout
    absent = collect_tests(orders, "tests")
    assert absent.returncode == pytest.ExitCode.USAGE_ERROR
    assert "::test_rule" not in absent.stdout
