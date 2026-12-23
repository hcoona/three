"""SM-004: use the private package outside its source tree."""

import os
import shutil
import subprocess
import sys
import tarfile
from email.parser import BytesParser
from pathlib import Path
from zipfile import ZipFile

OWNER = Path(__file__).resolve().parents[1]
ROOT = OWNER.parents[1]
STEM = "supermemo_mcp-0.0.0.dev0"
MODULES = {"supermemo_mcp/__init__.py", "supermemo_mcp/windows_api.py"}
MONITOR = "diagnostics/menu_info_monitor.py"


def uv(directory, *args, **options):
    """Run the workspace tool, not an installed SuperMemo command."""
    tool = shutil.which("uv")
    assert tool is not None
    subprocess.run([tool, *args], cwd=directory, check=True, **options)  # noqa: S603


def inspect_wheel(path):
    """Check the complete wheel, including independent metadata expectations."""
    prefix = STEM + ".dist-info/"
    with ZipFile(path) as archive:
        expected = MODULES | {
            prefix + name for name in ("METADATA", "WHEEL", "RECORD")
        }
        assert sorted(archive.namelist()) == sorted(expected)
        for module in MODULES:
            assert archive.read(module) == (OWNER / "src" / module).read_bytes()
        meta = BytesParser().parsebytes(archive.read(prefix + "METADATA"))
        assert meta["Name"] == "supermemo-mcp"
        assert meta["Version"] == "0.0.0-dev"
        assert meta["Requires-Python"] == ">=3.12"
        assert meta["License-Expression"] == "GPL-3.0-or-later"
        assert meta.get_all("Classifier") == ["Private :: Do Not Upload"]
        assert sorted(meta.get_all("Requires-Dist", [])) == [
            "beautifulsoup4>=4.13.4",
            "fastmcp>=2.9.2",
            "psutil>=7.0.0",
            "uiautomation>=2.0.28",
        ]


def source_program(archive, tmp_path):
    """Check source files before copying the diagnostic to the consumer."""
    files = {"src/" + name for name in MODULES} | {
        ".gitignore",
        "README.md",
        "pyproject.toml",
        MONITOR,
        "diagnostics/README.md",
    }
    with tarfile.open(archive) as dist:
        assert sorted(dist.getnames()) == sorted(
            STEM + "/" + name for name in files | {"PKG-INFO"}
        )
        assert all(item.isfile() for item in dist)
        for name in files:
            stream = dist.extractfile(STEM + "/" + name)
            assert stream is not None
            assert stream.read() == (OWNER / name).read_bytes()
        monitor = dist.extractfile(STEM + "/" + MONITOR)
        assert monitor is not None
        script = tmp_path / Path(MONITOR).name
        script.write_bytes(monitor.read())
    return script


def test_private_install(tmp_path):
    """Compare the checkout wheel and the wheel rebuilt from the sdist."""
    build = (
        "build",
        "--no-build-isolation",
        "--offline",
        "--python",
        sys.executable,
    )
    direct, rebuilt = tmp_path / "direct", tmp_path / "rebuilt"
    uv(
        ROOT,
        *build,
        "--package",
        "supermemo-mcp",
        "--wheel",
        "--sdist",
        "--out-dir",
        direct,
    )
    (wheel,) = direct.glob("*.whl")
    (archive,) = direct.glob("*.tar.gz")
    script = source_program(archive, tmp_path)
    inspect_wheel(wheel)
    uv(tmp_path, *build, archive, "--wheel", "--out-dir", rebuilt)
    (candidate,) = rebuilt.glob("*.whl")
    inspect_wheel(candidate)

    # Use the full locked runtime only in this disposable environment.
    env = tmp_path / "installed"
    uv(
        ROOT,
        "sync",
        "--locked",
        "--no-dev",
        "--no-install-workspace",
        "--package",
        "supermemo-mcp",
        "--python",
        sys.executable,
        env={**os.environ, "UV_PROJECT_ENVIRONMENT": str(env)},
    )
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    uv(
        tmp_path,
        "pip",
        "install",
        "--offline",
        "--no-deps",
        "--python",
        python,
        candidate,
    )
    uv(tmp_path, "pip", "check", "--offline", "--python", python)
    (installed,) = env.glob("**/site-packages/supermemo_mcp")
    for module in MODULES:
        assert (installed.parent / module).read_bytes() == (
            OWNER / "src" / module
        ).read_bytes()
    # Never start a real desktop session, even on a Windows test host.
    if sys.platform != "win32":
        process = subprocess.run(  # noqa: S603
            [python, "-I", script],
            cwd=tmp_path,
            capture_output=True,
            check=False,
            encoding="utf-8",
            timeout=10,
        )
        assert process.returncode == 1
        assert not process.stderr
        assert (
            process.stdout == "错误: WindowsAPI is only available on Windows.\n"
        )
