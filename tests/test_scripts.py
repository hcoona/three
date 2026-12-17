"""Regression checks for the commands invoked by hk."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import adr_index, commit_title, policy


@pytest.mark.parametrize(
    "subject",
    [
        "docs(adr): Link Decisions From the Index",
        "test: Update pytest Fixtures",
        "build: Run shfmt With mise and uv",
        "# comment\n\nfeat!: Add the CLI With hk and `uv run`\n\nbody",
        "fix: Use Python 3.15: A Quick Check",
        "fixup! feat: some prior commit",
        "Merge branch 'main'",
    ],
)
def test_accepted_title(subject: str) -> None:
    commit_title.check(subject)


@pytest.mark.parametrize(
    "subject",
    [
        "fix: ",
        "fix: add a Test",
        "feat: Add A Test",
        "docs: Add Tests with hk",
        "docs: Handle Errors: a Guide",
    ],
)
def test_incorrect_title(subject: str) -> None:
    with pytest.raises(ValueError):
        commit_title.check(subject)


def test_message_file_with_spaces(tmp_path: Path) -> None:
    message = tmp_path / "draft message"
    command = [sys.executable, "-m", "scripts", "commit-title", str(message)]
    message.write_text("docs: Check the Title", encoding="utf-8")
    subprocess.run(command, check=True)
    message.write_text("docs: Check the title", encoding="utf-8")
    failed = subprocess.run(command, capture_output=True, text=True)
    assert failed.returncode == 1
    assert "title" in failed.stderr and "Title" in failed.stderr


def test_adr_index(tmp_path: Path) -> None:
    index = tmp_path / "README.md"
    record = tmp_path / "0001-sample.md"
    (tmp_path / "0000-template.md").touch()
    index.write_text(
        "| [ADR-0001](0001-sample.md) | Example | Accepted |\n", encoding="utf-8"
    )
    body = "# ADR-0001 — Example\n\n## Status\n\nAccepted\n"
    record.write_text(body, encoding="utf-8", newline="\r\n")
    adr_index.check(tmp_path)
    record.write_text(body.replace("Accepted", "Rejected"), encoding="utf-8")
    with pytest.raises(ValueError, match="index"):
        adr_index.check(tmp_path)
    record.write_text(body.replace("Status", "State"), encoding="utf-8")
    with pytest.raises(ValueError, match="template"):
        adr_index.check(tmp_path)
    record.write_text(body, encoding="utf-8")
    (tmp_path / "0001-duplicate.md").write_text(body, encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        adr_index.check(tmp_path)


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("review-adr/tests/install.sh", "true"),
        ("scripts/build.ps1", ""),
        ("verification/check.ts", ""),
        ("verification/old.pkl", ""),
        ("scripts/alternate", "#!/usr/bin/env node"),
        ("tools/standalone", "#!/bin/sh"),
        ("scripts/cli.py", "from typer import Typer"),
        ("scripts/dispatch.py", "import click"),
        ("scripts/standalone.py", "print('hello')"),
        ("scripts/broken.py", "def"),
        ("run.cmd", ""),
        ("scripts/alternate.py", 'if __name__ == "__main__":\n    pass'),
        ("scripts/one_off.py", "# /// script\ndeps = []\n# ///"),
    ],
)
def test_forbidden_script(name: str, content: str, tmp_path: Path) -> None:
    file = tmp_path / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content, encoding="utf-8")
    assert policy.violation(Path(name), tmp_path)


@pytest.mark.parametrize("pattern", ["eng/tests", "*/tests"])
def test_shared_pytest_rules_follow_testpaths(tmp_path: Path, pattern: str) -> None:
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    (tmp_path / "pyproject.toml").write_text(
        f'[tool.pytest]\ntestpaths = ["tests", "{pattern}"]\n'
    )
    for directory in ("tests", "eng/tests"):
        tests = tmp_path / directory
        tests.mkdir(parents=True)
        (tests / "Unit.cs").touch()
        (tests / "test_cli.py").write_text("def test_app(): pass\n")
        policy.check(tmp_path)
        runner = tests / "runner.py"
        runner.write_text("print('wrong entry')\n")
        with pytest.raises(ValueError, match="runner.py"):
            policy.check(tmp_path)
        runner.unlink()


def test_skill_commands_are_not_repository_entry_points(git_worktree: Path) -> None:
    root = git_worktree
    package = root / "Plugin/src/plugin"
    skill = package / "skills/annotate"
    commands = skill / "scripts"
    commands.mkdir(parents=True)
    app = commands / "render.py"
    app.write_text("if __name__ == '__main__': pass\n")
    for marker in (package / "apm.yml", package / "plugin.json", skill / "SKILL.md"):
        with pytest.raises(ValueError, match="render.py"):
            policy.check(root)
        marker.touch()

    assert policy.check(root) == {
        Path(".agents/skills/annotate/scripts/render.py"): app.relative_to(root)
    }
    for path in (package / "scripts/check.py", commands / "other.sh"):
        path.parent.mkdir(exist_ok=True)
        path.touch()
        with pytest.raises(ValueError, match=path.name):
            policy.check(root)
        path.unlink()

    second = root / "Nested/Other/src/other"
    shutil.copytree(package, second)
    with pytest.raises(ValueError, match="both supply"):
        policy.check(root)
    assert policy.skill_deployment(root, app.relative_to(root)) is not None
    support = root / "tests/src/plugin"
    shutil.copytree(package, support)
    misplaced = support / app.relative_to(package)
    assert policy.skill_deployment(root, misplaced.relative_to(root)) is None


def test_script_scope(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    for name in (
        "scripts/adr_index.py",
        "verification/helper.py",
        "verification/catalog/Catalog.pkl",
        "verification/catalog/Export.pkl",
        "repoCatalog.pkl",
        "hk.pkl",
        "vitest.config.ts",
        "eslint.config.mjs",
        "Client/src/index.ts",
        "Client/tests/example.test.js",
        "Library/src/Program.cs",
        "Parser/src/__main__.py",
    ):
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch()
    (tmp_path / ".gitignore").write_text(".venv/\n", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv/activate.bat").touch()
    policy.check(tmp_path)
    bad = tmp_path / "extra check.SH"
    bad.touch()
    with pytest.raises(ValueError, match="extra check"):
        policy.check(tmp_path)
    subprocess.run(["git", "add", bad.name], cwd=tmp_path, check=True)
    with pytest.raises(ValueError, match="extra check"):
        policy.check(tmp_path)
