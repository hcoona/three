"""INPUT-001 checks on synthetic events. Tool arguments are never executed."""

import json
import subprocess
from pathlib import Path

import pytest

from repo.scripts import protect_inputs

ROOT = Path(__file__).resolve().parents[1]
NOTE = "docs/00-human-input/note.md"


@pytest.mark.parametrize(
    "action", ["Add File", "Delete File", "Update File", "Move to"]
)
def test_whole_codex_patch(tmp_path: Path, action: str) -> None:
    event = {
        "cwd": str(tmp_path / "Shop"),
        "tool_name": "apply_patch",
        "tool_input": {
            "command": (
                "*** Begin Patch\n*** Update File: README.md\n"
                f"*** {action}: Orders/{NOTE}\n*** End Patch"
            )
        },
    }
    result = protect_inputs.check(tmp_path, event)
    assert result and result["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert result["hookSpecificOutput"]["hookEventName"] == "PreToolUse"


def test_citation_in_patch_body(tmp_path: Path) -> None:
    patch = f"*** Begin Patch\n*** Add File: docs/guide.md\n+*** Delete File: {NOTE}\n*** End Patch"
    event = {
        "cwd": str(tmp_path),
        "tool_name": "apply_patch",
        "tool_input": {"command": patch},
    }
    assert protect_inputs.check(tmp_path, event) is None


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("create", {"path": NOTE}),
        ("edit", json.dumps({"path": f"../Orders/{NOTE}"})),
        ("str_replace_editor", {"command": "insert", "path": NOTE}),
        (
            "apply_patch",
            {"input": f"*** Begin Patch\n*** Delete File: {NOTE}\n*** End Patch"},
        ),
        ("edit", {}),
    ],
)
def test_copilot_write(tmp_path: Path, tool: str, args: object) -> None:
    result = protect_inputs.check(
        tmp_path, {"cwd": str(tmp_path / "Orders"), "toolName": tool, "toolArgs": args}
    )
    assert result and result["permissionDecision"] == "deny"
    assert result["permissionDecisionReason"]


@pytest.mark.parametrize("tool", ["edit_file", "write_file", "run_command"])
def test_antigravity(tmp_path: Path, tool: str) -> None:
    for name, outcome in [(NOTE, "deny"), ("docs/requirements.md", "allow")]:
        args = (
            {"CommandLine": f"touch {name}"}
            if tool == "run_command"
            else {"Path": name}
        )
        event = {"cwd": str(tmp_path), "toolCall": {"name": tool, "args": args}}
        result = protect_inputs.check(tmp_path, event)
        assert result and result["decision"] == outcome


def test_aliases(tmp_path: Path) -> None:
    originals = (tmp_path / NOTE).parent
    originals.mkdir(parents=True)
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(originals, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"Directory links unavailable: {error}")
    outgoing = originals / "out"
    outgoing.symlink_to(tmp_path, target_is_directory=True)
    for target in (
        alias / "new.md",
        outgoing / "new.md",
        tmp_path / "DOCS/00-human-input/new.md",
    ):
        assert protect_inputs.protected(tmp_path, target)
    assert not protect_inputs.protected(tmp_path, originals / "../requirements.md")
    assert not protect_inputs.protected(
        tmp_path, tmp_path / "docs/00-human-input-examples/a"
    )


