"""Locked MSBuild target expansion and native test discovery, before dispatch."""

import hashlib
import json
import os
import shutil
import subprocess
import uuid
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from . import assessment, bootstrap, native_locations
from .trace_input import unique

if TYPE_CHECKING:
    from .ci import Verdict

FLAGS = ("IsTestProject", "IsTestingPlatformApplication", "UsingMSTestSdk")
COMMON = "MSBuildProjectFullPath,Configuration,RestoreLockedMode,NETCoreSdkVersion,ArtifactsPath"


def program(root: Path, job: Verdict) -> dict[str, str]:
    host = shutil.which("dotnet")
    if not host or not Path(host).is_absolute():
        raise ValueError("Missing dotnet host.")
    version = subprocess.check_output([host, "--version"], cwd=root, text=True).strip()
    if not version or job.tools.setdefault("dotnet --version", version) != version:
        raise ValueError("Changed .NET SDK.")
    return {"path": host, "version": version, "digest": bootstrap.digest(Path(host))}


def read_output(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing regular file: {path}")
    data = path.read_bytes()
    if not data:
        raise ValueError(f"Empty file: {path}")
    return data


def write(file: Path, data: bytes) -> str:
    with file.open("xb") as stream:
        stream.write(data)
    return hashlib.sha256(data).hexdigest()


def run(
    root: Path,
    job: Verdict,
    name: str,
    observations: dict,
    key: str,
    args: list[str],
    *,
    listing=False,
    english=False,
) -> bytes:
    """Record actual setup processes separately; none is a test execution."""
    if key in observations:
        raise ValueError("Repeated .NET setup step.")
    options = (
        {**os.environ, "DOTNET_CLI_UI_LANGUAGE": "en-US", "VSLANG": "1033"}
        if english
        else None
    )
    result = subprocess.run(
        args.copy(), cwd=root, env=options, stdout=subprocess.PIPE if listing else None
    )
    observations[key] = {"command": result.args, "exit": result.returncode}
    if result.returncode:
        job.failures.add(name + " " + key)
        raise ValueError(f"{key} exited {result.returncode}.")
    if result.args != args:
        raise ValueError(f"Unexpected {key} command.")
    return result.stdout or b""


def fingerprint(row: dict) -> dict[str, str]:
    """Seal each field supplied by MSBuild, before targets or discovery are added."""
    return {
        k: assessment.digest(assessment.encode(v))
        for k, v in row.items()
        if k not in ("targets", "methods", "listing")
    }


@dataclass
class Project:
    root: Path
    work: Path
    job: Verdict
    path: str
    host: dict[str, str]
    record: dict

    @property
    def directory(self) -> Path:
        return self.work / ("project-" + self.record["invocation"])

    def msbuild(
        self, label: str, record: dict, output: Path, framework: str = ""
    ) -> tuple[dict, dict]:
        step = "build" if framework else "restore"
        report = output / (step + ".json")
        properties = "TargetFramework," + COMMON
        command = [
            self.host["path"],
            "msbuild",
            str(self.root / self.path),
            "-p:Configuration=Release",
            "-p:RestoreLockedMode=true",
            f"-p:ArtifactsPath={self.directory}",
        ]
        if framework:
            command.extend(
                [
                    "-target:Build",
                    f"-p:TargetFramework={framework}",
                    "-getProperty:" + properties + ",TargetPath," + ",".join(FLAGS),
                    "-getItem:PackageReference,Compile",
                ]
            )
        else:
            command.extend(
                ["-target:Restore", "-getProperty:" + properties + ",TargetFrameworks"]
            )
        command.append(f"-getResultOutputFile:{report}")
        run(self.root, self.job, label, record, step, command)
        data = read_output(report)
        record[step]["hash"] = hashlib.sha256(data).hexdigest()
        try:
            result = json.loads(data, object_pairs_hook=unique)
        except RecursionError as exc:
            raise ValueError("Invalid MSBuild report.") from exc
        props = result.get("Properties") if isinstance(result, dict) else None
        if (
            not isinstance(props, dict)
            or props.get("MSBuildProjectFullPath") != str(self.root / self.path)
            or props.get("Configuration") != "Release"
            or props.get("RestoreLockedMode") != "true"
            or props.get("NETCoreSdkVersion") != self.host["version"]
            or props.get("ArtifactsPath") != str(self.directory)
        ):
            raise ValueError("Different locked MSBuild inputs.")
        return props, result

    def restore(self) -> list[str]:
        self.directory.mkdir(parents=True)
        props, _ = self.msbuild("native " + self.path, self.record, self.directory)
        if not all(
            isinstance(props.get(k), str)
            for k in ("TargetFramework", "TargetFrameworks")
        ):
            raise ValueError("Missing target framework properties.")
        declared = props["TargetFrameworks"] or props["TargetFramework"]
        frameworks = [item.strip() for item in declared.split(";")]
        if not all(frameworks) or len(set(frameworks)) != len(frameworks):
            raise ValueError("Expected distinct, nonempty target frameworks.")
        self.record["frameworks"] = frameworks.copy()
        self.job.ledger.setups.setdefault(
            "native " + self.path, fingerprint(self.record)
        )
        self.job.expansion.frameworks[self.path] = frameworks.copy()
        return frameworks

    def build(
        self, name: str, work: Path, framework: str, required: set[Path]
    ) -> tuple[dict, set[Path]]:
        work.mkdir()
        target: dict = {"directory": str(work), "framework": framework}
        self.record["targets"][framework] = target
        props, result = self.msbuild(name, target, work, framework)
        if (
            props.get("TargetFramework") != framework
            or not isinstance(props.get("TargetPath"), str)
            or not all(isinstance(props.get(f), str) for f in FLAGS)
        ):
            raise ValueError("Invalid MSBuild test properties.")
        values = {props[f].lower() for f in FLAGS}
        if not values <= {"", "true", "false"}:
            raise ValueError(f"Invalid test flags: {values}")
        items = result.get("Items")
        files = items.get("Compile") if isinstance(items, dict) else None
        if not isinstance(files, list) or not all(
            isinstance(f, dict)
            and isinstance(f.get("FullPath"), str)
            and Path(f["FullPath"]).is_absolute()
            for f in files
        ):
            raise ValueError("Missing MSBuild compile inputs.")
        compiled = {Path(f["FullPath"]) for f in files}
        inputs = sorted(
            f.relative_to(self.root).as_posix() for f in compiled & required
        )
        target.update(inputs=inputs, kind="tests" if "true" in values else "helper")
        if target["kind"] == "tests":
            assembly = Path(props["TargetPath"])
            if (
                not assembly.is_absolute()
                or assembly.resolve() != assembly
                or not assembly.is_relative_to(self.directory)
                or not assembly.is_file()
            ):
                raise ValueError(f"Missing test executable for {framework}.")
            refs = items.get("PackageReference") if isinstance(items, dict) else None
            if not isinstance(refs, list) or not all(
                isinstance(ref, dict) and isinstance(ref.get("Identity"), str)
                for ref in refs
            ):
                raise ValueError("Missing MSBuild package reference list.")
            xunit = "xunit.runner.visualstudio" in {
                ref["Identity"].lower() for ref in refs
            }
            target.update(
                assembly=str(assembly),
                runner="vstest" if xunit else "mtp",
                targetHash=bootstrap.digest(assembly),
                payloadHash=write(work / "payload.json", payload(assembly)),
            )
            self.job.inputs[name] = inputs.copy()
        self.job.ledger.setups.setdefault(name, fingerprint(target))
        self.job.expansion.builds[name] = target["kind"]
        return target, compiled


def prepare(
    root: Path,
    work: Path,
    job: Verdict,
    path: str,
    host: dict[str, str],
    request: dict[str, str],
) -> Project:
    if path in job.dotnet_setup:
        raise ValueError("Repeated project setup.")
    record: dict = {
        "invocation": uuid.uuid4().hex,
        "project": path,
        "projectHash": bootstrap.digest(root / path),
        "checkout": str(root),
        "host": host.copy(),
        "targets": {},
        "attempt": request["attempt"],
        "candidate": request["candidate"],
    }
    job.dotnet_setup[path] = record
    return Project(root, work, job, path, host, record)


def payload(assembly: Path) -> bytes:
    files = {}
    for path in assembly.parent.rglob("*"):
        if path.is_file() and path.suffix in {".dll", ".so", ".dylib", ".json", ".pdb"}:
            if path.is_symlink():
                raise ValueError("Linked test dependency.")
            files[path.relative_to(assembly.parent).as_posix()] = bootstrap.digest(path)
    return json.dumps(files, sort_keys=True).encode()


def vstest_cases(methods: list[str], listing: str) -> list[str]:
    """Keep xUnit theory rows distinct; the SDK's FQN file collapses them."""
    lines = listing.splitlines()
    if (
        not lines
        or not lines[0].startswith("VSTest version ")
        or lines[1:3] != ["", "The following Tests are available:"]
    ):
        raise ValueError("Unrecognized VSTest discovery header.")
    names = []
    for line in lines[3:]:
        if not line.startswith("    ") or not line.strip():
            raise ValueError(f"Unexpected VSTest discovery line: {line!r}")
        names.append(line[4:])
    owners = {name.partition("(")[0] for name in names}
    if not unique_cases(methods):
        raise ValueError("Expected distinct, nonempty VSTest method selection.")
    duplicates = {
        n.partition("(")[0] for n, count in Counter(names).items() if count > 1
    }
    if duplicates:
        raise ValueError(
            f"Duplicate VSTest display names in {sorted(duplicates)}. "
            "Use distinct, serializable theory arguments; long names may be truncated."
        )
    if owners != set(methods):
        raise ValueError(
            f"VSTest method mismatch: missing={sorted(set(methods) - owners)}, "
            f"unexpected={sorted(owners - set(methods))}"
        )
    return names


def unique_cases(cases: list[str]) -> bool:
    return (
        bool(cases) and len(cases) == len(set(cases)) and all(c.strip() for c in cases)
    )


def discover(
    root: Path,
    work: Path,
    job: Verdict,
    name: str,
    assembly: Path,
    xunit: bool,
    target: dict,
    host: str,
    locate: bool,
) -> list[str]:
    """Do not use an unverified assembly for either part of discovery."""
    if (
        str(assembly) != target["assembly"]
        or ("vstest" if xunit else "mtp") != target["runner"]
    ):
        raise ValueError("Different .NET target before discovery.")
    if (
        bootstrap.digest(assembly) != target["targetHash"]
        or hashlib.sha256(payload(assembly)).hexdigest() != target["payloadHash"]
    ):
        raise ValueError("Changed test assembly or dependency.")
    discovery = None
    batches = None
    display: dict[str, str] = {}
    if xunit:
        base = [host, "vstest", str(assembly)]
        selection = work / "names.txt"
        run(
            root,
            job,
            name,
            target,
            "methods",
            [
                *base,
                "--ListFullyQualifiedTests",
                f"--ListTestsTargetPath:{selection}",
                f"--Diag:{work / 'discovery.log'}",
            ],
        )
        data = read_output(selection)
        target["methods"]["hash"] = hashlib.sha256(data).hexdigest()
        methods = data.decode("utf-8-sig").splitlines()
        listing = run(
            root,
            job,
            name,
            target,
            "listing",
            [*base, "--ListTests"],
            listing=True,
            english=True,
        )
        target["listing"]["hash"] = write(work / "listing.txt", listing)
        distinct = list(dict.fromkeys(methods))
        cases = vstest_cases(distinct, listing.decode("utf-8"))
        if len(distinct) != len(methods):
            # A repeated method needs proof from the same discovery, even
            # for a target without source witnesses. Never list it again.
            batches = native_locations.discover_vstest(
                work / "discovery.log", assembly, cases
            )
            if batches.methods != Counter(methods):
                raise ValueError("VSTest methods do not match discovery batches.")
    else:
        listing = run(
            root,
            job,
            name,
            target,
            "listing",
            [host, str(assembly), "--list-tests", "json"],
            listing=True,
        )
        target["listing"]["hash"] = write(work / "listing.txt", listing)
        discovery = native_locations.discover_mtp(listing)
        cases = [case["uid"] for case in discovery.cases]
        display = {
            case["uid"]: case["displayName"]
            for case in discovery.cases
            if isinstance(case.get("displayName"), str)
        }
    if not unique_cases(cases):
        # Repeated MTP rows are distinct from duplicate JSON fields. As
        # before, retain the original list and independent failure evidence
        # from one unfiltered run; it cannot be a qualifying dispatch.
        job.gaps.add(name + " selection")
        locate = False
    for case in cases:
        case.encode("utf-8")
    job.select(name, cases)
    for case in cases:
        print(
            "Native test",
            case,
            display.get(case, "").encode("utf-8", "backslashreplace").decode(),
            flush=True,
        )
    if locate:
        with job.checking(name + " source locations"):
            if discovery is None:
                batches = batches or native_locations.discover_vstest(
                    work / "discovery.log", assembly, cases
                )
                job.native_locations[name] = native_locations.vstest(root, batches)
            else:
                job.native_locations[name] = native_locations.mtp(
                    root, discovery, cases
                )
            job.ledger.refer(name, job.native_locations[name])
    return cases
