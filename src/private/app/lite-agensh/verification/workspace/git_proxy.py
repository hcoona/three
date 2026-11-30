#!/usr/bin/env python3
"""Pause the real Git ref protocol at observable transaction boundaries on Linux."""

import json
import os
import socket
import subprocess
import sys
from pathlib import Path


def checkpoint(event: str, replacement: str | None = None, expected: str | None = None) -> bool:
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(30)
        conn.connect(os.environ["WORKSPACE_TRACE_SOCKET"])
        row = {"event": event, "replacement": replacement, "expected": expected}
        conn.sendall(json.dumps(row).encode() + b"\n")
        return conn.recv(1) == b"+"


def audit_update() -> None:
    audit = os.environ.get("WORKSPACE_TRACE_RECOVERY")
    if audit:
        with Path(audit).open("a") as attempts:
            attempts.write("target mutation\n")


def forward(args: list[str], real: str, target: str) -> int:
    observed = False
    replacement = expected = None
    gates = "WORKSPACE_TRACE_RECOVERY" not in os.environ
    with subprocess.Popen([real, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as git:
        assert git.stdin is not None and git.stdout is not None
        try:
            for line in sys.stdin.buffer:
                fields = line.decode("ascii").split()
                command = fields[0]
                if fields[1:2] == [target] and command in {"update", "create", "delete"}:
                    audit_update()
                    observed = True
                    replacement = fields[2] if len(fields) > 2 else None
                    expected = fields[3] if len(fields) > 3 else None
                if observed and gates and command == "commit":
                    if not checkpoint("precommit", replacement, expected):
                        break
                git.stdin.write(line)
                git.stdin.flush()
                if command not in {"start", "prepare", "commit", "abort"}:
                    continue
                reply = git.stdout.readline()
                if observed and gates and command in {"prepare", "commit"}:
                    if reply == b"prepare: ok\n":
                        event = "prepared"
                    elif reply == b"commit: ok\n":
                        event = "cas"
                    elif command == "prepare" and not reply:
                        event = "prepare_failed"
                    else:
                        raise RuntimeError(f"Unexpected Git {command} reply {reply!r}")
                    if not checkpoint(event, replacement, expected):
                        break
                if not reply:
                    break
                sys.stdout.buffer.write(reply)
                sys.stdout.buffer.flush()
        finally:
            # EOF cancels a prepared transaction when its coordinator has died.
            git.stdin.close()
        return git.wait(timeout=10)


def main() -> int:
    args = sys.argv[1:]
    real = os.environ["WORKSPACE_TRACE_GIT"]
    if args == ["--candidate-check"]:
        if not checkpoint("checking"):
            return 1
        os.execv(real, [real, "rev-parse", "--verify", "HEAD"])
    target = os.environ["WORKSPACE_TRACE_TARGET"]
    if "update-ref" in args and "--stdin" in args:
        return forward(args, real, target)
    if "update-ref" in args and target in args:
        audit_update()
    os.execv(real, [real, *args])


if __name__ == "__main__":
    sys.exit(main())
