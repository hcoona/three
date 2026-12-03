"""Check the cf-ddns-updater Debian archive with the native packaging tools."""

import platform
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PRODUCT = Path(__file__).resolve().parents[2] / "src/public/app/cf-ddns-updater"
PACKAGER = PRODUCT / "packaging/deb/build.py"
pytestmark = pytest.mark.skipif(
    sys.platform != "linux"
    or platform.machine() != "x86_64"
    or not all(shutil.which(tool) for tool in ("cc", "dpkg-deb", "readelf")),
    reason="Requires native Debian packaging tools on Linux x86-64",
)


def _run(tool: str | Path, *args: str | Path) -> str:
    return subprocess.check_output(  # noqa: S603 - Fixed tools and fixture paths.
        [tool, *args], text=True
    ).strip()


def test_native_archive_has_expected_paths_and_repeatable_bytes(
    tmp_path: Path,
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
        _run(
            sys.executable,
            PACKAGER,
            "--executable",
            executable,
            "--suite",
            "noble",
            "--version",
            version,
            "--epoch",
            "1767225600",
            "--output",
            output,
        )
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
    assert (
        unpacked / "usr/bin" / expected
    ).read_bytes() == executable.read_bytes()
    units = unpacked / "usr/lib/systemd/system"
    service = (units / f"{expected}.service").read_text(encoding="utf-8")
    assert "ExecStart=/usr/bin/cf-ddns-updater\n" in service
    timer = PRODUCT / "docs/systemd/cf-ddns-updater.timer.example"
    assert (units / f"{expected}.timer").read_bytes() == timer.read_bytes()
    assert list((unpacked / "etc" / expected).iterdir()) == []
