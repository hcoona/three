"""Regression checks for the commands invoked by hk."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from repo.scripts import adr_index, commit_title, policy
from repo.tests.worktrees import copy_catalog_modules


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
    command = [sys.executable, "-m", "repo.scripts", "commit-title", str(message)]
    message.write_text("docs: Check the Title", encoding="utf-8")
    subprocess.run(command, check=True)
    message.write_text("docs: Check the title", encoding="utf-8")
    failed = subprocess.run(command, capture_output=True, text=True)
    assert failed.returncode == 1
    assert "title" in failed.stderr and "Title" in failed.stderr


@pytest.mark.parametrize("module", ["repo.scripts", "scripts"])
def test_command_dependencies(git_worktree: Path, module: str) -> None:
    """PLATFORM-001: package checks cover more than a single hook."""
    root = git_worktree
    folder = root / "repo/scripts"
    shutil.copytree(
        Path(__file__).parents[1] / "scripts",
        folder,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    event = json.dumps(
        {
            "cwd": str(root),
            "toolName": "edit",
            "toolArgs": {"path": "Orders/docs/00-human-input/brief.md"},
        }
    ).encode()

    def run(*args: str, data: bytes = b"") -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [sys.executable, "-E", "-S", "-B", "-m", module, *args],
            cwd=root if module == "repo.scripts" else root / "repo",
            input=data,
            capture_output=True,
        )

    assert run("script-policy").returncode == 0
    adapter = folder / "node_execution.py"
    source = adapter.read_bytes()
    adapter.unlink()
    refusal = run("protect-inputs", data=event)
    assert refusal.returncode == 0 and not refusal.stderr, refusal
    assert json.loads(refusal.stdout)["permissionDecision"] == "deny"
    message = root / "message"
    message.write_text("test: Inspect the Checkout", encoding="utf-8")
    assert run("commit-title", str(message)).returncode == 0
    # Even without the suite adapter, a native Git failure belongs to this command.
    failed = run("review-scope", "--base", "missing-revision")
    assert failed.returncode == 1 and not failed.stdout
    assert b"review-scope:" in failed.stderr and b"git" in failed.stderr
    assert b"Traceback" not in failed.stderr

    for failed in (run("test-node"), run("script-policy")):
        assert (
            failed.returncode
            and not failed.stdout
            and b"node_execution" in failed.stderr
        )

    adapter.write_bytes(source)
    (folder / "protect_inputs.py").unlink()
    for failed in (run("protect-inputs", data=event), run("script-policy")):
        assert (
            failed.returncode
            and not failed.stdout
            and b"protect_inputs" in failed.stderr
        )


def test_script_command_boundary(git_worktree: Path) -> None:
    """PLATFORM-001: a single parser can still host a second authority."""
    root = git_worktree
    shutil.copytree(
        Path(__file__).parents[1] / "scripts",
        root / "repo/scripts",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    entry = root / policy.ENTRY
    original = entry.read_text(encoding="utf-8")
    command = [sys.executable, "-B", "-m", "repo.scripts", "script-policy"]
    subprocess.run(command, cwd=root, check=True)
    for extra in (
        'checks.add_parser("owner-at")',
        'checks.add_parser("owner-at", aliases=["other-query"])',
    ):
        entry.write_text(
            original.replace(
                "    args = parser.parse_args()",
                f"    {extra}\n    args = parser.parse_args()",
            ),
            encoding="utf-8",
        )
        result = subprocess.run(command, cwd=root, capture_output=True, text=True)
        assert result.returncode == 1
        assert (
            "owner-at" in result.stderr and "engineering-platform.md" in result.stderr
        )
        if "aliases" in extra:
            assert "other-query" in result.stderr
    entry.write_text(original, encoding="utf-8")
    subprocess.run(command, cwd=root, check=True)


def test_adr_index(tmp_path: Path) -> None:
    index = tmp_path / "README.md"
    record = tmp_path / "0001-sample.md"
    (tmp_path / "0000-template.md").touch()
    index.write_text(
        "| [ADR-0001](0001-sample.md) | Example | Proposed |\n", encoding="utf-8"
    )

    def check() -> None:
        files = {path.relative_to(tmp_path) for path in tmp_path.glob("*.md")}
        adr_index.check_index(tmp_path, Path(), files, set())

    body = "# ADR-0001 — Example\n\n## Status\n\nProposed\n"
    record.write_text(body, encoding="utf-8", newline="\r\n")
    check()
    record.write_text(body.replace("Proposed", "Rejected"), encoding="utf-8")
    with pytest.raises(ValueError, match="index"):
        check()
    record.write_text(body.replace("Status", "State"), encoding="utf-8")
    with pytest.raises(ValueError, match="template"):
        check()
    record.write_text(body, encoding="utf-8")
    (tmp_path / "0001-duplicate.md").write_text(body, encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        check()


def test_decision_constraints(git_worktree: Path) -> None:
    """DEV-002: check the public command, including owner-local ADR numbers."""
    root = git_worktree
    copy_catalog_modules(root)
    (root / "repo/repoCatalog.pkl").write_text(
        'amends "verification/catalog/Catalog.pkl"\n'
        'components { ["App"] { primaryProject = "App.csproj" } }\n'
        'groups { ["Team"] { components { ["Lib"] { primaryProject = "Lib.csproj" } } } }\n'
        'jointContracts { ["Joint"] { participants { "App"; "Lib" } } }\n'
    )
    shutil.copytree(Path(__file__).parents[1] / "scripts", root / "repo/scripts")
    header = "# ADR-0001 — Example\n\n## Status\n\nAccepted\n"
    body = header + "\n## Confirmation\n\nReject a duplicated item.\n"
    prefix = "| [ADR-0001](0001-sample.md) | Example | Accepted |"
    row = (
        prefix + " [Apply](../rule.md#items) | "
        "[Test: reject duplicates](../../06-acceptance/items.md#items-001) |\n"
    )
    for scope, role in (
        (root / "repo", "repository"),
        (root / "App", "component"),
        (root / "Team", "group"),
        (root / "Joint", "joint-contract"),
    ):
        folder = scope / "docs/02-architecture/adr"
        folder.mkdir(parents=True)
        (folder / "0001-sample.md").write_text(body, encoding="utf-8", newline="\r\n")
        (folder / "README.md").write_text(row, encoding="utf-8")
        (folder.parent / "rule.md").write_text("## Items\nOne of each.\n")
        cases = scope / "docs/06-acceptance"
        cases.mkdir()
        (cases / "items.md").write_text("## ITEMS-001\nTry a duplicate.\n")
        (scope / "docs/README.md").write_text(
            f"- {role}: [ITEMS-001](06-acceptance/items.md#items-001) — [test_item](../tests/test_item.py)\n",
            encoding="utf-8",
        )

    def run(problem: str = "") -> None:
        result = subprocess.run(
            [sys.executable, "-m", "repo.scripts", "adr-index"],
            cwd=root,
            text=True,
            capture_output=True,
        )
        assert result.returncode == int(bool(problem)), result.stderr
        assert problem in result.stderr

    run()
    record = root / "App/docs/02-architecture/adr/0001-sample.md"
    record.write_text(
        header + "\n~~~\n## Confirmation\nSample\n~~~\n", encoding="utf-8"
    )
    run("Confirmation")
    record.write_text(
        header + "\n## Confirmation\n\n## Sources\nRule.\n", encoding="utf-8"
    )
    run("Confirmation")
    record.write_text(body, encoding="utf-8")
    index = root / "Joint/docs/02-architecture/adr/README.md"
    index.write_text(prefix + "\n")
    run("current rule")
    index.write_text(row.replace("items-001", "items-002"))
    run("invalid harness")
    index.write_text(row, encoding="utf-8")
    (root / "Joint/docs/README.md").write_text(
        "- joint-contract: [ITEMS-001](06-acceptance/items.md#items-001) — manual: review quotes\n",
        encoding="utf-8",
    )
    run("manual")
    index.write_text(row.replace("Test:", "Review:"), encoding="utf-8")
    rule = root / "repo/docs/02-architecture/rule.md"
    rule.write_text("## Obsolete\n")
    run("invalid rule")
    rule.write_text("## Items\nOne of each.\n")
    run()


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("review-adr/tests/install.sh", "true"),
        ("scripts/build.ps1", ""),
        ("verification/check.ts", ""),
        ("verification/old.pkl", ""),
        ("scripts/alternate", "#!/usr/bin/env node"),
        ("tools/standalone", "#!/bin/sh"),
        ("repo/build/direct.py", "print('unregistered')"),
        ("repo/build/tool.ts", "export {}"),
        ("repo/build/standalone", "#!/bin/sh"),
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
    if name.startswith("scripts/"):
        relocated = tmp_path / "repo" / name
        relocated.parent.mkdir(parents=True, exist_ok=True)
        file.rename(relocated)
        assert policy.violation(Path("repo") / name, tmp_path)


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


@pytest.mark.parametrize("pattern", ["scopes/App/tests", "scopes/*/tests"])
def test_shared_launcher(git_worktree: Path, pattern: str) -> None:
    """PLATFORM-001: inspect a test launcher without executing it."""
    root = git_worktree
    shutil.copytree(
        Path(__file__).parents[1] / "scripts",
        root / "repo/scripts",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (root / "pyproject.toml").write_text(f'[tool.pytest]\ntestpaths = ["{pattern}"]\n')
    owner = root / "scopes/App"
    directory = owner / "tests/nested"
    directory.mkdir(parents=True)
    (owner / "src").mkdir()
    (owner / "src/program").write_bytes(b"#!/usr/bin/env python3\n")
    (directory / "data").write_bytes(b"\xff\x00")
    (directory / "fixture.in").write_bytes(b"#!/bin/sh\n")
    check = [sys.executable, "-B", "-m", "repo.scripts", "script-policy"]
    subprocess.run(check, cwd=root, check=True)

    file = directory / "consume.sh"
    file.write_bytes(b"#!/bin/sh\n")
    for label in ("suffix", "new", "staged"):
        if label == "new":
            file = file.rename(directory / "consume")
        if label == "staged":
            subprocess.run(["git", "add", file], cwd=root, check=True)
        result = subprocess.run(check, cwd=root, capture_output=True, text=True)
        assert result.returncode == 1, label
        assert file.relative_to(root).as_posix() in result.stderr, label


def test_script_scope(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    for name in (
        "repo/scripts/adr_index.py",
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
