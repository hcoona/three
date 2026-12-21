"""Pause real Git ref updates at observable transaction boundaries on Linux."""

import json
import os
import socket
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

_REPLY_COMMANDS = {"start", "prepare", "commit", "abort"}


class _ProtocolError(RuntimeError):
    """Report a Git reply the capture cannot interpret."""


def _checkpoint(
    event: str, replacement: str | None = None, expected: str | None = None
) -> bool:
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(30)
        conn.connect(os.environ["WORKSPACE_TRACE_SOCKET"])
        row = {"event": event, "replacement": replacement, "expected": expected}
        conn.sendall(json.dumps(row).encode() + b"\n")
        return conn.recv(1) == b"+"


def snapshot(database: Path) -> dict:
    """Read the proposal, events and final tuple in one independent WAL snapshot."""
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        head, status, requested, outcome = db.execute(
            "SELECT head_oid, status, requested, last_outcome FROM proposals WHERE id=1"
        ).fetchone()
        events = [
            json.loads(meta)
            for (meta,) in db.execute(
                """SELECT meta_json FROM causal_log WHERE author='coordinator'
                AND kind='proposal' AND dedup_key='proposal:1' ORDER BY seq"""
            )
        ]
        return dict(
            head=head,
            status=status,
            requested=bool(requested),
            outcome=outcome,
            events=events,
            publication=dict(
                db.execute(
                    "SELECT key, value FROM meta "
                    "WHERE key IN ('final_verdict', 'final_attempt', 'final_oid')"
                )
            ),
        )


def _audit(
    kind: str, *, target: str = "", tx: int = 0, head: str = "", code: int = -1
) -> None:
    destination = os.environ.get("WORKSPACE_TRACE_RECOVERY")
    if not destination:
        return
    event: dict = {"kind": kind}
    if kind != "mutation":
        # The capture uses a real Git files backend. Keep the lock inode
        # independent of the Git process ID observed by the protocol relay.
        lock = Path(".git", os.environ["WORKSPACE_TRACE_TARGET"] + ".lock")
        event.update(
            target=target,
            head=head,
            code=code,
            tx=tx,
            lock=str(lock.stat().st_ino) if lock.exists() else "",
            row=snapshot(Path(os.environ["WORKSPACE_TRACE_DATABASE"])),
        )
    with Path(destination).open("a") as stream:
        print(json.dumps(event, separators=(",", ":")), file=stream)


def _reply_event(command: str, reply: bytes) -> str:
    if command == "prepare" and reply == b"prepare: ok\n":
        return "prepared"
    if command == "prepare" and not reply:
        return "prepare_failed"
    if command == "commit" and reply == b"commit: ok\n":
        return "cas"
    message = f"Unexpected Git {command} reply {reply!r}"
    raise _ProtocolError(message)


def _relay_protocol(git: subprocess.Popen, target: str) -> None:
    if git.stdin is None or git.stdout is None:
        message = "Git was started without protocol pipes"
        raise _ProtocolError(message)

    update = None
    verify = None
    held = False
    gates = "WORKSPACE_TRACE_RECOVERY" not in os.environ
    for line in sys.stdin.buffer:
        command, *operands = line.decode("ascii").split()
        if command == "verify" and operands[:1] == [target]:
            _, verify = operands
        if operands[:1] == [target] and command in {
            "update",
            "create",
            "delete",
        }:
            _audit("mutation")
            replacement, expected = [*operands[1:], None, None][:2]
            update = (replacement, expected)

        if (
            update is not None
            and gates
            and command == "commit"
            and not _checkpoint("precommit", *update)
        ):
            break

        if held and command in {"commit", "abort"}:
            _audit("release", target=verify or "", tx=git.pid)
            held = False
        git.stdin.write(line)
        git.stdin.flush()
        if command not in _REPLY_COMMANDS:
            continue
        reply = git.stdout.readline()
        if verify and command == "prepare":
            held = reply == b"prepare: ok\n"
            _audit("prepared" if held else "blocked", target=verify or "", tx=git.pid)
        if (
            update is not None
            and gates
            and command in {"prepare", "commit"}
            and not _checkpoint(_reply_event(command, reply), *update)
        ):
            break
        if not reply:
            break
        sys.stdout.buffer.write(reply)
        sys.stdout.buffer.flush()
        if command in {"start", "commit", "abort"}:
            update = verify = None
    if held:
        # The caller closed its pipe. Sample before passing EOF to Git.
        _audit("release", target=verify or "", tx=git.pid)


def _forward(args: list[str], real: str, target: str) -> int:
    with subprocess.Popen(  # noqa: S603 (proxy launches the resolved Git binary)
        [real, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as git:
        try:
            _relay_protocol(git, target)
        finally:
            # EOF lets Git cancel a prepared transaction and release its lock.
            if git.stdin is not None:
                git.stdin.close()
            try:
                git.wait(timeout=10)
            except subprocess.TimeoutExpired:
                git.kill()
                raise
        return git.returncode


def main() -> int:
    """Relay only this disposable run's Git invocations."""
    args = sys.argv[1:]
    real = os.environ["WORKSPACE_TRACE_GIT"]
    if args == ["--candidate-check"]:
        if not _checkpoint("checking"):
            return 1
        args = ["rev-parse", "--verify", "HEAD"]
    elif directory := os.environ.get("WORKSPACE_TRACE_INIT"):
        if "worktree" in args and "add" in args:
            state = Path(directory)
            uri = (state / "run.sqlite").as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as db:
                values = dict(db.execute("SELECT key,value FROM meta"))
            with (state / "bindings.jsonl").open("a") as stream:
                print(json.dumps(values), file=stream)
    else:
        target = os.environ["WORKSPACE_TRACE_TARGET"]
        if "update-ref" in args and "--stdin" in args:
            return _forward(args, real, target)
        if "update-ref" in args and target in args:
            _audit("mutation")
        if "WORKSPACE_TRACE_RECOVERY" in os.environ and "--is-ancestor" in args:
            first, second = args[args.index("--is-ancestor") + 1 :]
            _audit("reading", head=first, target=second)
            env = os.environ.copy()
            if env.get("WORKSPACE_TRACE_UNREADABLE"):
                # A real Git error rather than a synthetic 'not ancestor' exit.
                env["GIT_DIR"] = "absent.git"
            code = subprocess.run(
                [real, *args], env=env, timeout=10, check=False
            ).returncode
            _audit("result", head=first, target=second, code=code)
            return code
    os.execv(real, [real, *args])
