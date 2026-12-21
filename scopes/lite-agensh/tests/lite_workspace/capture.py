"""Capture workspace observations from Git, SQLite and evaluator processes."""

import json
import os
import select
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

from .git_proxy import snapshot

HERE = Path(__file__).resolve().parent


class _CaptureError(RuntimeError):
    """Report a failure to collect the intended workspace observations."""


def install_proxy(folder: Path) -> Path:
    folder.mkdir()
    launcher = folder / "git"
    shutil.copyfile(HERE / "git.in", launcher)
    shutil.copyfile(HERE / "git_proxy.py", folder / "git_proxy.py")
    launcher.chmod(0o700)
    return launcher


class Run:
    def __init__(self, root: Path, driver: Path) -> None:
        self.root = root
        self.repo = root / "repo"
        self.state = root / "state"
        self.peer = self.state / "worktrees" / "worker1"
        self.driver = driver
        self.app = driver.with_name("LiteAgensh.dll")
        self.real_git = _executable("git")
        self.dotnet = _executable("dotnet")
        self.env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("GIT_", "WORKSPACE_TRACE_"))
        }
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.env["GIT_DEFAULT_REF_FORMAT"] = "files"
        self.rows: list[dict] = []
        self.recovery: list[dict] = []
        self.pause: list[dict] = []
        self.cancelled = False
        proxy = root / "bin"
        launcher = install_proxy(proxy)
        (root / "goal.md").write_text("Exercise proposal integration.\n")
        config = root / "run.yaml"
        config.write_text(
            json.dumps(
                {
                    "repositoryPath": "repo",
                    "statePath": "state",
                    "goalFile": "goal.md",
                    "createRepository": True,
                    "workerCount": 2,
                    "requirePeerReview": True,
                    "candidateChecks": [
                        {
                            "executable": sys.executable,
                            "arguments": [
                                str(launcher),
                                "--candidate-check",
                            ],
                        }
                    ],
                    "integrationChecks": [
                        {
                            "executable": self.real_git,
                            "arguments": ["rev-parse", "--verify", "HEAD"],
                        }
                    ],
                }
            )
        )
        description = self._cli("init", "--config", str(config))
        self.target = description["targetRef"]
        self.run_id = self.target.split("/")[-2]
        self.observed_env = dict(
            self.env,
            PATH=os.pathsep.join(
                [str(proxy), str(Path(sys.executable).parent), self.env["PATH"]]
            ),
            WORKSPACE_TRACE_DATABASE=str(self.state / "run.sqlite"),
            WORKSPACE_TRACE_SOCKET=str(root / "observer.sock"),
            WORKSPACE_TRACE_GIT=self.real_git,
            WORKSPACE_TRACE_TARGET=self.target,
        )
        self._driver_call("admit")

    def _cli(
        self, *args: str, env: dict[str, str] | None = None, expected: str = "ok"
    ) -> dict:
        result = subprocess.run(  # noqa: S603 (fixture commands)
            [self.dotnet, self.app, *args],
            cwd=self.root,
            env=env or self.env,
            text=True,
            capture_output=True,
            timeout=40,
            check=False,
        )
        failure = (
            f"CLI {args[0]} exited {result.returncode}\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        try:
            reply = json.loads(result.stdout)
        except json.JSONDecodeError as error:
            raise _CaptureError(failure) from error
        if (
            result.returncode != int(expected != "ok")
            or reply["ok"] != (expected == "ok")
            or reply["code"] != expected
        ):
            raise _CaptureError(failure)
        return reply["data"]

    def _driver_call(self, operation: str, *args: str) -> None:
        subprocess.run(  # noqa: S603 (fixture commands)
            [self.dotnet, self.driver, operation, self.state, *args],
            cwd=self.root,
            env=self.env,
            check=True,
            timeout=30,
        )

    def _git(self, cwd: Path, *args: str) -> str:
        return subprocess.check_output(  # noqa: S603 (fixture commands)
            [
                self.real_git,
                "-C",
                cwd,
                "-c",
                "user.name=Trace peer",
                "-c",
                "user.email=trace@example.invalid",
                *args,
            ],
            env=self.env,
            text=True,
            timeout=10,
        ).strip()

    def _commit_peer(self, filename: str) -> str:
        (self.peer / filename).write_text("peer change\n")
        self._git(self.peer, "add", "--", filename)
        self._git(self.peer, "commit", "-m", filename)
        self._observe("peer_commit")
        return self._git(self.peer, "rev-parse", "HEAD")

    def _proposal(
        self, actor: str, action: str, event: str, **fields: str | int
    ) -> None:
        self._driver_call("proposal", actor, json.dumps({"action": action, **fields}))
        self._observe(event)

    def _observe(
        self,
        event: str,
        expected: str | None = None,
        replacement: str | None = None,
        recovery_writes: int | None = None,
        recovery_verifies: int | None = None,
    ) -> None:
        # Writers are paused at a checkpoint or have already exited.
        database = (self.state / "run.sqlite").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(database, uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            proposal = db.execute("""
                SELECT p.head_oid, p.status, p.requested,
                       r.head_oid, r.reviewer, r.decision
                FROM proposals p LEFT JOIN proposal_reviews r
                  ON r.id = p.approval_review_id AND r.proposal_id = p.id
                WHERE p.id = 1
            """).fetchone()
            checks = []
            for result in db.execute("""
                    SELECT stage, commit_oid AS oid, attempt_id AS attempt,
                           status, exit_code AS exit, log_path
                    FROM verification_runs WHERE proposal_id = 1 ORDER BY id
                """):
                check = dict(result)
                log = Path(check.pop("log_path"))
                # Both fixture commands print Git's actual HEAD from their cwd.
                check["checkout"] = (
                    log.read_text().strip() if check["status"] == "Passed" else None
                )
                checks.append(check)
        head, status, requested, review, reviewer, decision = proposal or (
            None,
            "absent",
            0,
            None,
            None,
            None,
        )
        target = self._git(self.repo, "rev-parse", self.target)
        contains = False
        if head:
            result = subprocess.run(  # noqa: S603 (fixture commands)
                [
                    self.real_git,
                    "-C",
                    self.repo,
                    "merge-base",
                    "--is-ancestor",
                    head,
                    target,
                ],
                env=self.env,
                timeout=10,
                check=False,
            )
            if result.returncode not in (0, 1):
                message = (
                    f"Git exited {result.returncode} checking whether"
                    f" {head} is an ancestor of {target}"
                )
                raise _CaptureError(message)
            contains = result.returncode == 0
        self.rows.append(
            {
                "seq": len(self.rows) + 1,
                "run": self.run_id,
                "event": event,
                "target": target,
                "peer": self._git(self.peer, "rev-parse", "HEAD"),
                "head": head,
                "status": status,
                "requested": bool(requested),
                "review": review,
                "reviewer": reviewer,
                "decision": decision,
                "contains": contains,
                "checks": checks,
                "expected": expected,
                "replacement": replacement,
                "recoveryWrites": recovery_writes,
                "recoveryVerifies": recovery_verifies,
                "recovery": self.recovery.copy() if event == "recover" else [],
            }
        )

    def _external_advance(self) -> None:
        old = self._git(self.repo, "rev-parse", self.target)
        other = self._git(
            self.repo,
            "commit-tree",
            old + "^{tree}",
            "-p",
            old,
            "-m",
            "Other writer",
        )
        self._git(self.repo, "update-ref", self.target, other, old)
        self._observe("external_advance")

    def _evaluate(self, case: str, server: socket.socket) -> None:
        log = self.root / "evaluation.log"
        stopping = case == "settling"
        operation = "settling" if stopping else "evaluate"
        with (
            log.open("w") as output,
            subprocess.Popen(  # noqa: S603 (fixture commands)
                [self.dotnet, self.driver, operation, self.state],
                cwd=self.root,
                env=self.observed_env,
                stdin=subprocess.PIPE if stopping else subprocess.DEVNULL,
                stdout=subprocess.PIPE if stopping else output,
                stderr=output,
            ) as process,
        ):
            try:
                crashed = self._serve_checkpoints(case, server, process)
            except BaseException:
                process.kill()
                process.wait(timeout=10)
                sys.stderr.write(log.read_text())
                raise
        if crashed:
            self._recover(case.endswith("_retry"))
        elif process.returncode:
            message = f"Evaluator exited {process.returncode}\n{log.read_text()}"
            raise _CaptureError(message)
        else:
            self._observe("settle" if case in {"normal", "settling"} else "rejected")
            if case == "settling":
                self._pause_cut()
                precommit = next(r for r in self.rows if r["event"] == "precommit")
                precommit["pause"] = self.pause

    def _pause_cut(self) -> None:
        with closing(
            sqlite3.connect((self.state / "run.sqlite").as_uri() + "?mode=ro", uri=True)
        ) as db:
            db.execute("BEGIN")
            phase, reason = db.execute(
                "SELECT phase, stop_reason FROM epochs ORDER BY epoch DESC LIMIT 1"
            ).fetchone()
            status, requested = db.execute(
                "SELECT status, requested FROM proposals WHERE id=1"
            ).fetchone()
            peers = db.execute("SELECT chan_token, turn_snap FROM peers").fetchall()
        self.pause.append(
            dict(
                phase=phase,
                reason=reason,
                status=status,
                requested=bool(requested),
                active=peers == [(1, 0), (1, 0)],
                fenced=peers == [(-1, -1), (-1, -1)],
                cancelled=self.cancelled,
                target=self._git(self.repo, "rev-parse", self.target),
            )
        )

    def _serve_checkpoints(
        self, case: str, server: socket.socket, process: subprocess.Popen
    ) -> bool:
        while process.poll() is None:
            if time.monotonic() > self.deadline:
                message = f"Evaluator timed out after {self.rows[-1]['event']}"
                raise _CaptureError(message)
            try:
                conn, _ = server.accept()
            except TimeoutError:
                continue
            with conn, conn.makefile("rb") as stream:
                conn.settimeout(15)
                checkpoint = json.loads(stream.readline(4096))
                event = checkpoint["event"]
                self._observe(**checkpoint)
                if event == "checking":
                    self._act_during_check(case)
                if case == "settling" and event == "precommit":
                    self._pause_cut()
                    assert process.stdin and process.stdout
                    process.stdin.write(b"stop\n")
                    process.stdin.flush()
                    readable, _, _ = select.select([process.stdout], [], [], 10)
                    if not readable or process.stdout.readline(32) != b"cancelled\n":
                        raise _CaptureError("No evaluator cancellation acknowledgment")
                    self.cancelled = True
                    self._pause_cut()
                if case == "settling" and event == "cas":
                    self._pause_cut()
                if (case.removesuffix("_retry"), event) in {
                    ("before_cas", "precommit"),
                    ("after_cas", "cas"),
                }:
                    process.kill()
                    process.wait(timeout=10)
                    conn.sendall(b"-")
                    return True
                conn.sendall(b"+")
        return False

    def _act_during_check(self, case: str) -> None:
        if case == "competing_target":
            self._external_advance()
        elif case == "stale_approval":
            head = self._commit_peer("replacement.txt")
            self._proposal("worker1", "update", "replace_head", id=1, head=head)

    def _finalize(self, expected: str = "ok", *, unreadable: bool = False) -> None:
        audit = self.root / f"audit-{len(self.recovery)}"
        env = dict(self.observed_env, WORKSPACE_TRACE_RECOVERY=str(audit))
        if unreadable:
            env["WORKSPACE_TRACE_UNREADABLE"] = "1"
        reply = self._cli(
            "finalize", "--state", str(self.state), env=env, expected=expected
        )
        records = (
            [json.loads(line) for line in audit.read_text().splitlines()]
            if audit.exists()
            else []
        )
        self.recovery.append(
            dict(
                code=expected,
                log=records,
                reply=reply,
                row=snapshot(self.state / "run.sqlite"),
            )
        )

    def _busy(self) -> None:
        old = self._git(self.repo, "rev-parse", self.target)
        with subprocess.Popen(
            [self.real_git, "update-ref", "--no-deref", "--stdin"],
            cwd=self.repo,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            env=self.env,
            text=True,
        ) as holder:
            assert holder.stdin and holder.stdout
            try:
                holder.stdin.write(f"start\nverify {self.target} {old}\nprepare\n")
                holder.stdin.flush()
                if (
                    holder.stdout.readline() != "start: ok\n"
                    or holder.stdout.readline() != "prepare: ok\n"
                ):
                    raise _CaptureError("Cannot hold the competing target lock")
                lock = self.repo / ".git" / (self.target + ".lock")
                # Pin the inode until after the blocked invocation. A recreated
                # path must not look like the original writer's lock.
                with lock.open("rb") as held:
                    before = os.fstat(held.fileno())
                    self._finalize("git")
                    try:
                        after = lock.lstat()
                    except FileNotFoundError:
                        after = None
                    self.recovery[-1].update(
                        lockBefore=str(before.st_ino),
                        lockAfter=str(after.st_ino) if after else "",
                    )
                    if (
                        holder.poll() is not None
                        or after is None
                        or not os.path.samestat(before, after)
                    ):
                        raise _CaptureError("Competing target lock lost or replaced")
            finally:
                holder.stdin.close()
                holder.wait(timeout=10)
            if holder.returncode:
                raise _CaptureError("Competing guard failed to release")

    def _recover(self, retry: bool) -> None:
        lock = self.repo / ".git" / (self.target + ".lock")
        while lock.exists():
            if time.monotonic() > self.deadline:
                raise _CaptureError("Git did not release its transaction")
            time.sleep(0.02)
        self._observe("crash")
        if retry:
            pending = snapshot(self.state / "run.sqlite")
            self._busy()
            if self.recovery[-1]["row"] != pending:
                raise _CaptureError("Busy guard changed the recoverable proposal")
            self._finalize("git", unreadable=True)
            if self.recovery[-1]["row"] != pending:
                raise _CaptureError(
                    "Failed ancestry read changed the recoverable proposal"
                )
        self._finalize()
        self._finalize()
        kinds = [item["kind"] for call in self.recovery for item in call["log"]]
        self._observe(
            "recover",
            recovery_writes=kinds.count("mutation"),
            recovery_verifies=kinds.count("prepared"),
        )

    def calibrate_recovery_observer(self, evidence: Path) -> None:
        """Exercise the passive write observer on a separate disposable ref."""
        reference = "refs/verification/probe"
        old = self._git(self.repo, "rev-parse", self.target)
        new = self._git(self.peer, "rev-parse", "HEAD")
        self._git(self.repo, "update-ref", reference, old)
        audit = self.root / "observer-calibration"
        env = dict(
            self.observed_env,
            WORKSPACE_TRACE_TARGET=reference,
            WORKSPACE_TRACE_RECOVERY=str(audit),
        )
        command = f"start\nupdate {reference} {new} {old}\nprepare\ncommit\n"
        subprocess.run(  # noqa: S603 (the same proxy used during finalize)
            [self.root / "bin" / "git", "update-ref", "--no-deref", "--stdin"],
            cwd=self.repo,
            env=env,
            input=command,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        observed = self._git(self.repo, "rev-parse", reference)
        events = [json.loads(line)["kind"] for line in audit.read_text().splitlines()]
        if old == new or observed != new or events != ["mutation"]:
            message = "The passive recovery observer missed a real ref update"
            raise _CaptureError(message)
        evidence.write_text(
            json.dumps(
                {
                    "old": old,
                    "new": new,
                    "observed": observed,
                    "events": events,
                },
            )
            + "\n",
        )

    def capture(self, case: str) -> None:
        """Collect and validate the observations for one scenario."""
        self._observe("init")
        head = self._commit_peer("change.txt")
        self._proposal("worker1", "open", "open", title="Contribution")
        self._proposal(
            "worker2", "review", "approve", id=1, head=head, decision="approve"
        )
        self._proposal("worker2", "request_integrate", "request", id=1, head=head)
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(self.observed_env["WORKSPACE_TRACE_SOCKET"])
            server.listen()
            server.settimeout(0.2)
            self.deadline = time.monotonic() + 45
            self._evaluate(case, server)
        self._observe("end")
        # Require the intended crash or race before saving the observations.
        points = [row["event"] for row in self.rows]
        expected = {
            "normal": ["checking", "prepared", "precommit", "cas", "settle"],
            "settling": ["checking", "prepared", "precommit", "cas", "settle"],
            "before_cas": [
                "checking",
                "prepared",
                "precommit",
                "crash",
                "recover",
            ],
            "after_cas": [
                "checking",
                "prepared",
                "precommit",
                "cas",
                "crash",
                "recover",
            ],
            "competing_target": [
                "checking",
                "external_advance",
                "prepare_failed",
                "rejected",
            ],
            "stale_approval": [
                "checking",
                "peer_commit",
                "replace_head",
                "prepared",
                "rejected",
            ],
        }
        checkpoints = expected[case.removesuffix("_retry")]
        if points[5:-1] != checkpoints:
            message = f"{case} observed {points[5:-1]}, expected {checkpoints}"
            raise _CaptureError(message)


def _executable(name: str) -> str:
    executable = shutil.which(name)
    if executable is None:
        message = f"{name} is required"
        raise _CaptureError(message)
    return str(Path(executable).absolute())
