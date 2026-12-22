"""DDNS-002/003: exercise the Linux x64 command and unpack unsigned DEBs."""

import importlib.util
import io
import json
import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from types import ModuleType

import pytest

from repo.tests.library import check_readme

PRODUCT = Path(__file__).resolve().parents[1]
PACKAGER = PRODUCT / "packaging/deb/build.py"
EXAMPLES = PRODUCT / "docs/07-operations/systemd"
NAME = "cf-ddns-updater"
LEGAL = {
    "LICENSE",
    "COPYING",
    "COPYING.LESSER",
    "LGPL-3.0-linking-exception.txt",
    "THIRD-PARTY-NOTICES.TXT",
}


@pytest.fixture
def packager() -> ModuleType:
    assert sys.platform == "linux" and platform.machine() == "x86_64"
    spec = importlib.util.spec_from_file_location("ddns_deb", PACKAGER)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(tool: str | Path, *args: str | Path) -> str:
    return subprocess.check_output(  # noqa: S603 - Fixed tools and fixture paths.
        [tool, *args], text=True
    ).strip()


def test_native_archive_has_expected_paths_and_repeatable_bytes(
    tmp_path: Path,
    packager: ModuleType,
) -> None:
    """Build and unpack the archive, including its shared systemd units."""
    compiler = shutil.which("cc")
    dpkg = shutil.which("dpkg-deb")
    assert compiler is not None
    assert dpkg is not None
    source = tmp_path / "fixture.c"
    executable = tmp_path / "cf-ddns-updater"
    source.write_text("int main(void) { return 0; }\n", encoding="utf-8")
    _run(compiler, "-o", executable, source)
    version = "1.2.3~beta.1-1+noble"
    name = f"cf-ddns-updater_{version}_amd64.deb"

    def package(directory: str) -> Path:
        output = tmp_path / directory
        packager.build(executable, "noble", version, 1767225600, output)
        return output / name

    original = package("first")
    assert original.read_bytes() == package("second").read_bytes()
    assert _run(dpkg, "--field", original, "Package") == "cf-ddns-updater"
    assert _run(dpkg, "--field", original, "Version") == version
    assert _run(dpkg, "--field", original, "Architecture") == "amd64"
    assert "libicu74" in _run(dpkg, "--field", original, "Depends")

    unpacked = tmp_path / "extracted"
    unpacked.mkdir()
    _run(dpkg, "--extract", original, unpacked)
    expected = "cf-ddns-updater"
    assert (unpacked / "usr/bin" / expected).read_bytes() == executable.read_bytes()
    units = unpacked / "usr/lib/systemd/system"
    service = (units / f"{expected}.service").read_text(encoding="utf-8")
    assert "ExecStart=/usr/bin/cf-ddns-updater\n" in service
    timer = EXAMPLES / "cf-ddns-updater.timer.example"
    assert (units / f"{expected}.timer").read_bytes() == timer.read_bytes()
    assert list((unpacked / "etc" / expected).iterdir()) == []


def smoke(executable: Path) -> None:
    assert executable.stat().st_mode & 0o111
    cwd = executable.parent
    settings = cwd / "appsettings.json"
    with settings.open("x") as stream:
        stream.write("{")
    result = subprocess.run(
        [executable],
        cwd=cwd,
        env={
            "PATH": "/usr/bin:/bin",
            "HCOONA_CLOUDFLARE_DDNS_UPDATER_DOMAINS": "host.example.org",
        },
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=30,
    )
    diagnostics = result.stdout + result.stderr
    assert result.returncode == 1, diagnostics
    assert b"Configuration validation failed." in diagnostics
    assert b"The API token is required." in diagnostics


def files(root: Path) -> set[str]:
    names = set()
    for path in root.rglob("*"):
        assert not path.is_symlink()
        if not path.is_dir():
            assert path.is_file()
            names.add(path.relative_to(root).as_posix())
    return names


def check_members(
    archive: tarfile.TarFile,
    paths: set[str],
    programs: set[str],
    *,
    directories: set[str] | None = None,
) -> None:
    # The extraction filter or the user's umask may change local modes.
    expected = {name: 0o755 if name in programs else 0o644 for name in paths}
    if directories is not None:
        folders = {str(parent) for name in paths for parent in Path(name).parents}
        expected.update(dict.fromkeys(folders | directories, 0o755))
    seen = set()
    for item in archive:
        name = item.name.removeprefix("./")
        assert name not in seen and name in expected, name
        seen.add(name)
        if name in paths:
            assert item.isfile(), name
        else:
            assert item.isdir(), name
        assert item.mode == expected[name], name
    assert seen == expected.keys()


