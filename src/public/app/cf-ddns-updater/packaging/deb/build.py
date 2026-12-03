"""Package the qualified cf-ddns-updater executable for one APT suite."""

import argparse
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

PACKAGE = "cf-ddns-updater"
PACKAGING = Path(__file__).resolve().parent
PRODUCT = PACKAGING.parents[1]
ICU = {"trixie": "libicu76", "noble": "libicu74", "resolute": "libicu78"}
NOBLE_GLIBC = (2, 39)
ELF_LIBRARIES = {"libc.so.6", "libm.so.6", "ld-linux-x86-64.so.2"}
LICENSE_FILES = (
    "LICENSE",
    "COPYING",
    "COPYING.LESSER",
    "LGPL-3.0-linking-exception.txt",
    "THIRD-PARTY-NOTICES.TXT",
)


def inspect_runtime(executable: Path) -> str:
    """Check the ELF architecture and return its required glibc ABI."""
    headers = subprocess.run(  # noqa: S603 - Fixed tool and absolute input path.
        [
            "/usr/bin/readelf",
            "--file-header",
            "--dynamic",
            "--version-info",
            "--wide",
            str(executable.resolve(strict=True)),
        ],
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, "LC_ALL": "C"},
    ).stdout
    if not re.search(
        r"^\s*Machine:\s*Advanced Micro Devices X86-64\s*$",
        headers,
        re.MULTILINE,
    ):
        message = "The package expects a Linux amd64 ELF executable."
        raise ValueError(message)
    libraries = set(re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", headers))
    if "libc.so.6" not in libraries or libraries - ELF_LIBRARIES:
        message = f"Review Debian dependencies for {sorted(libraries)}."
        raise ValueError(message)
    versions = re.findall(r"\bName: GLIBC_(\d+(?:\.\d+)+)\b", headers)
    if not versions:
        message = "The ELF does not declare a glibc ABI requirement."
        raise ValueError(message)
    return max(
        versions, key=lambda version: tuple(map(int, version.split(".")))
    )


def install(source: Path, target: Path, mode: int = 0o644) -> None:
    """Copy a package input with its explicit installed mode."""
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    target.chmod(mode)


def build(
    executable: Path, suite: str, version: str, epoch: int, destination: Path
) -> None:
    """Write the suite's original with commit-based archive timestamps."""
    if not re.fullmatch(r"[0-9][a-zA-Z0-9.+~-]*-[0-9]+\+" + suite, version):
        message = (
            f"Expected a Debian version with a revision for suite {suite}."
        )
        raise ValueError(message)
    glibc = inspect_runtime(executable)
    if tuple(map(int, glibc.split(".")))[:2] > NOBLE_GLIBC:
        message = f"glibc {glibc} exceeds the Ubuntu 24.04 baseline."
        raise ValueError(message)
    destination.mkdir(parents=True, exist_ok=True)
    original = destination / f"{PACKAGE}_{version}_amd64.deb"
    with tempfile.TemporaryDirectory(
        prefix="cf-ddns-deb-", dir=destination
    ) as scratch:
        root = Path(scratch) / "package"
        control = root / "DEBIAN"
        control.mkdir(parents=True)
        install(executable, root / "usr/bin" / PACKAGE, 0o755)
        units = root / "usr/lib/systemd/system"
        units.mkdir(parents=True)
        examples = PRODUCT / "docs/systemd"
        service = (examples / f"{PACKAGE}.service.example").read_text(
            encoding="utf-8"
        )
        manual = f"ExecStart=/usr/local/bin/{PACKAGE}\n"
        if service.count(manual) != 1:
            message = "Cannot locate the executable in the shared service unit."
            raise ValueError(message)
        (units / f"{PACKAGE}.service").write_text(
            service.replace(manual, f"ExecStart=/usr/bin/{PACKAGE}\n"),
            encoding="utf-8",
        )
        install(
            examples / f"{PACKAGE}.timer.example", units / f"{PACKAGE}.timer"
        )
        (root / "etc" / PACKAGE).mkdir(parents=True)
        docs = root / "usr/share/doc" / PACKAGE
        install(
            examples / f"{PACKAGE}.env.example",
            docs / "examples" / f"{PACKAGE}.env.example",
        )
        for name in LICENSE_FILES:
            install(
                PRODUCT / name,
                docs / ("copyright" if name == "LICENSE" else name),
            )

        for name in ("postinst", "prerm", "postrm"):
            install(PACKAGING / f"{name}.sh", control / name, 0o755)
        # Native AOT loads ICU and OpenSSL outside the ELF DT_NEEDED table.
        (control / "control").write_text(
            f"Package: {PACKAGE}\n"
            f"Version: {version}\n"
            "Architecture: amd64\n"
            "Section: net\n"
            "Priority: optional\n"
            "Maintainer: Shuai Zhang <hcoona@users.noreply.github.com>\n"
            "Depends: adduser, ca-certificates, init-system-helpers, "
            f"libc6 (>= {glibc}), "
            f"{ICU[suite]}, libssl3t64, systemd, zlib1g\n"
            "Homepage: https://github.com/hcoona/three/tree/main/"
            "src/public/app/cf-ddns-updater\n"
            "Description: Update Cloudflare DNS records when the "
            "public address changes\n"
            " This package ships a Native AOT updater and a systemd timer.\n",
            encoding="utf-8",
        )
        (control / "control").chmod(0o644)
        for path in (root, *root.rglob("*")):
            if path.is_dir():
                path.chmod(0o755)
            os.utime(path, (epoch, epoch))
        archive = Path(scratch) / original.name
        subprocess.run(  # noqa: S603 - Fixed tool and owned package paths.
            [
                "/usr/bin/dpkg-deb",
                "--root-owner-group",
                "-Zxz",
                "--build",
                root,
                archive,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            env={**os.environ, "SOURCE_DATE_EPOCH": str(epoch)},
        )
        archive.rename(original)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", required=True, type=Path)
    parser.add_argument("--suite", required=True, choices=ICU)
    parser.add_argument("--version", required=True)
    parser.add_argument("--epoch", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    build(args.executable, args.suite, args.version, args.epoch, args.output)