@pytest.mark.parametrize(
    "command",
    [
        f"echo text >>'{NOTE}'",
        f"printf x > 工程/{NOTE}",
        f'printf "%s" "$value" > {NOTE}',
        f"cat <<'END' > {NOTE}\nexample\nEND\n",
        f"echo ok >& {NOTE}",
        f"mode=fast touch {NOTE}",
        f'if test -d dirs; then printf "%s" example > {NOTE}; fi',
        f"for i in a b; do touch {NOTE}; done",
        f'echo "$(printf ok > {NOTE})"',
        f'cp "$source" {NOTE}',
        "printf ok > 'Team docs'/docs/00-\"human\"-input/input.md",
        r"touch My\ Project/docs/00-hum\an-input/note.md",
        "(cd docs && echo ok > 00-human-input/input.md)",
        "cd docs && { echo ok; } | tee 00-human-input/input.md",
        f"printf '# heading' > {NOTE}",
        "cd docs/00-human-input # enter docs\necho x > input.md",
        "cd docs && echo text > 00-human-input/note.md",
        f"printf text | tee -a '{NOTE}'",
        f"printf '' | tee {NOTE}",
        f"sed -i '' 's/old/new/' {NOTE}",
        f'sed -i"$ext" -e s/a/b/g {NOTE}',
        f'sed --in-place="$ext" s/a/b/g {NOTE}',
        f'sed "-i$ext" -e s/a/b/g {NOTE}',
        f'sed "--in-place=$ext" s/a/b/g {NOTE}',
        "cd docs/00-human-input || exit 1; echo x > note.md",
        f"tee<README.md {NOTE}",
        f"tee<<<hello {NOTE}",
        f"tee <<< '|' {NOTE}",
        f"tee <<< '<' {NOTE}",
        f"tee '<' {NOTE}",
        f"printf x > Team#1/{NOTE}",
        f"cat README.md<index.txt >{NOTE}",
        f"cat README.md | grep '<' > {NOTE}",
        f"printf '<<' | tee {NOTE}",
        f"printf '<<<'; rm {NOTE}",
        f"echo '<' && touch {NOTE}",
        f"echo '>' >> {NOTE}",
        f"sed -i 's/a/b/' {NOTE}",
        f"sed -i --expression=s/old/new/ {NOTE}",
        f"sed -i -es/a/b/ {NOTE}",
        f"sed -i --file=changes.sed {NOTE}",
        f"cp README.md {NOTE}",
        "cp -t docs/00-human-input sample.md",
        "cp -at docs/00-human-input sample.md",
        "install -Dt docs/00-human-input sample.md",
        "cp -tdocs/00-human-input sample.md",
        "install --target-directory=docs/00-human-input sample.md",
        f"git mv {NOTE} derived.md",
        f"git mv -f existing.md {NOTE}",
        f"mv derived.md {NOTE}",
        "rm -rf Shop",
        "git rm -r Shop/Orders/docs",
        "git mv Shop/Orders/docs Shop/Orders/notes",
        "mv Shop/Orders/docs/00-human-input Shop/Orders/notes",
    ],
)
def test_shell_writes(tmp_path: Path, command: str) -> None:
    (tmp_path / "Shop/Orders" / NOTE).parent.mkdir(parents=True)
    event = {
        "cwd": str(tmp_path),
        "tool_name": "Bash",
        "tool_input": {"command": command},
    }
    result = protect_inputs.check(tmp_path, event)
    assert result and result["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize(
    "command",
    [
        f"cat {NOTE}",
        f"cat <<'END' > guide.md\nrm {NOTE}\nEND\n",
        f"printf '%s' 'rm {NOTE}' > guide.md",
        f"test value \\> {NOTE}",
        f'cp {NOTE} "$destination"',
        'touch "$destination"',
        "(cd docs/00-human-input && cat note.md)\ntouch guide.md",
        "cd docs/00-human-input | tee guide.md",
        f"cp {NOTE} copy.md",
        f"cp -t archive {NOTE}",
        f"tee<{NOTE} archive.md",
        "grep '<' README.md > derived.md",
        "printf '<<' | tee derived.md",
        "tee -a docs/derived.md <<< '<'",
        "echo '>'",
        "echo '|'",
        "printf ''",
        "cd docs/00-human-input || echo x > guide.md",
        f"cp -at archive {NOTE}",
        f"sed -i -f {NOTE} derived.md",
        f'sed -i"$ext" -f {NOTE} derived.md',
        f'sed -e "$expression" {NOTE}',
        f"sed -i 's|{NOTE}|derived.md|' guide.md",
        f"cat README.md # echo text > {NOTE}\necho ok",
        "cd docs # open docs\ncat 00-human-input/note.md",
        "git commit -m 'docs: Check References\n\nKeep #1 open.'",
        f"git add -- {NOTE}",
        f"git diff --cached -- {NOTE}",
        "git commit -m 'docs: Record the New Decision'",
        f"git mv -- {NOTE} Orders/{NOTE}",
        "mkdir -p Orders/docs/00-human-input",
        "git mv Shop/Orders Shop/Invoices",
        f"echo '{NOTE}' > derived.md",
        "rm -rf Shop/tests",
    ],
)
def test_shell_controls(tmp_path: Path, command: str) -> None:
    (tmp_path / "Shop/Orders" / NOTE).parent.mkdir(parents=True)
    event = {"cwd": str(tmp_path), "toolName": "bash", "toolArgs": {"command": command}}
    assert protect_inputs.check(tmp_path, event) is None


