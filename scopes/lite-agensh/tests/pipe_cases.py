"""Synthetic, published LiteAgensh processes with per-process temp directories."""

import json
import os
import re
import select
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

from .pipe_observer import snapshot

HERE = Path(__file__).parent
IDENTITIES = ["51", "long", "link"]


def ready(process: subprocess.Popen[bytes]) -> None:
    assert process.stdout is not None
    deadline = time.monotonic() + 15
    line = b""
    while len(line) < 6:
        remaining = deadline - time.monotonic()
        assert (
            remaining > 0 and select.select([process.stdout], [], [], remaining)[0]
        ), "No runtime handshake"
        part = os.read(process.stdout.fileno(), 6 - len(line))
        assert part, "Runtime exited before readiness"
        line += part
    assert line == b"ready\n"


def finish(process: subprocess.Popen[bytes], release: bytes | None = None) -> bytes:
    try:
        output, error = process.communicate(release, timeout=25)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate(timeout=5)
        raise
    assert not error, f"Driver exited {process.returncode} with diagnostics"
    return output


def matches_launch(driver: int, pid: int, ticks: int, entries: dict) -> bool:
    # Pin this synthetic root through both reads. Never log the command line.
    proc = os.open(f"/proc/{pid}", os.O_RDONLY | os.O_DIRECTORY)
    try:
        with os.fdopen(os.open("stat", os.O_RDONLY, dir_fd=proc), "rb") as stream:
            fields = stream.read().rsplit(b")", 1)[1].split()
        # Fields 4 and 22 after the parenthesized name in field 2.
        if int(fields[1]) != driver or int(fields[19]) != ticks:
            return False
        with os.fdopen(os.open("cmdline", os.O_RDONLY, dir_fd=proc), "rb") as stream:
            args = stream.read().split(b"\0")
    finally:
        os.close(proc)
    if len(args) < 4 or args[-3] != b"__lite-platform-child" or args[-1]:
        return False
    if not re.fullmatch(rb"[a-f0-9]{32}", args[-2]):
        return False
    endpoint = args[-2].decode("ascii")
    return entries.keys() == {f"CoreFxPipe_{endpoint}-{s}" for s in "ioe"}


