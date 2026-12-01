# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Capture workspace observations from Git, SQLite and evaluator processes."""

import argparse
import json
import os
import shlex
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES = (
    "normal",
    "before_cas",
    "after_cas",
    "competing_target",
    "stale_approval",
)


class _CaptureError(RuntimeError):
    """Report a failure to collect the intended workspace observations."""


class _Run:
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
            k: v for k, v in os.environ.items() if not k.startswith("GIT_")
        }
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.rows: list[dict] = []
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
                                str(HERE / "git_proxy.py"),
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
        proxy = root / "bin"
        proxy.mkdir()
        launcher = proxy / "git"
        command = shlex.join([sys.executable, str(HERE / "git_proxy.py")])
        launcher.write_text(f'#!/bin/sh\nexec {command} "$@"\n')
        launcher.chmod(0o700)
        self.observed_env = dict(
            self.env,
            PATH=str(proxy) + os.pathsep + self.env["PATH"],
            WORKSPACE_TRACE_SOCKET=str(root / "observer.sock"),
            WORKSPACE_TRACE_GIT=self.real_git,
            WORKSPACE_TRACE_TARGET=self.target,
        )
        self._driver_call("admit")

    def _cli(self, *args: str, env: dict[str, str] | None = None) -> dict:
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
        if result.returncode:
            raise _CaptureError(failure)
        try:
            reply = json.loads(result.stdout)
        except json.JSONDecodeError as error:
            raise _CaptureError(failure) from error
        if not reply["ok"]:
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
        self._driver_call(
            "proposal", actor, json.dumps({"action": action, **fields})
        )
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
                    log.read_text().strip()
                    if check["status"] == "Passed"
                    else None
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
        with (
            log.open("w") as output,
            subprocess.Popen(  # noqa: S603 (fixture commands)
                [self.dotnet, self.driver, "evaluate", self.state],
                cwd=self.root,
                env=self.observed_env,
                stdout=output,
                stderr=subprocess.STDOUT,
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
            self._recover()
        elif process.returncode:
            message = (
                f"Evaluator exited {process.returncode}\n{log.read_text()}"
            )
            raise _CaptureError(message)
        else:
            self._observe("settle" if case == "normal" else "rejected")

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
                if (case, event) in {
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

    def _recover(self) -> None:
        lock = self.repo / ".git" / (self.target + ".lock")
        while lock.exists():
            if time.monotonic() > self.deadline:
                message = f"Git did not release {lock}"
                raise _CaptureError(message)
            time.sleep(0.02)
        self._observe("crash")
        audit = self.root / "recovery-updates"
        self._cli(
            "finalize",
            "--state",
            str(self.state),
            env=dict(self.observed_env, WORKSPACE_TRACE_RECOVERY=str(audit)),
        )
        records = audit.read_text().splitlines() if audit.exists() else []
        if "verify" not in records:
            message = "Recovery target guard was not observed"
            raise _CaptureError(message)
        self._observe(
            "recover",
            recovery_writes=records.count("mutation"),
            recovery_verifies=records.count("verify"),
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
        events = audit.read_text().splitlines()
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
        self._proposal(
            "worker2", "request_integrate", "request", id=1, head=head
        )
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
        if points[5:-1] != expected[case]:
            message = (
                f"{case} observed {points[5:-1]}, expected {expected[case]}"
            )
            raise _CaptureError(message)


def _executable(name: str) -> str:
    executable = shutil.which(name)
    if executable is None:
        message = f"{name} is required"
        raise _CaptureError(message)
    return str(Path(executable).absolute())


def main() -> None:
    """Write one NDJSON file for each workspace scenario."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "driver", type=Path, help="compiled LiteAgensh.WorkspaceTrace.dll"
    )
    parser.add_argument(
        "output", type=Path, help="directory for fresh NDJSON traces"
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        with tempfile.TemporaryDirectory(prefix="workspace-trace-") as tmp:
            run = _Run(Path(tmp), args.driver.resolve(strict=True))
            run.capture(case)
            if case == "before_cas":
                run.calibrate_recovery_observer(
                    args.output / "observer-calibration.json",
                )
            with (args.output / (case + ".ndjson")).open("x") as dest:
                for row in run.rows:
                    print(json.dumps(row, separators=(",", ":")), file=dest)
            print(  # noqa: T201
                f"{case}: {len(run.rows)} observations", flush=True
            )


if __name__ == "__main__":
    main()
