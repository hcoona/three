"""Validate the MicrosoftExtensions.Logging.MSTest consumer package."""

from pathlib import Path

from repo.tests.library import check_package


def test_public_package(tmp_path: Path) -> None:
    check_package(
        Path(__file__).resolve().parents[1],
        tmp_path,
        "MicrosoftExtensions.Logging.MSTest",
        "IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest",
    )