class PipeCase:
    def __init__(self, root: Path, output: Path, size: str):
        self.root = root
        self.state = root / "state"
        self.other = None
        if size == "link":
            self.other = root / "a/t"
            self.other.mkdir(parents=True)
            self.directory = root / "b/t"
            (root / "b/sub").mkdir(parents=True)
            (root / "a/link").symlink_to(root / "b/sub")
            temp = str(root / "a/link/../t")
            assert len(os.fsencode(temp)) <= 51
            assert Path(os.path.abspath(temp)) == self.other
        else:
            suffix = "é" if size == "utf8" else ""
            length = {"utf8": 52, "long": 140, "slash": 52}.get(size) or int(size)
            padding = length - len(os.fsencode(root)) - 1 - len(suffix.encode())
            self.directory = root / ("x" * padding + suffix)
            temp = str(self.directory)
            assert len(os.fsencode(temp)) == length
            if suffix:
                assert len(temp) == 51
            if size == "slash":
                temp += "/"
        self.directory.mkdir(mode=0o700)
        assert self.directory.samefile(temp)
        self.env = {
            "HOME": str(root),
            "TMPDIR": temp,
            "PATH": os.pathsep.join(
                [str(Path(sys.executable).parent), os.environ["PATH"]]
            ),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
            "DOTNET_NOLOGO": "1",
            "LANG": "C.UTF-8",
        }
        if "DOTNET_ROOT" in os.environ:
            self.env["DOTNET_ROOT"] = os.environ["DOTNET_ROOT"]
        self.host = ["dotnet", str(output / "LiteAgensh.dll")]
        observer = root / "observer"
        shutil.copyfile(HERE / "pipe-observer.in", observer)
        shutil.copyfile(HERE / "pipe_observer.py", root / "pipe_observer.py")
        observer.chmod(0o700)
        (root / "locations.json").write_text(
            json.dumps([str(self.directory), str(self.other) if self.other else None])
        )
        (root / "goal.md").write_text("# Exercise local transport\n")
        config = root / "config.yaml"
        config.write_text(
            json.dumps(
                {
                    "repositoryPath": "repo",
                    "createRepository": True,
                    "statePath": "state",
                    "goalFile": "goal.md",
                    "workerCount": 1,
                    "nativeExecutable": str(observer),
                    "finalChecks": [
                        {
                            "executable": str(observer),
                            "arguments": ["verify"],
                            "timeoutSeconds": 10,
                        },
                        {
                            "executable": "git",
                            "arguments": ["rev-parse", "HEAD"],
                            "timeoutSeconds": 10,
                        },
                    ],
                }
            )
        )
        initial = self.command("init", "ok")
        self.oid = initial["data"]["targetOid"]
        self.leaf = (
            "CoreFxPipe_lite-agensh-" + (self.state / ".lite-agensh-run").read_text()
        )

    def command(self, verb: str, code: str) -> dict:
        args = (
            ["--config", self.root / "config.yaml"]
            if verb == "init"
            else ["--state", self.state]
        )
        end = subprocess.run(
            [*self.host, verb, *args],
            cwd=self.root,
            env=self.env,
            check=False,
            capture_output=True,
            timeout=30,
        )
        reply = json.loads(end.stdout)
        assert end.returncode == (0 if code == "ok" else 1), reply
        assert reply["ok"] is (code == "ok") and reply["code"] == code, reply
        return reply

    def rows(self, sql: str) -> list[tuple]:
        uri = (self.state / "run.sqlite").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            return db.execute(sql).fetchall()

    def seed_pause(self) -> None:
        uri = (self.state / "run.sqlite").as_uri() + "?mode=rw"
        with closing(sqlite3.connect(uri, uri=True)) as db, db:
            db.execute(
                "INSERT INTO epochs(epoch,phase,stop_reason) VALUES(1,'Open','None')"
            )
            db.execute("UPDATE peers SET chan_token=1,turn_snap=0")
        assert self.command("pause", "ok")["data"]["recorded"] is True

    def stopped(self) -> None:
        assert self.rows(
            "SELECT scope_id,state,pid FROM effect_scopes ORDER BY scope_id"
        ) == [("runtime", "Stopped", None), ("verify", "Stopped", None)]
        assert not list(self.directory.glob("CoreFxPipe_*"))

    def check_entries(self, entries: dict, *, inert: bool = False) -> None:
        names = set(entries)
        (stem,) = {
            name[:-2]
            for name in names
            if re.fullmatch(r"CoreFxPipe_[a-f0-9]{32}-[oe]", name)
        }
        required = {stem + "-o", stem + "-e", self.leaf if inert else stem + "-i"}
        assert required <= names <= required | {stem + "-i"}, names
        for name in required:
            row = entries[name]
            assert stat.S_ISSOCK(row["mode"])
            assert stat.S_IMODE(row["mode"]) == 0o600 and row["uid"] == os.geteuid()
            if self.other:
                control = self.other / name
                assert control.lstat().st_ino == row["inode"]
                assert control.read_bytes() == b"keep"
        self.stopped()

    def admission(self) -> None:
        self.seed_pause()
        path = self.directory / self.leaf
        path.mkdir()
        before = self.command("status", "ok")["data"]
        reply = self.command("run", "unavailable")
        assert (
            "coordinator pipe" in reply["message"]
            and str(self.root) not in reply["message"]
        )
        assert self.command("status", "ok")["data"] == before
        assert self.rows("SELECT epoch,reason,consumed_at FROM control_signals") == [
            (1, "Paused", None)
        ]
        assert not self.rows("SELECT id FROM verification_runs")
        assert not (self.root / "observed.json").exists()
        path.rmdir()
        # A killed controller can leave its socket at this same entry.
        alias = self.root / "short"
        alias.symlink_to(self.directory, target_is_directory=True)
        with socket.socket(socket.AF_UNIX) as stale:
            stale.bind(str(alias / self.leaf))
        assert path.is_socket()
        settled = self.command("run", "ok")["data"]
        assert (settled["epoch"], settled["phase"], settled["stopReason"]) == (
            2,
            "Quiescent",
            "Paused",
        )
        assert self.rows("SELECT chan_token,turn_snap FROM peers") == [(-1, -1)]
        assert self.rows(
            "SELECT epoch,consumed_at IS NOT NULL FROM control_signals"
        ) == [(2, 1)]
        assert not (self.root / "observed.json").exists()
        self.stopped()

    def blocked_activation(self) -> None:
        # WAL readers can reach the bind, but the activation writer cannot
        # commit. The same request receives a real reply in the inert case.
        self.seed_pause()
        before = self.command("status", "ok")["data"]
        uri = (self.state / "run.sqlite").as_uri() + "?mode=rw"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.execute("BEGIN IMMEDIATE")
            with subprocess.Popen(
                [*self.host, "run", "--state", self.state],
                cwd=self.root,
                env=self.env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            ) as process:
                try:
                    deadline = time.monotonic() + 10
                    while True:
                        with socket.socket(socket.AF_UNIX) as client:
                            client.settimeout(10)
                            try:
                                client.connect(str(self.directory / self.leaf))
                            except FileNotFoundError, ConnectionRefusedError:
                                assert (
                                    process.poll() is None
                                    and time.monotonic() < deadline
                                )
                                time.sleep(0.01)
                                continue
                            client.sendall(b'{"name":"org_status","input":{}}\n')
                            try:
                                data = client.recv(4096)
                            except ConnectionResetError:
                                data = b""
                            break
                finally:
                    output = finish(process)
                assert process.returncode == 1 and json.loads(output)["code"] == "busy"
                assert data == b"", "Request served before activation"
        assert self.command("status", "ok")["data"] == before
        self.stopped()

    def verify(self) -> None:
        self.seed_pause()
        assert self.command("run", "ok")["data"]["stopReason"] == "Paused"
        result = self.command("finalize", "ok")["data"]
        assert (result["targetOid"], result["verdict"]) == (self.oid, "Passed")
        checks = self.rows(
            "SELECT stage,attempt_id,commit_oid,status,exit_code,log_path FROM verification_runs ORDER BY id"
        )
        assert [row[:-1] for row in checks] == [
            ("final", result["attemptId"], self.oid, "Passed", 0)
        ] * 2
        assert Path(checks[1][-1]).read_text().strip() == self.oid
        self.check_entries(
            json.loads((self.root / "observed.json").read_text())["entries"]
        )
        # Refusal after a successful bind must release the unused listener.
        assert (
            self.command("run", "unavailable")["message"]
            == "This run cannot start another epoch."
        )
        assert self.rows("SELECT max(epoch) FROM epochs") == [(2,)]
        self.stopped()

    def inert(self) -> None:
        reply = self.command("run", "faulted_closed")
        assert reply["data"]["stopReason"] == "FaultedClosed"
        assert reply["data"]["phase"] == "Quiescent"
        assert not self.rows("SELECT session_id FROM session_meters")
        observed = json.loads((self.root / "observed.json").read_text())
        assert observed["reply"] == {
            "ok": False,
            "code": "invalid",
            "message": "Unknown forwarded operation.",
            "data": {},
        }
        self.check_entries(observed["entries"], inert=True)

    def hold_runtime(self, driver: Path) -> None:
        with subprocess.Popen(
            ["dotnet", driver, "runtime-pipes", self.state],
            cwd=self.root,
            env=self.env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as process:
            try:
                ready(process)
                ((pid, ticks),) = self.rows(
                    "SELECT pid,start_ticks FROM effect_scopes "
                    "WHERE scope_id='runtime' AND state='Active'"
                )
                assert pid > 1
                entries = snapshot(self.directory, self.other, closing_input=False)
                matched = matches_launch(process.pid, pid, ticks, entries)
            finally:
                output = finish(process, b"release\n")
            assert process.returncode == 0 and output == b"echoed\n"
        self.check_entries(entries)
        assert matched, "Root sockets did not preserve the bootstrap ID"
