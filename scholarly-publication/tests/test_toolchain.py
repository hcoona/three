"""Validate the source distribution with the test project's locked tools."""

import subprocess
import sys
from pathlib import Path

import pytest
import validate_package

TESTS = Path(__file__).resolve().parent


def executable(name: str) -> Path:
    """Resolve a development tool in this test environment only."""
    filename = f"{name}.exe" if sys.platform == "win32" else name
    return Path(sys.executable).parent / filename


@pytest.mark.parametrize("skill", validate_package.EXPECTED_SKILLS)
def test_skill_format(skill: str) -> None:
    """Retain the pinned Agent Skills reference validator for each skill."""
    folder = validate_package.PACKAGE_ROOT / "skills" / skill
    subprocess.run(  # noqa: S603
        [executable("skills-ref"), "validate", folder], check=True
    )


def test_native_types() -> None:
    """Resolve PDF, browser and font imports under Python 3.12."""
    subprocess.run(  # noqa: S603
        [
            executable("pyrefly"),
            "check",
            "--config",
            TESTS / "pyproject.toml",
            "--python-interpreter-path",
            sys.executable,
        ],
        cwd=TESTS.parent,
        check=True,
    )