def test_linux_payload(tmp_path: Path, packager: ModuleType) -> None:
    """Use native publish outputs, not an allowlist that fills missing files."""
    publish = tmp_path / "publish"
    fields = _run(
        "dotnet",
        "publish",
        PRODUCT / "src/CfDdnsUpdater.csproj",
        "-c",
        "Release",
        "-r",
        "linux-x64",
        "--self-contained",
        "true",
        "-p:PublishAot=true",
        "-p:RestoreLockedMode=true",
        "--artifacts-path",
        tmp_path / "build",
        "-o",
        publish,
        "-getProperty:AssemblyInformationalVersion,GitCommitId,GitVersionBaseDirectory",
    )
    observed = json.loads(fields)["Properties"]
    head = _run("git", "-C", PRODUCT, "rev-parse", "HEAD")
    assert Path(observed["GitVersionBaseDirectory"]) == PRODUCT
    assert observed["GitCommitId"] == head
    assert observed["AssemblyInformationalVersion"].endswith("+" + head[:7])

    sources = {path: PRODUCT / path for path in LEGAL | {"README.md", "CHANGELOG.md"}}
    for suffix in ("service", "timer", "env"):
        leaf = f"{NAME}.{suffix}.example"
        sources["docs/systemd/" + leaf] = EXAMPLES / leaf
    paths = files(publish) - {NAME + ".dbg"}
    assert paths == sources.keys() | {NAME}
    archive = tmp_path / "consumer.tar.gz"
    with tarfile.open(archive, "x:gz") as out:
        for path in sorted(paths):
            out.add(publish / path, arcname=path, recursive=False)
    extracted = tmp_path / "extracted"
    with tarfile.open(archive) as package:
        check_members(package, paths, {NAME})
        package.extractall(extracted, filter="data")
    assert files(extracted) == paths
    for path, source in sources.items():
        assert (extracted / path).read_bytes() == source.read_bytes()
    guide = (extracted / "README.md").read_text(encoding="utf-8")
    check_readme(guide, paths)
    assert "[Install from APT](https://github.com/hcoona/three/blob/" in guide
    assert "/src/public/app/cf-ddns-updater/docs/apt.md)" in guide
    exe = extracted / NAME
    assert exe.read_bytes() == (publish / NAME).read_bytes()
    smoke(exe)
    for suite, icu in [("trixie", 76), ("noble", 74), ("resolute", 78)]:
        check_deb(tmp_path / suite, exe, packager, suite, icu)


def check_deb(
    root: Path, exe: Path, packager: ModuleType, suite: str, icu: int
) -> None:
    version = f"1.2.3~beta.1-1+{suite}"
    packager.build(exe, suite, version, 1767225600, root)
    deb = root / f"{NAME}_{version}_amd64.deb"
    assert _run("dpkg-deb", "--field", deb, "Package") == NAME
    assert _run("dpkg-deb", "--field", deb, "Version") == version
    assert _run("dpkg-deb", "--field", deb, "Architecture") == "amd64"
    dependencies = _run("dpkg-deb", "--field", deb, "Depends").split(", ")
    assert {d for d in dependencies if d.startswith("libicu")} == {f"libicu{icu}"}
    assert f"libc6 (>= {packager.inspect_runtime(exe)})" in dependencies
    assert {
        "libssl3t64",
        "systemd",
        "zlib1g",
        "init-system-helpers",
        "ca-certificates",
        "adduser",
    } <= set(dependencies)
    binary = f"usr/bin/{NAME}"
    doc = f"usr/share/doc/{NAME}"
    units = f"usr/lib/systemd/system/{NAME}"
    expected = {
        binary: exe,
        f"{doc}/examples/{NAME}.env.example": EXAMPLES / f"{NAME}.env.example",
        units + ".timer": EXAMPLES / f"{NAME}.timer.example",
    }
    for name in LEGAL:
        expected[doc + "/" + ("copyright" if name == "LICENSE" else name)] = (
            PRODUCT / name
        )
    for name in ("postinst", "prerm", "postrm"):
        path = "DEBIAN/" + name
        expected[path] = PACKAGER.parent / path
    controls = {"postinst", "prerm", "postrm"}
    data = {name for name in expected if not name.startswith("DEBIAN/")}
    for option, paths, programs in (
        ("--ctrl-tarfile", controls | {"control"}, controls),
        ("--fsys-tarfile", data | {units + ".service"}, {binary}),
    ):
        raw = subprocess.check_output(["dpkg-deb", option, deb])
        with tarfile.open(fileobj=io.BytesIO(raw)) as members:
            empty = {"etc", f"etc/{NAME}"} if option == "--fsys-tarfile" else set()
            check_members(members, paths, programs, directories=empty)
    unpacked = root / "tree"
    _run("dpkg-deb", "--raw-extract", deb, unpacked)
    assert files(unpacked) == expected.keys() | {"DEBIAN/control", units + ".service"}
    for name in controls:
        assert (unpacked / "DEBIAN" / name).stat().st_mode & 0o777 == 0o755
    for path, source in expected.items():
        assert (unpacked / path).read_bytes() == source.read_bytes()
    assert (unpacked / binary).stat().st_mode & 0o777 == 0o755
    assert not list((unpacked / "etc" / NAME).iterdir())
    original = (EXAMPLES / f"{NAME}.service.example").read_bytes()
    assert (unpacked / (units + ".service")).read_bytes() == original.replace(
        b"ExecStart=/usr/local/bin/", b"ExecStart=/usr/bin/"
    )
    smoke(unpacked / binary)
