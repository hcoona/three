"""PLATFORM-014: native preparation, discovery and delivery for one frozen gem."""

import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

from . import assessment, bootstrap, process_receipt
from .review import git

if TYPE_CHECKING:
    from .ci import Verdict


def environment(work: Path, member: Path) -> dict[str, str]:
    """Use a private gem home, not the caller's bundle, RSpec or Ruby options."""
    home = work / "home"
    home.mkdir()
    env = {
        name: os.environ[name]
        for name in (
            "PATH",
            "LD_LIBRARY_PATH",
            "LIBRARY_PATH",
            "CPATH",
            "DOTNET_ROOT",
            "NUGET_PACKAGES",
            "SSL_CERT_FILE",
            "SSL_CERT_DIR",
        )
        if name in os.environ
    }
    env.update(
        HOME=str(home),
        TMPDIR=str(work),
        LANG="C.UTF-8",
        GEM_HOME=str(work / "gems"),
        GEM_PATH=str(work / "gems"),
        BUNDLE_GEMFILE=str(member / "Gemfile"),
        BUNDLE_FROZEN="1",
        BUNDLE_PATH__SYSTEM="true",
        BUNDLE_DISABLE_VERSION_CHECK="true",
        DOTNET_CLI_TELEMETRY_OPTOUT="1",
        DOTNET_NOLOGO="1",
    )
    return env


