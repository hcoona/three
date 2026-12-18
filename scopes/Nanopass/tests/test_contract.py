"""Test the generated analyzer payload and Nanopass proof cases."""

from pathlib import Path
from zipfile import ZipFile

from repo.tests.library import check_package
from scopes.Nanopass.specs.relations import PROOF_CASES, run_proofs

OWNER = Path(__file__).resolve().parents[1]


def test_public_package(tmp_path: Path) -> None:
    generator = "Hcoona.Nanopass.Generators"
    analyzer = f"analyzers/dotnet/cs/{generator}.dll"
    archive = check_package(
        OWNER,
        tmp_path,
        "Hcoona.Nanopass",
        "Hcoona.Nanopass",
        frameworks=("net11.0",),
        extra_dlls=(analyzer,),
    )
    builds = tmp_path / "artifacts/bin" / generator
    (current,) = builds.glob(f"*/{generator}.dll")
    with ZipFile(archive) as package:
        assert package.read(analyzer) == current.read_bytes()
        notice = "THIRD-PARTY-NOTICES.txt"
        assert package.read(notice) == (OWNER / notice).read_bytes()


def test_relational_model() -> None:
    results = list(run_proofs())
    assert tuple(case for case, _, _ in results) == PROOF_CASES
    for case, expected, observed in results:
        assert observed == expected, case
