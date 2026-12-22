"""Consume the Linux x64 NativeAOT package without using a host profile or service."""

import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

from repo.tests.library import check_readme

OWNER = Path(__file__).resolve().parents[1]
NAME = "coding-agent-notifier"
FILES = {
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "COPYING",
    "COPYING.LESSER",
    "LGPL-3.0-linking-exception.txt",
    "THIRD-PARTY-NOTICES.TXT",
}


def unpack(tmp_path: Path, publish: Path) -> Path:
    paths = {p.name for p in publish.iterdir()} - {NAME + ".dbg"}
    assert paths == FILES | {NAME}
    root = tmp_path / "unpacked"
    archive = tmp_path / "portable.tar.gz"
    with tarfile.open(archive, "x:gz") as out:
        for name in sorted(paths):
            out.add(publish / name, arcname=name, recursive=False)
    with tarfile.open(archive) as package:
        assert package.getnames() == sorted(paths)
        for member in package:
            assert member.isfile()
            assert member.mode == (0o755 if member.name == NAME else 0o644)
        package.extractall(root, filter="data")
    for name in FILES:
        assert (root / name).read_bytes() == (OWNER / name).read_bytes()
    guide = (root / "README.md").read_text(encoding="utf-8")
    check_readme(guide, paths)
    assert "[isolated comparison](https://github.com/hcoona/three/blob/" in guide
    assert "/docs/harness-observations.md#agent-host-comparison)" in guide
    binary = root / NAME
    assert binary.read_bytes() == (publish / NAME).read_bytes()
    return binary


def profile(root: Path, tools: Path) -> dict[str, str]:
    home = root / "home"
    home.mkdir()
    tools.mkdir()
    (tools / "python3").symlink_to(sys.executable)
    peer = tools / "gopass"
    shutil.copyfile(OWNER / "tests/fixtures/gopass.in", peer)
    peer.chmod(0o700)
    return {
        "HOME": str(home),
        "COPILOT_HOME": str(home / "copilot"),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "PATH": str(tools),
        "TMPDIR": str(root),
        "LANG": "C.UTF-8",
    }


def session(
    home: Path, extension: Path, installed: Path, spool: Path, env: dict[str, str]
) -> tuple[Path, list[str]]:
    sdk = home / "node_modules/@github/copilot-sdk"
    sdk.mkdir(parents=True)
    (sdk / "package.json").write_text(
        json.dumps({"type": "module", "exports": {"./extension": "./extension.mjs"}})
    )
    shutil.copyfile(OWNER / "tests/fixtures/sdk.mjs.in", sdk / "extension.mjs")
    node = shutil.which("node")
    assert node
    launches = subprocess.check_output(
        [node, extension],
        env={**env, "PATH": str(sdk)},
        cwd=home,
        stdin=subprocess.DEVNULL,
        timeout=30,
    )
    (call,) = json.loads(launches)
    (event,) = spool.iterdir()
    assert event.is_file() and not event.is_symlink()
    assert call["program"] == str(installed)
    assert call["args"] == ["copilot-cli", "session-event", "--event-file", str(event)]
    assert call["options"]["cwd"] == str(spool)
    assert call["options"]["detached"] is True and call["options"]["stdio"] == "ignore"
    record = json.loads(event.read_bytes())
    assert record["session_id"] == "test-session"
    assert record["event_id"] == "idle-1"
    assert record["event_type"] == "session_idle"
    assert record["cwd"] == str(home)
    assert record["summary"] == "Root answer"
    return event, call["args"]


def consume(binary: Path, version: str, root: Path) -> None:
    tools = root / "tools"
    env = profile(root, tools)
    home = Path(env["HOME"])
    copilot = Path(env["COPILOT_HOME"])
    app = home / "install"
    installed = app / NAME
    extension = copilot / "extensions" / NAME / "extension.mjs"
    spool = app / "copilot-cli-events"

    def run(exe: Path, *args: str, status: int = 0) -> str:
        result = subprocess.run(
            [exe, *args],
            env=env,
            cwd=binary.parent,
            stdin=subprocess.DEVNULL,
            timeout=30,
            text=True,
            capture_output=True,
        )
        output = result.stdout + result.stderr
        assert result.returncode == status, output
        return output

    assert "Required command was not provided." in run(binary, status=1)
    assert run(binary, "--version").strip() == version
    help_text = run(binary, "--help")
    assert (
        "copilot-cli" in help_text and "user " in help_text and "hook " not in help_text
    )
    options = ("--install-root", str(app))
    install = ("user", "install", *options, "--skip-secret-prompt")
    # A foreign extension must survive a rejected fresh install.
    extension.parent.mkdir(parents=True)
    extension.write_bytes(b"// user\n")
    assert "not managed" in run(binary, *install, status=1)
    assert extension.read_bytes() == b"// user\n" and not installed.exists()
    extension.unlink()

    run(binary, *install)
    assert installed.read_bytes() == binary.read_bytes()
    assert os.access(installed, os.X_OK)

    def no_local_hooks() -> None:
        assert not (copilot / "hooks").exists()
        assert not (home / ".config/Code/User/settings.json").exists()
        assert not (home / ".vscode-server/data/Machine/settings.json").exists()

    no_local_hooks()
    assert "Runtime activation is not checked" in run(
        installed, "user", "health", *options
    )
    event, send = session(home, extension, installed, spool, env)
    pending = event.read_bytes()
    other = spool / "user.json"
    other.write_bytes(b"unrelated")
    run(binary, *install)
    no_local_hooks()
    assert event.read_bytes() == pending
    queries = (home / "queries").read_text().splitlines()
    assert set(queries) == {
        "version",
        "show coding-agent-notifier/telegram/telegram-bot-token",
        "show coding-agent-notifier/telegram/telegram-chat-id",
    }
    # No credential source can be reached by the worker. A failed delivery
    # restores the original file. A pre-dispatch cancellation consumes it.
    (tools / "gopass").unlink()
    assert "Telegram credentials are missing" in run(installed, *send, status=1)
    assert event.read_bytes() == pending
    marker = Path(str(event) + ".cancelled")
    marker.touch()
    run(installed, *send)
    assert not marker.exists() and not event.exists()
    event.write_bytes(pending)
    run(binary, "user", "uninstall", *options)
    assert not installed.exists() and not extension.exists() and not event.exists()
    assert list(spool.iterdir()) == [other] and other.read_bytes() == b"unrelated"
    no_local_hooks()


def test_notifier_package(tmp_path: Path) -> None:
    assert sys.platform == "linux" and platform.machine() == "x86_64"
    publish = tmp_path / "publish"
    output = subprocess.check_output(
        [
            "dotnet",
            "publish",
            OWNER / "src/CodingAgentNotifier.csproj",
            "-c",
            "Release",
            "-r",
            "linux-x64",
            "--self-contained",
            "true",
            "-p:RestoreLockedMode=true",
            "--artifacts-path",
            tmp_path / "build",
            "-o",
            publish,
            "-getProperty:AssemblyInformationalVersion,GitCommitId,GitVersionBaseDirectory",
        ],
        text=True,
    )
    props = json.loads(output)["Properties"]
    head = subprocess.check_output(
        ["git", "-C", OWNER, "rev-parse", "HEAD"], text=True
    ).strip()
    assert Path(props["GitVersionBaseDirectory"]) == OWNER
    assert props["GitCommitId"] == head
    version = props["AssemblyInformationalVersion"]
    assert version.endswith("+" + head[:7])
    consume(unpack(tmp_path, publish), version, tmp_path)
