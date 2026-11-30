"""Collect workspace observations from isolated real Git, SQLite and evaluator processes."""

import argparse
import json
import os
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
CASES = ("normal", "before_cas", "after_cas", "competing_target", "stale_approval")


class Run:
    def __init__(self, root: Path, driver: Path):
        self.root = root
        self.repo = root / "repo"
        self.state = root / "state"
        self.peer = self.state / "worktrees" / "worker1"
        self.driver = driver
        self.app = driver.with_name("LiteAgensh.dll")
        git = shutil.which("git")
        if git is None:
            raise RuntimeError("Git is required")
        self.real_git = git
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.rows: list[dict] = []
        (root / "goal.md").write_text("Exercise proposal integration.\n")
        config = root / "run.yaml"
        config.write_text(json.dumps({
            "repositoryPath": "repo", "statePath": "state", "goalFile": "goal.md",
            "createRepository": True, "workerCount": 2, "requirePeerReview": True,
            "candidateChecks": [{"executable": sys.executable,
                                 "arguments": [str(HERE / "git_proxy.py"), "--candidate-check"]}],
            "integrationChecks": [{"executable": git, "arguments": ["rev-parse", "--verify", "HEAD"]}],
        }))
        description = self.cli("init", "--config", str(config))
        self.target = description["targetRef"]
        self.run_id = self.target.split("/")[-2]
        proxy = root / "bin"
        proxy.mkdir()
        (proxy / "git").symlink_to(HERE / "git_proxy.py")
        self.observed_env = dict(self.env, PATH=str(proxy) + os.pathsep + self.env["PATH"],
                                 WORKSPACE_TRACE_SOCKET=str(root / "observer.sock"),
                                 WORKSPACE_TRACE_GIT=git, WORKSPACE_TRACE_TARGET=self.target)
        self.driver_call("admit")

    def cli(self, *args: str, env: dict[str, str] | None = None) -> dict:
        result = subprocess.run(["dotnet", self.app, *args], cwd=self.root,
                                env=env or self.env, text=True, capture_output=True, timeout=40)
        if result.returncode or not (reply := json.loads(result.stdout))["ok"]:
            raise RuntimeError(f"CLI {args[0]} failed: {result.stdout} {result.stderr}")
        return reply["data"]

    def driver_call(self, operation: str, *args: str) -> None:
        subprocess.run(["dotnet", self.driver, operation, self.state, *args], cwd=self.root,
                       env=self.env, check=True, timeout=30)

    def git(self, cwd: Path, *args: str) -> str:
        return subprocess.check_output(
            [self.real_git, "-C", cwd, "-c", "user.name=Trace peer", "-c",
             "user.email=trace@example.invalid", *args],
            env=self.env, text=True, timeout=10,
        ).strip()

    def commit_peer(self, filename: str) -> str:
        (self.peer / filename).write_text("peer change\n")
        self.git(self.peer, "add", "--", filename)
        self.git(self.peer, "commit", "-m", filename)
        self.observe("peer_commit")
        return self.git(self.peer, "rev-parse", "HEAD")

    def proposal(self, actor: str, action: str, event: str, **fields: str | int) -> None:
        self.driver_call("proposal", actor, json.dumps({"action": action, **fields}))
        self.observe(event)

    def observe(self, event: str, expected: str | None = None, replacement: str | None = None,
                recovery_writes: int | None = None) -> None:
        # Writers are paused at a protocol acknowledgment or have already exited.
        database = (self.state / "run.sqlite").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(database, uri=True)) as db:
            db.execute("BEGIN")
            proposal = db.execute("""
                SELECT p.head_oid, p.status, p.requested, r.head_oid, r.reviewer, r.decision
                FROM proposals p LEFT JOIN proposal_reviews r
                ON r.id = p.approval_review_id AND r.proposal_id = p.id WHERE p.id = 1
            """).fetchone()
            checks = [dict(zip(("stage", "oid", "attempt", "status", "exit"), row, strict=True))
                      for row in db.execute("""
                          SELECT stage, commit_oid, attempt_id, status, exit_code
                          FROM verification_runs WHERE proposal_id=1 ORDER BY id
                      """)]
        head, status, requested, review, reviewer, decision = proposal or (
            None, "absent", 0, None, None, None)
        target = self.git(self.repo, "rev-parse", self.target)
        contains = False
        if head:
            result = subprocess.run([self.real_git, "-C", self.repo, "merge-base",
                                     "--is-ancestor", head, target], env=self.env, timeout=10)
            if result.returncode not in (0, 1):
                raise RuntimeError("Git could not resolve the observed ancestry")
            contains = result.returncode == 0
        self.rows.append(dict(seq=len(self.rows) + 1, run=self.run_id, event=event, target=target,
                              peer=self.git(self.peer, "rev-parse", "HEAD"), head=head, status=status,
                              requested=bool(requested), review=review, reviewer=reviewer,
                              decision=decision, contains=contains, checks=checks,
                              expected=expected, replacement=replacement, recoveryWrites=recovery_writes))

    def external_advance(self) -> None:
        old = self.git(self.repo, "rev-parse", self.target)
        other = self.git(self.repo, "commit-tree", old + "^{tree}", "-p", old, "-m", "Other writer")
        self.git(self.repo, "update-ref", self.target, other, old)
        self.observe("external_advance")

    def evaluate(self, case: str, server: socket.socket) -> None:
        log = self.root / "evaluation.log"
        with log.open("w") as output, subprocess.Popen(
            ["dotnet", self.driver, "evaluate", self.state], cwd=self.root, env=self.observed_env,
            stdout=output, stderr=subprocess.STDOUT,
        ) as process:
            crashed = False
            try:
                while process.poll() is None:
                    try:
                        conn, _ = server.accept()
                    except TimeoutError:
                        if time.monotonic() > self.deadline:
                            raise TimeoutError("Evaluator did not complete its protocol")
                        continue
                    with conn, conn.makefile("rb") as stream:
                        conn.settimeout(15)
                        checkpoint = json.loads(stream.readline(4096))
                        event = checkpoint["event"]
                        self.observe(**checkpoint)
                        if event == "checking":
                            if case == "competing_target":
                                self.external_advance()
                            if case == "stale_approval":
                                head = self.commit_peer("replacement.txt")
                                self.proposal("worker1", "update", "replace_head", id=1, head=head)
                        if (case, event) in {("before_cas", "precommit"), ("after_cas", "cas")}:
                            process.kill()
                            process.wait(timeout=10)
                            conn.sendall(b"-")
                            crashed = True
                        else:
                            conn.sendall(b"+")
                if not crashed and process.returncode:
                    raise RuntimeError(f"Evaluator exited {process.returncode}")
            except BaseException:
                process.kill()
                process.wait(timeout=10)
                print(log.read_text(), file=sys.stderr)
                raise
        if crashed:
            lock = self.repo / ".git" / (self.target + ".lock")
            while lock.exists():
                if time.monotonic() > self.deadline:
                    raise TimeoutError("Git did not release the prepared ref")
                time.sleep(0.02)
            self.observe("crash")
            audit = self.root / "recovery-updates"
            audit.touch()
            self.cli("finalize", "--state", str(self.state),
                     env=dict(self.observed_env, WORKSPACE_TRACE_RECOVERY=str(audit)))
            self.observe("recover", recovery_writes=len(audit.read_text().splitlines()))
        else:
            self.observe("settle" if case == "normal" else "rejected")

    def capture(self, case: str) -> None:
        self.observe("init")
        head = self.commit_peer("change.txt")
        self.proposal("worker1", "open", "open", title="Contribution")
        self.proposal("worker2", "review", "approve", id=1, head=head, decision="approve")
        self.proposal("worker2", "request_integrate", "request", id=1, head=head)
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(self.observed_env["WORKSPACE_TRACE_SOCKET"])
            server.listen()
            server.settimeout(0.2)
            self.deadline = time.monotonic() + 45
            self.evaluate(case, server)
        self.observe("end")
        # Require that the intended crash/race was actually reached before publishing it.
        points = [row["event"] for row in self.rows]
        expected = {
            "normal": ["checking", "prepared", "precommit", "cas", "settle"],
            "before_cas": ["checking", "prepared", "precommit", "crash", "recover"],
            "after_cas": ["checking", "prepared", "precommit", "cas", "crash", "recover"],
            "competing_target": ["checking", "external_advance", "prepare_failed", "rejected"],
            "stale_approval": ["checking", "peer_commit", "replace_head", "prepared", "rejected"],
        }
        if points[5:-1] != expected[case]:
            raise RuntimeError(f"{case} observed {points}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("driver", type=Path, help="compiled LiteAgensh.WorkspaceTrace.dll")
    parser.add_argument("output", type=Path, help="directory for fresh NDJSON traces")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        with tempfile.TemporaryDirectory(prefix="workspace-trace-") as tmp:
            run = Run(Path(tmp), args.driver.resolve(strict=True))
            run.capture(case)
            with (args.output / (case + ".ndjson")).open("x") as dest:
                for row in run.rows:
                    print(json.dumps(row, separators=(",", ":")), file=dest)
            print(f"{case}: {len(run.rows)} observations", flush=True)


if __name__ == "__main__":
    main()
