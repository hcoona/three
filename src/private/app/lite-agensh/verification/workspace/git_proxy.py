# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Pause real Git ref updates at observable transaction boundaries on Linux."""

import json
import os
import socket
import subprocess
import sys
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


def _audit(kind: str) -> None:
    audit = os.environ.get("WORKSPACE_TRACE_RECOVERY")
    if audit:
        with Path(audit).open("a") as attempts:
            attempts.write(kind + "\n")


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
    gates = "WORKSPACE_TRACE_RECOVERY" not in os.environ
    for line in sys.stdin.buffer:
        command, *operands = line.decode("ascii").split()
        if command == "verify" and operands[:1] == [target]:
            _audit("verify")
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

        git.stdin.write(line)
        git.stdin.flush()
        if command not in _REPLY_COMMANDS:
            continue
        reply = git.stdout.readline()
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
            update = None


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
    """Relay fixture Git commands and checkpoint the target transaction."""
    args = sys.argv[1:]
    real = os.environ["WORKSPACE_TRACE_GIT"]
    if args == ["--candidate-check"]:
        if not _checkpoint("checking"):
            return 1
        args = ["rev-parse", "--verify", "HEAD"]
    else:
        target = os.environ["WORKSPACE_TRACE_TARGET"]
        if "update-ref" in args and "--stdin" in args:
            return _forward(args, real, target)
        if "update-ref" in args and target in args:
            _audit("mutation")
    return os.execv(real, [real, *args])  # noqa: S606 (resolved Git binary)


if __name__ == "__main__":
    sys.exit(main())
