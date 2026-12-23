"""Exercise a real Ruby order, Git clone and assessment with controlled native observations."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from repo.scripts import assessment, ci, ruby
from repo.tests.attempt import REQUEST, sample
from repo.tests.worktrees import ROOT

GEM = "scopes/Costs/price.gemspec"
TEST = "scopes/Costs/tests/read_spec.rb"
SUITE = "ruby " + GEM
FIRST = "./tests/read_spec.rb[1:1]"
SECOND = "./tests/read_spec.rb[1:2]"


def add_gem(root: Path) -> None:
    (root / TEST).parent.mkdir(parents=True)
    gem = root / GEM
    gem.write_text('Gem::Specification.new("price")\n')
    for path in ("Gemfile", "Gemfile.lock", "lib.rb", "tests/read_spec.rb"):
        (gem.parent / path).write_text("# controlled input\n")
    (root / "repo/tests").mkdir(parents=True)
    shutil.copy2(ROOT / "repo/tests/ci_rspec.rb", root / "repo/tests")


def prepare(root: Path):
    add_gem(root)
    (root / ".gitignore").write_text("images/\n")
    ci.git(root, "add", ".")
    ci.git(
        root,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "test: Prepare Gem",
    )
    return {**REQUEST, "candidate": ci.git(root, "rev-parse", "HEAD").decode().strip()}


def install_peer(tmp: Path, fault: str) -> None:
    program = tmp / "ruby"
    program.write_bytes(
        b"#!/usr/bin/env python3\n"
        + (ROOT / "scopes/eng/tests/fixtures/Ruby.py.in").read_bytes()
    )
    program.chmod(0o700)
    (tmp / "bundle").write_text("# peer")
    (tmp / "bundle").chmod(0o700)
    (tmp / "profile").write_text(fault)


def collect(
    root: Path,
    tmp: Path,
    entry: Path,
    request: dict,
    fault: str,
    patch: pytest.MonkeyPatch,
):
    tmp.mkdir()
    install_peer(tmp, fault)
    patch.setenv("PATH", str(tmp) + os.pathsep + os.environ["PATH"])
    patch.setenv("SPEC_OPTS", "--dry-run")
    job = sample(entry, root=root, request=request)
    assert job.plan and job.trace
    job.tools["ruby"] = "4.0.9" if fault == "wrong-runtime" else "4.0.10"
    inventory = ci.discovery_inputs(root)
    assert inventory["rubyProjects"] == [GEM] and inventory["rubyTests"] == [TEST]
    job.plan["plan"]["inputs"].update(
        {k: inventory[k] for k in ("rubyProjects", "rubyTests")}
    )
    job.trace["observations"]["scopes"].append(
        dict(
            owner=dict(
                kind="component",
                root="scopes/Costs",
                id="price",
                primaryProject="price.gemspec",
            ),
            tests="scopes/Costs/tests",
        )
    )
    original = ruby.dispatch
    run = subprocess.run

    def stale(work, marker=b""):
        (work / "rspec.started").write_bytes(marker)
        data = json.loads((work / "listing.json").read_bytes())
        data["examples"][0]["status"] = "failed"
        data["summary"]["failure_count"] = 1
        (work / "examples.json").write_text(json.dumps(data))

    def dispatch(job, suite, work, member, env, assembly, order):
        if fault == "stale":
            stale(work)
        if fault.startswith("symlink-"):
            (work / fault.removeprefix("symlink-")).symlink_to("absent")
        if fault == "candidate":
            order["candidate"] = "e" * len(request["candidate"])
        if fault == "tool":
            order["assemblyHash"] = "0" * 64
        if fault == "ruby":
            order["ruby"]["digest"] = "0" * 64
        if fault == "listing":
            (work / "listing.json").write_bytes(b"{}")
        if fault == "lock":
            (member / "Gemfile.lock").write_text("changed")
        original(job, suite, work, member, env, assembly, order)

    def exchange(args, *pos, **kw):
        if args[-2:] == ["execute", "ruby"]:
            (tmp / "sent").touch()
            work = Path(kw["env"]["TMPDIR"])
            if fault in ("occupied", "occupied-session"):
                (work / "session.json").touch()
            if fault == "occupied":
                stale(work)
            if fault == "occupied-current":
                stale(work, assessment.digest(kw["input"]).encode())
            if fault == "occupied-lost":
                stale(work, assessment.digest(b"prior").encode())
        result = run(args, *pos, **kw)
        if args[-2:] == ["execute", "ruby"]:
            if fault == "changed-bytes":
                with (Path(kw["env"]["TMPDIR"]) / "examples.json").open("ab") as f:
                    f.write(b" ")
            if fault.startswith("occupied"):
                assert result.returncode == 1 and b"fresh output" in result.stdout
                assert "rubyExecution" not in json.loads(result.stdout)
            if fault in ("lost", "occupied-lost"):
                result.stdout = b""
            if fault == "stream":
                reply = json.loads(result.stdout)
                reply["rubyExecution"]["drained"] = False
                result.stdout = json.dumps(reply).encode()
            if fault == "checkout":
                images = kw["cwd"] / "images"
                images.mkdir()
                (images / "hidden.svg").touch()
        return result

    patch.setattr(ruby, "dispatch", dispatch)
    patch.setattr(subprocess, "run", exchange)
    ruby.collect(root, tmp / "execution", job, request, (entry, ci.build_info(entry)))
    return job
