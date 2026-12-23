"""Verify the workspace's locked local skill and hook deployments."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from repo.scripts import policy
from scopes.eng.tests.test_impact import commit, git

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.apm
def test_workspace_install(apm_workspace: Path) -> None:
    workspace = apm_workspace
    for name in (
        "develop-behavior",
        "review-adr",
        "review-docs",
        "review-verification",
    ):
        source = ROOT / "scopes" / name / "src" / name
        deployed = workspace / ".agents/skills" / name
        expected = {p.relative_to(source) for p in source.rglob("*") if p.is_file()}
        assert {Path("SKILL.md"), Path("apm.yml")} <= expected
        actual = {p.relative_to(deployed) for p in deployed.rglob("*") if p.is_file()}
        assert actual == expected
        for filename in expected:
            file = deployed / filename
            assert file.read_bytes() == (source / filename).read_bytes()
            subprocess.run(
                ["git", "check-ignore", "-q", file.relative_to(workspace)],
                cwd=workspace,
                check=True,
            )
    check_skill_commands(ROOT, workspace)
    check_hooks(workspace)
    subprocess.run(["apm", "audit", "--ci"], cwd=workspace, check=True)
    assert (workspace / "apm.lock.yaml").read_bytes() == (
        ROOT / "apm.lock.yaml"
    ).read_bytes()


def check_skill_commands(root: Path, workspace: Path) -> None:
    for target, source in policy.check(root).items():
        # A scripts/ directory inside a skill isn't sufficient: the same
        # resource must reach a fresh consumer through the frozen lock.
        deployed = workspace / target
        assert deployed.is_file() and not deployed.is_symlink(), source
        assert deployed.read_bytes() == (root / source).read_bytes(), source
        subprocess.run(["git", "check-ignore", "-q", target], cwd=root, check=True)


def test_missing_plugin_resource(git_worktree: Path, tmp_path: Path) -> None:
    plugin = git_worktree / "Reader/src/reader"
    skill = plugin / "skills/read"
    (skill / "scripts").mkdir(parents=True)
    for marker in (plugin / "apm.yml", plugin / "plugin.json", skill / "SKILL.md"):
        marker.touch()
    source = skill / "scripts/check.py"
    source.write_text("print('current')\n")
    (git_worktree / ".gitignore").write_text("/.agents/skills/read/\n")
    workspace = tmp_path / "consumer"
    deployed = workspace / ".agents/skills/read/scripts/check.py"
    with pytest.raises(AssertionError, match="check.py"):
        check_skill_commands(git_worktree, workspace)
    deployed.parent.mkdir(parents=True)
    deployed.write_text("print('old')\n")
    with pytest.raises(AssertionError, match="check.py"):
        check_skill_commands(git_worktree, workspace)
    deployed.write_bytes(source.read_bytes())
    check_skill_commands(git_worktree, workspace)


def check_hooks(workspace: Path) -> None:
    def deployed(path: str) -> dict:
        subprocess.run(["git", "check-ignore", "-q", path], cwd=workspace, check=True)
        target = workspace / path
        assert target.is_file() and not target.is_symlink()
        return json.loads(target.read_text(encoding="utf-8"))

    copilot = deployed(".github/hooks/protect-inputs-originals.json")
    codex = deployed(".codex/hooks.json")
    agy = deployed(".agents/hooks.json")
    (entry,) = copilot["hooks"]["preToolUse"]
    # A frozen lock can reproduce a broken declaration. Check the native
    # command shapes independently of the package and its recorded hashes.
    command = {"type": "command", "command": "mise run --quiet --raw protect-inputs"}
    assert type(copilot["version"]) is int and copilot["version"] == 1
    assert set(entry["matcher"].split("|")) == {
        "edit",
        "str_replace_editor",
        "apply_patch",
        "create",
        "bash",
        "powershell",
    }
    assert entry == command | {"matcher": entry["matcher"], "timeoutSec": 5}
    (patch,) = codex["hooks"]["PreToolUse"]
    assert set(patch["matcher"].split("|")) == {"Edit", "Write", "Bash"}
    (tools,) = agy["apm"]["PreToolUse"]
    assert set(tools["matcher"].split("|")) == {
        "edit_file",
        "write_file",
        "run_command",
    }
    for group in (patch, tools):
        assert group == {
            "matcher": group["matcher"],
            "hooks": [command | {"timeout": 5}],
        }


@pytest.mark.apm
def test_completion_install(apm_workspace: Path) -> None:
    """STOP-001: the events must survive the same install as the write guard."""
    root = apm_workspace
    check_hooks(root)
    task = "mise run --quiet --raw eng -- agent hook "
    for file, section, start, stop in (
        (
            ".github/hooks/agent-completion-feedback.json",
            "hooks",
            "sessionStart",
            "agentStop",
        ),
        (".codex/hooks.json", "hooks", "SessionStart", "Stop"),
        (".agents/hooks.json", "apm", "SessionStart", "Stop"),
    ):
        target = root / file
        assert target.is_file() and not target.is_symlink()
        subprocess.run(["git", "check-ignore", "-q", file], cwd=root, check=True)
        doc = json.loads(target.read_bytes())
        events = doc[section]
        for name, operation in ((start, "start"), (stop, "stop")):
            command = {"type": "command", "command": task + operation}
            if start == "sessionStart":
                assert doc["version"] == 1
                assert events[name] == [command | {"timeoutSec": 30}]
            else:
                expected = command | {"timeout": 30}
                assert events[name] == (
                    [{"hooks": [expected]}] if section == "hooks" else [expected]
                )
        assert events.keys() == (
            {start, stop} if start == "sessionStart" else {start, stop, "PreToolUse"}
        )

    # Exercise the actual deployed command from the trusted project, not
    # a source import. The host event is simulated; CI needs no account.
    commit(root)
    cwd = root / "repo"
    env = {k: v for k, v in os.environ.items() if not k.startswith("ENG_AGENT_")}
    env.pop("VIRTUAL_ENV", None)
    env.update(
        MISE_TRUSTED_CONFIG_PATHS=str(root), XDG_CACHE_HOME=str(root.parent / "cache")
    )
    deployed = json.loads((root / ".codex/hooks.json").read_bytes())["hooks"]

    def invoke(name, **values):
        command = deployed[name][0]["hooks"][0]["command"].split()
        payload = dict(
            cwd=str(cwd), session_id="example", hook_event_name=name, **values
        )
        proc = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            capture_output=True,
            timeout=30,
            input=json.dumps(payload).encode(),
            check=True,
        )
        return json.loads(proc.stdout)

    assert invoke("SessionStart", source="startup") == {}
    assert invoke("Stop", turn_id="one", stop_hook_active=False) == {}
    (cwd / "tests/README.md").write_text("Different checkout.\n")
    result = invoke("Stop", turn_id="two", stop_hook_active=False)
    assert (
        result["decision"] == "block"
        and git(root, "rev-parse", "HEAD") in result["reason"]
    )
    assert invoke("Stop", turn_id="two", stop_hook_active=True) == {}
    assert git(root, "status", "--porcelain") == "M repo/tests/README.md"