def read(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file() or not (data := path.read_bytes()):
        raise ValueError(f"Missing regular Ruby output: {path.name}")
    return data


def names(member: Path) -> list[str]:
    return sorted(
        os.fsdecode(raw)
        for raw in git(member, "ls-files", "-z", "--", ".").split(b"\0")
        if raw
        and not raw.startswith(b"scopes/")
        and (
            raw in {b"Gemfile", b"Rakefile"}
            or raw.lower().endswith((b".rb", b".gemspec"))
        )
    )


def bind(job: Verdict, label: str, values: list[str]) -> None:
    if label in job.inputs:
        raise ValueError("Repeated Ruby observation.")
    job.inputs[label] = values
    job.ledger.inputs[label] = assessment.digest(assessment.encode(values))


def style(
    job: Verdict,
    label: str,
    member: Path,
    work: Path,
    env: dict[str, str],
    cmd: list[str],
) -> None:
    bind(job, label, names(member))
    output = work / "style.json"
    if output.exists() or output.is_symlink():
        raise ValueError("Occupied StandardRB slot.")
    code = subprocess.run(
        [*cmd, "exec", "standardrb", "--format", "json", "--out", str(output)],
        cwd=member,
        env=env,
    ).returncode
    job.exit(label, code)
    report = assessment.document(read(output))
    metadata = report.get("metadata")
    if (
        not isinstance(metadata, dict)
        or not metadata.get("ruby_version")
        or metadata["ruby_version"] != job.tools.get("ruby")
    ):
        job.gaps.add(label + " runtime")
    files, summary = report.get("files"), report.get("summary")
    if not isinstance(files, list) or not isinstance(summary, dict):
        raise ValueError("Incomplete StandardRB report.")
    seen = []
    for row in files:
        match row:
            case {"path": str(file), "offenses": list(issues)}:
                seen.append(file)
                if issues:
                    job.failures.add(f"{label} {file}")
                    print(f"{label}: {file} ({len(issues)} offenses)", flush=True)
            case _:
                raise ValueError("Invalid StandardRB file.")
    bind(job, label + " observed", sorted(seen))
    for k, n in (
        ("inspected_file_count", len(files)),
        ("target_file_count", len(files)),
        ("offense_count", sum(len(f["offenses"]) for f in files)),
    ):
        if type(summary.get(k)) is not int or summary[k] != n:
            job.gaps.add(label + " summary")


def examples(
    job: Verdict, suite: str, payload: bytes, *, discovery: bool
) -> list[dict]:
    report = assessment.document(payload)
    rows, summary = report.get("examples"), report.get("summary")
    if not isinstance(rows, list):
        raise ValueError("No RSpec examples.")
    selected: list[dict] = []
    results: list[tuple[str, str]] = []
    seen = set()
    for row in rows:
        match row:
            case {"id": str(item), "status": str(state)} if item and item.isprintable():
                results.append((item, state))
            case _:
                job.gaps.add(suite + " row")
                continue
        if item in seen:
            job.gaps.add(suite + " duplicate example")
        seen.add(item)
        match row:
            case {
                "file_path": str(file),
                "line_number": int(line),
                "description": str(description),
                "full_description": str(title),
            } if (
                type(line) is int
                and line > 0
                and description.strip()
                and title.strip()
                and not any(
                    "\ud800" <= char <= "\udfff" for char in description + title
                )
                and file.startswith("./tests/")
                and file.endswith("_spec.rb")
                and re.fullmatch(re.escape(file) + r"\[\d+(?::\d+)*\]", item)
            ):
                selected.append(
                    dict(
                        id=item,
                        file=file,
                        line=line,
                        description=description,
                        title=title,
                    )
                )
            case _:
                job.gaps.add(suite + " source")
        if discovery and state != "passed":
            job.gaps.add(suite + " listing")
    if not discovery:
        job.coverage(suite, [r["id"] for r in selected], results)
        for item, state in results:
            if state != "passed":
                print(f"{suite}: {item} {state}", flush=True)
    counts = {
        "example_count": len(rows),
        "failure_count": sum(s == "failed" for _, s in results),
        "pending_count": sum(s == "pending" for _, s in results),
        "errors_outside_of_examples_count": 0,
    }
    if not isinstance(summary, dict) or any(
        type(summary.get(k)) is not int or summary[k] != v for k, v in counts.items()
    ):
        job.gaps.add(suite + " summary")
    if isinstance(summary, dict):
        for k in ("failure_count", "errors_outside_of_examples_count"):
            if type(summary.get(k)) is int and summary[k] > 0:
                job.failures.add(suite + " " + k)
    if not selected or len(selected) != len(rows) or len(seen) != len(rows):
        raise ValueError("Incomplete RSpec identities.")
    return selected


def command(order: dict) -> list[str]:
    checkout = Path(order["checkout"])
    return [
        order["ruby"]["path"],
        order["bundle"]["path"],
        "_" + order["bundle"]["version"] + "_",
        "exec",
        "rspec",
        "--require",
        str(checkout / "repo/tests/ci_rspec.rb"),
        "--format",
        "json",
        "--out",
        str(checkout.parent / "examples.json"),
    ]


def dispatch(
    job: Verdict,
    suite: str,
    work: Path,
    member: Path,
    env: dict[str, str],
    entry: Path,
    order: dict,
) -> None:
    label = "eng " + suite
    if suite in job.ruby_executions:
        raise ValueError("Repeated RSpec execution.")
    packet = assessment.encode(order)
    bind(job, suite + " order", [assessment.digest(packet)])
    with (work / "selection.json").open("xb") as file:
        file.write(packet)
    record: dict = {"order": order, "admitted": False}
    job.ruby_executions[suite] = record
    process = subprocess.run(
        ["dotnet", entry, "execute", "ruby"],
        cwd=member,
        env=env,
        input=packet,
        stdout=subprocess.PIPE,
    )
    job.exit(label, process.returncode)
    record["exit"] = process.returncode
    marker = work / "rspec.started"
    started = marker.is_file() and not marker.is_symlink()
    output = report = None
    with job.checking(suite + " report"):
        if not started:
            raise ValueError("No RSpec dispatch marker.")
        report = read(work / "examples.json")
        session = read(work / "session.json")
        output = report + b"\0" + session
        record["observedHash"] = assessment.digest(output)
        document = assessment.document(session)
        if (
            document.keys()
            != {
                "invocation",
                "project",
                "name",
                "ruby",
                "bundler",
                "locked",
                "gemfile",
                "frozen",
                "unfiltered",
                "cases",
                "rspec",
                "standard",
            }
            or not isinstance(document["cases"], list)
            or not all(
                isinstance(v, str) and v.isprintable() for v in document["cases"]
            )
        ):
            raise ValueError("Invalid RSpec attendance.")
        record["session"] = document
    with job.checking(label):
        process_receipt.receive(
            job,
            suite,
            record,
            process.stdout,
            output,
            operation="ruby",
            required=True,
            path=order["project"],
            command=command(order),
        )
    if not record["admitted"]:
        job.gaps.add(label)
    if report is not None and not record.get("rejectedOutput"):
        actual = examples(job, suite, report, discovery=False)
        if sorted(actual, key=lambda row: row["id"]) != sorted(
            order["examples"], key=lambda row: row["id"]
        ):
            job.gaps.add(suite + " changed examples")


def clean(checkout: Path, candidate: str) -> None:
    if git(checkout, "rev-parse", "HEAD").decode().strip() != candidate or git(
        checkout, "status", "--porcelain", "--ignored=matching", "--untracked-files=all"
    ):
        raise ValueError("Unexpected files or revision in Ruby checkout.")


def verify(
    root: Path,
    directory: Path,
    project: str,
    job: Verdict,
    request: dict[str, str],
    tool: tuple[Path, str] | None,
) -> None:
    from .ci import build_info, eng_payload

    suite = "ruby " + project
    ticket = uuid.uuid4().hex
    work = directory / ticket
    checkout = work / ("checkout-" + ticket)
    member = (checkout / project).parent
    candidate = request["candidate"]
    git(
        root,
        "clone",
        "-q",
        "--no-local",
        "--no-checkout",
        "--single-branch",
        ".",
        str(checkout),
    )
    git(checkout, "checkout", "-q", "--detach", candidate)
    clean(checkout, candidate)
    env = environment(work, member)
    try:
        if member.resolve() != member or (checkout / project).is_symlink():
            raise ValueError("Linked Ruby project.")
        for path in [
            member / "Gemfile",
            member / "Gemfile.lock",
            checkout / project,
            checkout / "repo/tests/ci_rspec.rb",
        ]:
            read(path)
        ruby = shutil.which("ruby", path=env["PATH"])
        bundle = shutil.which("bundle", path=env["PATH"])
        if (
            not ruby
            or not bundle
            or not all(Path(p).is_absolute() for p in (ruby, bundle))
        ):
            raise ValueError("Missing Ruby or Bundler.")
        version = subprocess.check_output(
            [ruby, "--version"], cwd=member, env=env, text=True
        ).split()
        locked = subprocess.check_output(
            [ruby, bundle, "--version"], cwd=member, env=env, text=True
        ).strip()
        if (
            len(version) < 2
            or version[0] != "ruby"
            or not re.fullmatch(r"4\.\d+\.\d+", locked)
        ):
            raise ValueError("Unsupported Ruby toolchain.")
        order: dict = dict(
            checkout=str(checkout),
            project=project,
            candidate=candidate,
            invocation=ticket,
            attempt=request["attempt"],
            projectHash=bootstrap.digest(checkout / project),
            lockHash=bootstrap.digest(member / "Gemfile.lock"),
            ruby=dict(
                path=ruby, version=version[1], digest=bootstrap.digest(Path(ruby))
            ),
            bundle=dict(
                path=bundle, version=locked, digest=bootstrap.digest(Path(bundle))
            ),
        )
        cmd = [ruby, bundle, "_" + locked + "_"]
        code = subprocess.run(
            [*cmd, "install", "--jobs", "2"], cwd=member, env=env
        ).returncode
        job.exit(suite + " install", code)
        if code:
            raise ValueError("Frozen bundle install failed.")
        with job.checking(suite + " style"):
            style(job, suite + " style", member, work, env, cmd)
        clean(checkout, candidate)
        listing = work / "listing.json"
        if listing.exists() or listing.is_symlink():
            raise ValueError("Occupied RSpec listing.")
        command_line = [
            *cmd,
            "exec",
            "rspec",
            "--dry-run",
            "--format",
            "json",
            "--out",
            str(listing),
        ]
        code = subprocess.run(command_line, cwd=member, env=env).returncode
        job.exit(suite + " list", code)
        payload = read(listing)
        cases = examples(job, suite, payload, discovery=True)
        if code:
            raise ValueError("RSpec discovery failed.")
        job.select(suite, [case["id"] for case in cases])
        if not tool:
            raise ValueError("No selected CLI for RSpec.")
        entry, selected = tool
        if build_info(entry) != selected:
            raise ValueError("Changed CLI before RSpec.")
        bind(job, "eng " + suite, eng_payload(selected))
        order.update(
            tool=str(entry),
            assemblyHash=bootstrap.digest(entry),
            listingHash=assessment.digest(payload),
            examples=cases,
        )
        clean(checkout, candidate)
        dispatch(job, suite, work, member, env, entry, order)
    finally:
        clean(checkout, candidate)


def collect(
    root: Path,
    directory: Path,
    job: Verdict,
    request: dict[str, str],
    tool: tuple[Path, str] | None,
) -> None:
    from .ci import sources

    for path in sorted(sources(root, ":(glob,icase)**/*.gemspec")):
        project = path.relative_to(root).as_posix()
        with job.checking("ruby " + project):
            verify(root, directory, project, job, request, tool)
