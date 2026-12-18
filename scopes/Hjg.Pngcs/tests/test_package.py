"""Exercise the shipped reader and writer from an isolated consumer."""

from pathlib import Path
from zipfile import ZipFile

from repo.tests.library import check_package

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

    consumer = tmp_path / "consumer"
    data = (consumer / "colors.png").read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
