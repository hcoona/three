"""Observe live Linux sockets without consulting the application's address code."""

import json
import os
import socket
import sys
from pathlib import Path


def snapshot(directory: Path, other: Path | None, *, closing_input: bool) -> dict:
    entries: dict[str, dict | None] = {}
    for path in directory.glob("CoreFxPipe_*"):
        # CopilotRuntimeFactory can retire stdin during enumeration.
        if closing_input and path.name.endswith("-i"):
            entries[path.name] = None
            continue
        info = path.lstat()
        row = {"mode": info.st_mode, "uid": info.st_uid}
        if other is not None:
            with (other / path.name).open("xb") as sentinel:
                sentinel.write(b"keep")
                row["inode"] = os.fstat(sentinel.fileno()).st_ino
        entries[path.name] = row
    return entries


def observe_command() -> None:
    # This fixture never reports a listening port or starts an SDK session.
    root = Path(__file__).resolve().parent
    directory, other = json.loads((root / "locations.json").read_text())
    runtime = sys.argv[1:] == ["--headless", "--no-auto-update"]
    if not runtime and sys.argv[1:] != ["verify"]:
        raise ValueError("Unexpected launch.")
    entries = snapshot(
        Path(directory), Path(other) if other else None, closing_input=runtime
    )
    result: dict = {"entries": entries}
    if runtime:
        run = (root / "state/.lite-agensh-run").read_text()
        # Use the physical directory and an independent relative socket client.
        os.chdir(directory)
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(5)
            client.connect("CoreFxPipe_lite-agensh-" + run)
            client.sendall(b'{"name":"org_status","input":{}}\n')
            with client.makefile("rb") as stream:
                result["reply"] = json.loads(stream.readline(4096))
    with (root / "observed.json").open("x") as out:
        json.dump(result, out)
