"""Exercise the shipped reader and writer from an isolated consumer."""

import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

from tests.library import check_package

OWNER = Path(__file__).resolve().parents[1]
PACKAGE = "IO.Github.Hcoona.Pngcs"


def test_package_round_trip(tmp_path: Path) -> None:
    archive = check_package(
        OWNER,
        tmp_path,
        "Hjg.Pngcs",
        PACKAGE,
        frameworks=("netstandard2.0", "netstandard2.1", "net10.0", "net11.0"),
    )
    with ZipFile(archive) as package:
        for name in ("LICENSE.APACHE.txt", "NOTICE"):
            assert package.read(name) == (OWNER / name).read_bytes()

    fixtures = OWNER / "tests/fixtures"
    version = archive.stem.removeprefix(f"{PACKAGE}.")
    consumer = tmp_path / "consumer"
    consumer.mkdir()
    template = (fixtures / "Consumer.csproj.in").read_text(encoding="utf-8")
    project = consumer / "Consumer.csproj"
    project.write_text(template.replace("PACKAGE_VERSION", version))
    shutil.copyfile(fixtures / "Program.cs.in", consumer / "Program.cs")
    subprocess.run(
        [
            "dotnet",
            "build",
            project,
            "--source",
            archive.parent,
            f"-p:RestorePackagesPath={tmp_path / 'packages'}",
            "-c",
            "Release",
        ],
        cwd=OWNER,
        check=True,
    )
    subprocess.run(
        ["dotnet", "bin/Release/net11.0/Consumer.dll"],
        cwd=consumer,
        check=True,
    )
    data = (consumer / "colors.png").read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
