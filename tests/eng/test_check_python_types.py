"""Exercise workspace type selection with actual committed Git comparisons."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from .ci_workflow_shell import executable, fixture_path

SCRIPT = (
    Path(__file__).resolve().parents[2] / "eng/scripts/check_python_types.py"
)
MODULE = "src/member/src/demo.py"
LOCK = """\
[manifest]
members = ["member"]

[[package]]
name = "member"
source = { editable = "src/member" }
"""
CONFIG = """\
[tool.pyrefly]
project-includes = ["src/member"]
"""


def _git(root: Path, *args: str) -> str:
    return subprocess.check_output(  # noqa: S603
        ("git", *args),  # noqa: S607
        cwd=root,
        text=True,
    ).strip()


def _commit(root: Path) -> str:
    _git(root, "add", "--all")
    _git(
        root,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "-qm",
        "Fixture",
    )
    return _git(root, "rev-parse", "HEAD")


@pytest.fixture
def workspace(tmp_path: Path) -> tuple[Path, str]:
    """Create a repository with a locked type-check workspace and fake uv."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "uv.lock").write_text(LOCK)
    (root / "pyproject.toml").write_text(CONFIG)
    module = root / MODULE
    module.parent.mkdir(parents=True)
    module.write_text("count: int = 1\n")
    return root, _commit(root)


@pytest.mark.parametrize(
    ("operation", "selected"),
    [
        ("modify-member", True),
        ("delete-member-file", True),
        ("rename-out-of-member", True),
        ("lock-only", True),
        ("uv-config-only", True),
        ("scope-drift", True),
        ("unrelated", False),
        ("scholarly", False),
        ("full", True),
    ],
)
def test_type_check_selects_committed_inputs(
    workspace: tuple[Path, str],
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    *,
    selected: bool,
) -> None:
    """Check selection, drift rejection and UV failure propagation."""
    root, base = workspace
    if operation == "modify-member":
        (root / MODULE).write_text("count: int = 2\n")
    elif operation == "delete-member-file":
        (root / MODULE).unlink()
    elif operation == "rename-out-of-member":
        (root / MODULE).rename(root / "moved.py")
    elif operation == "lock-only":
        (root / "uv.lock").write_text(LOCK + "\n# Changed lock\n")
    elif operation == "uv-config-only":
        (root / "uv.toml").write_text("no-build = true\n")
    elif operation == "scope-drift":
        (root / "pyproject.toml").write_text(
            CONFIG.replace("src/member", "wrong")
        )
    elif operation == "scholarly":
        scholarly = root / "src/private/lib/scholarly-publication"
        scholarly.mkdir(parents=True)
        (scholarly / "plugin.py").write_text("value: int = 1\n")
    else:
        (root / "README.md").write_text("Unrelated\n")

    candidate = _commit(root)
    runtime = root.parent / "runner"
    runtime.mkdir()
    monkeypatch.setenv("RUNNER_TEMP", str(runtime))
    executable(
        runtime / "uv",
        """
import sys

if sys.argv[1:] == ["sync", "--locked", "--all-packages"]:
    sys.exit(0)
if sys.argv[1:] == [
    "run", "--locked", "--no-sync", "pyrefly", "check", "--config",
    "pyproject.toml", "--progress-bar", "no",
]:
    sys.exit(73)
sys.exit(99)
""",
    )
    monkeypatch.setenv("PATH", fixture_path(runtime, "git"))
    result = subprocess.run(  # noqa: S603
        (
            sys.executable,
            str(SCRIPT),
            "--base",
            base if operation != "full" else "",
            "--candidate",
            candidate,
            "--full",
            str(operation == "full").lower(),
        ),
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if operation == "scope-drift":
        assert result.returncode == 1
        assert (
            "project-includes must match locked uv member roots"
            in result.stderr
        )
    elif selected:
        assert result.returncode == 73
        assert "Checking the locked Python workspace" in result.stdout
    else:
        assert result.returncode == 0
        assert "Skipping Pyrefly" in result.stdout
    assert sorted(path.name for path in runtime.iterdir()) == ["git", "uv"]