def test_quoted_punctuation_is_data(tmp_path: Path) -> None:
    for literal in ("|", "&&", ";", "<", "<<", "<<<", ">", ">>", "#"):
        for operand in (
            f"'{literal}'",
            f'"{literal}"',
            "".join("\\" + c for c in literal),
        ):
            for path, blocked in [(NOTE, True), ("docs/guide.md", False)]:
                for command in (
                    f"tee <<< {operand} {path}",
                    f"printf {operand} | tee {path}",
                    f"echo {operand} > {path}",
                ):
                    assert (
                        protect_inputs.shell_violation(tmp_path, tmp_path, command)
                        is blocked
                    ), command


def test_shell_syntax_is_never_executed(tmp_path: Path) -> None:
    marker = tmp_path / "executed"
    command = f"""printf "%s" "$(touch '{marker}')" > {NOTE}"""
    assert protect_inputs.shell_violation(tmp_path, tmp_path, command)
    assert not marker.exists()


def test_missing_shell_parser(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    event = {"cwd": str(tmp_path), "toolName": "bash", "toolArgs": {"command": "pwd"}}
    result = protect_inputs.check(tmp_path, event)
    assert result and result["permissionDecision"] == "deny"
    assert "mise install --locked" in result["permissionDecisionReason"]
    event.update(toolName="edit", toolArgs={"path": "guide.md"})
    assert protect_inputs.check(tmp_path, event) is None
    event.update(toolArgs={"path": NOTE})
    result = protect_inputs.check(tmp_path, event)
    assert result and result["permissionDecision"] == "deny"


def test_invalid_shell_syntax(tmp_path: Path) -> None:
    event = {
        "cwd": str(tmp_path),
        "toolName": "bash",
        "toolArgs": {"command": "echo >"},
    }
    result = protect_inputs.check(tmp_path, event)
    assert result and result["permissionDecision"] == "deny"
    assert "Cannot determine write targets" in result["permissionDecisionReason"]


def test_preserve_selection_and_reject_overwrite(git_worktree: Path) -> None:
    source = git_worktree / NOTE
    source.parent.mkdir(parents=True)
    source.write_bytes(b"first\n")
    target = source.with_name("old.md")
    target.write_bytes(b"occupied\n")
    subprocess.run(["git", "add", "."], check=True, cwd=git_worktree)
    source.write_bytes(b"first\nsecond\n")
    event = {
        "cwd": str(git_worktree),
        "toolName": "bash",
        "toolArgs": {"command": f"git mv -f {NOTE} docs/00-human-input/old.md"},
    }
    result = protect_inputs.check(git_worktree, event)
    assert result and result["permissionDecision"] == "deny"
    assert (
        subprocess.check_output(["git", "show", f":{NOTE}"], cwd=git_worktree)
        == b"first\n"
    )
    assert source.read_bytes() == b"first\nsecond\n"
    assert target.read_bytes() == b"occupied\n"


def test_hook_from_subdirectory() -> None:
    cwd = ROOT / "docs"
    for tool, args, denied in (
        ("edit", {"path": "00-human-input/note.md"}, True),
        (
            "str_replace_editor",
            {"command": "insert", "path": "00-human-input/note.md"},
            True,
        ),
        (
            "str_replace_editor",
            {"command": "view", "path": "00-human-input/note.md"},
            False,
        ),
        ("view", {"path": "00-human-input/note.md"}, False),
        ("bash", {"command": "echo note > 00-human-input/note.md"}, True),
        ("bash", {"command": 'cp 00-human-input/note.md "$destination"'}, False),
    ):
        event = {
            "cwd": str(cwd),
            "toolName": tool,
            "toolArgs": args,
        }
        result = subprocess.run(
            ["mise", "run", "--quiet", "--raw", "protect-inputs"],
            input=json.dumps(event),
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True,
        )
        if denied:
            assert json.loads(result.stdout)["permissionDecision"] == "deny"
        else:
            assert result.stdout == ""
