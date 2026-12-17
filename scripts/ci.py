"""Verify one PR merge on a fresh runner. Never read another attempt's reports."""

import hashlib
import json
import os
import subprocess
import sys
import tomllib
from collections import Counter, defaultdict
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from scripts import node


@dataclass
class Verdict:
    failures: set[str] = field(default_factory=set)
    gaps: set[str] = field(default_factory=set)

    @contextmanager
    def checking(self, name: str) -> Generator[None]:
        """Unavailable evidence for one check must not hide another check."""
        print(f"Checking {name}", flush=True)
        try:
            yield
        except (
            OSError,
            ValueError,
            subprocess.CalledProcessError,
            ElementTree.ParseError,
        ) as error:
            print(f"{name}: {error}", flush=True)
            self.gaps.add(name)
            if isinstance(error, subprocess.CalledProcessError):
                self.failures.add(name)

    def exit(self, name: str, code: int) -> None:
        print(f"{name} exited {code}", flush=True)
        if code:
            self.failures.add(name)
        if code < 0:
            self.gaps.add(name)

    def coverage(
        self, name: str, expected: list[str], observations: Iterable[tuple[str, str]]
    ) -> None:
        """CIProtocol.Summary for reports generated inside this attempt."""
        wanted = set(expected)
        if not wanted or len(wanted) != len(expected) or "" in wanted:
            self.gaps.add(f"{name} selection")
        outcomes: dict[str, set[str]] = defaultdict(set)
        for item, status in observations:
            outcomes[item].add(status)
            if status == "failed":
                self.failures.add(f"{name} {item}")
        for item in wanted | outcomes.keys():
            if item not in wanted or outcomes.get(item) not in ({"passed"}, {"failed"}):
                self.gaps.add(f"{name} {item}")
        print(
            f"{name}: {len(wanted)} expected items, {len(outcomes)} reported",
            flush=True,
        )

    def finish(self) -> int:
        for label, items in (("Failures", self.failures), ("Gaps", self.gaps)):
            print(f"{label}: {json.dumps(sorted(items))}")
        return int(bool(self.failures or self.gaps))


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root)


def check_checkout(root: Path, candidate: str) -> None:
    if git(root, "rev-parse", "HEAD").decode().strip() != candidate:
        raise ValueError("HEAD does not match the requested merge commit.")
    if git(root, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("The checkout has local changes.")


def parents(root: Path, commit: str) -> list[str]:
    header = git(root, "cat-file", "commit", commit).split(b"\n\n", 1)[0]
    return [
        line[7:].decode("ascii")
        for line in header.split(b"\n")
        if line.startswith(b"parent ")
    ]


def incoming(root: Path, base: str, head: str) -> tuple[list[str], bool]:
    """Return confirmed obligations separately from history completeness."""
    if parents(root, "HEAD") != [base, head]:
        raise ValueError("The merge parents do not match the requested base and head.")
    shallow = git(root, "rev-parse", "--is-shallow-repository").strip()
    full = shallow == b"false"
    if not full:
        # A shallow boundary looks like a root to rev-list. If its actual
        # object has parents, any source commit might already be in the base.
        try:
            roots = git(root, "rev-list", "--max-parents=0", base, "--").splitlines()
            if not roots or any(parents(root, oid.decode("ascii")) for oid in roots):
                return [], False
        except subprocess.CalledProcessError:
            return [], False
    commits = git(root, "rev-list", head, f"^{base}", "--").decode("ascii").splitlines()
    return commits, full


def messages(root: Path, path: Path, commits: list[str], verdict: Verdict) -> None:
    print(f"Incoming commits: {len(commits)}")
    for commit in commits:
        label = f"message {commit}"
        with verdict.checking(label):
            raw = git(root, "cat-file", "commit", commit)
            path.write_bytes(raw.partition(b"\n\n")[2])
            hook = subprocess.run(["hk", "run", "commit-msg", path], cwd=root)
            verdict.exit(label, hook.returncode)


def report_object(data: bytes, source: str) -> dict:
    try:
        value = json.loads(data)
    except ValueError as error:
        raise ValueError(f"Invalid {source} JSON: {error}") from error
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object from {source}.")
    return value


def pytest_plan(root: Path) -> dict[Path, set[Path]]:
    """Assign conventional test modules before any environment is collected."""
    plan: dict[Path, set[Path]] = {root: set()}
    if not (root / ".git").exists():
        return plan
    listing = git(
        root,
        "ls-files",
        "-z",
        "--cached",
        "--others",
        "--exclude-standard",
        "--",
        ":(glob)**/tests/pyproject.toml",
        ":(glob)**/tests/**/test_*.py",
        ":(glob)**/tests/**/*_test.py",
    )
    files = {root / os.fsdecode(name) for name in listing.split(b"\0") if name}
    modules = set()
    for path in sorted(files):
        if path.name != "pyproject.toml":
            modules.add(path)
        elif path.is_file():
            with path.open("rb") as stream:
                data = tomllib.load(stream)
            if (
                "project" in data
                and isinstance(data.get("tool"), dict)
                and "pytest" in data["tool"]
            ):
                plan[path.parent] = set()
    for module in modules:
        owner = next(parent for parent in module.parents if parent in plan)
        plan[owner].add(module)
    return plan


def pytest_suites(root: Path, work: Path, verdict: Verdict) -> None:
    plan = pytest_plan(root)
    for index, (project, modules) in enumerate(plan.items()):
        label = "" if project == root else project.relative_to(root).as_posix()
        selection = f"pytest selection {label}".rstrip()
        with verdict.checking(selection):
            directory = work / f"python-{index}"
            directory.mkdir()
            pytest_project(project, directory, verdict, label, modules, set(plan))


def pytest_project(
    root: Path,
    work: Path,
    verdict: Verdict,
    label: str,
    modules: set[Path],
    roots: set[Path],
) -> None:
    # Collect once without a marker filter. Neither worker defines its own scope.
    env = {**os.environ, "PYTEST_ADDOPTS": ""}
    suites = [("repository", "not tlc"), ("models", "tlc")]
    if label:
        if not (root / "uv.lock").is_file():
            raise ValueError(f"Missing test lockfile: {label}/uv.lock")
        command = ["uv", "run", "--locked", "--project", ".", "python"]
        env.pop("VIRTUAL_ENV", None)
        env["UV_PROJECT_ENVIRONMENT"] = str(work / "venv")
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
        suites = [(f"python {label}", "")]
    else:
        command = [sys.executable]
        env["CI_ENG_LOG"] = str(work.parent / "eng.log")
    command.extend(["-m", "pytest", "-p", "tests.ci_pytest", "-q"])
    selection = work / "selection.json"
    check = f"pytest selection {label}".rstrip()
    collection = subprocess.run(
        [*command, "--collect-only"],
        cwd=root,
        env={**env, "CI_PYTEST_REPORT": str(selection)},
    )
    verdict.exit(check, collection.returncode)
    if collection.returncode:
        verdict.gaps.add(check)
    discovery = report_object(selection.read_bytes(), "pytest discovery")
    print(f"{check}: {discovery['python']}", flush=True)
    verdict.gaps.update(f"{check} {item}" for item in discovery["gaps"])
    collected = {Path(path) for path in discovery["modules"]}
    for file in modules - collected:
        verdict.gaps.add(f"{check} {file.relative_to(root).as_posix()}")
    for file in collected:
        boundary = next((p for p in file.parents if p in roots), None)
        if boundary != root:
            verdict.gaps.add(f"{check} unexpected module {file}")
    if collection.returncode:
        # A failed discovery can identify omissions but not a complete plan.
        return
    for index, (name, marker) in enumerate(suites):
        with verdict.checking(name):
            expected = [
                case
                for case, suite in discovery["cases"]
                if not marker or suite == name
            ]
            print(f"{name}: {len(expected)} tests selected", flush=True)
            report = work / f"{index}.jsonl"
            tests = subprocess.run(
                [*command, *(["-m", marker] if marker else [])],
                cwd=root,
                env={**env, "CI_PYTEST_REPORT": str(report)},
            )
            verdict.exit(name, tests.returncode)
            with report.open(encoding="utf-8") as stream:
                verdict.coverage(
                    name,
                    [
                        f"{node} {phase}"
                        for node in expected
                        for phase in ("setup", "call", "teardown")
                    ],
                    (
                        (f"{node} {phase}", status)
                        for node, phase, status in map(json.loads, stream)
                    ),
                )


def build_info(assembly: Path) -> str:
    lines = [f"Running dotnet {assembly}"]
    if not assembly.is_file():
        raise FileNotFoundError(assembly)
    for path in sorted(assembly.parent.rglob("*")):
        if path.is_file() and path.suffix in {".dll", ".json", ".so", ".dylib"}:
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            lines.append(f"{digest}  {path.relative_to(assembly.parent).as_posix()}")
    return "\n".join(lines)


ENG_TESTS = "eng/tests/Eng.Tests/Eng.Tests.csproj"


def native(root: Path, work: Path, verdict: Verdict) -> None:
    # Test roots may also contain helpers. MSBuild decides which outputs
    # are test applications. Ownership is checked separately by eng.
    listing = git(
        root,
        "ls-files",
        "-z",
        "--cached",
        "--others",
        "--exclude-standard",
        "--",
        ":(glob,icase)**/tests/**/*.csproj",
    )
    projects = {os.fsdecode(p) for p in listing.split(b"\0") if p}
    if ENG_TESTS not in projects:
        verdict.gaps.add(f"native {ENG_TESTS}")
    for index, project in enumerate(sorted(projects)):
        name = f"native {project}"
        with verdict.checking(name):
            directory = work / str(index)
            directory.mkdir(parents=True)
            build = [
                "dotnet",
                "msbuild",
                str(root / project),
                "-p:Configuration=Release",
                "-p:RestoreLockedMode=true",
                f"-p:ArtifactsPath={directory}",
            ]
            # The outer build may have none of the test properties.
            frameworks = restore_frameworks(root, build, directory)
            for number, framework in enumerate(frameworks):
                target = f"{name} [{framework}]"
                with verdict.checking(target):
                    output = directory / str(number)
                    output.mkdir()
                    suite = native_build(root, build, output, framework)
                    if suite is not None:
                        native_suite(root, output, verdict, target, *suite)
                    elif project == ENG_TESTS:
                        verdict.gaps.add(target)
                    else:
                        print(f"Build only: {target}", flush=True)


def restore_frameworks(root: Path, build: list[str], work: Path) -> list[str]:
    report = work / "restore.json"
    subprocess.run(
        [
            *build,
            "-target:Restore",
            "-getProperty:TargetFramework,TargetFrameworks",
            f"-getResultOutputFile:{report}",
        ],
        cwd=root,
        check=True,
    )
    props = report_object(report.read_bytes(), "MSBuild").get("Properties")
    keys = ("TargetFramework", "TargetFrameworks")
    if not isinstance(props, dict) or not all(
        isinstance(props.get(key), str) for key in keys
    ):
        raise ValueError("Missing target framework properties.")
    declared = props["TargetFrameworks"] or props["TargetFramework"]
    frameworks = [item.strip() for item in declared.split(";")]
    if not all(frameworks) or len(set(frameworks)) != len(frameworks):
        raise ValueError("Expected distinct, nonempty target frameworks.")
    return frameworks


def native_build(
    root: Path, build: list[str], work: Path, framework: str
) -> tuple[Path, bool] | None:
    report = work / "build.json"
    flags = ("IsTestProject", "IsTestingPlatformApplication", "UsingMSTestSdk")
    subprocess.run(
        [
            *build,
            "-target:Build",
            f"-p:TargetFramework={framework}",
            "-getProperty:TargetPath,TargetFramework," + ",".join(flags),
            "-getItem:PackageReference",
            f"-getResultOutputFile:{report}",
        ],
        cwd=root,
        check=True,
    )
    result = report_object(report.read_bytes(), "MSBuild")
    props = result.get("Properties")
    if (
        not isinstance(props, dict)
        or props.get("TargetFramework") != framework
        or not isinstance(props.get("TargetPath"), str)
        or not all(isinstance(props.get(key), str) for key in flags)
    ):
        raise ValueError("Invalid MSBuild test properties.")
    values = {props[key].lower() for key in flags}
    if not values <= {"", "true", "false"}:
        raise ValueError(f"Invalid test flags: {values}")
    if "true" not in values:
        return None
    assembly = Path(props["TargetPath"]).resolve()
    if not assembly.is_relative_to(work.parent.resolve()) or not assembly.is_file():
        raise ValueError(f"Missing test executable for {framework}.")
    items = result.get("Items")
    references = items.get("PackageReference") if isinstance(items, dict) else None
    if not isinstance(references, list) or not all(
        isinstance(ref, dict) and isinstance(ref.get("Identity"), str)
        for ref in references
    ):
        raise ValueError("Missing MSBuild package reference list.")
    # Select before discovery. The xUnit v3 MTP UID is not its TRX GUID.
    packages = {ref["Identity"].lower() for ref in references}
    return assembly, "xunit.runner.visualstudio" in packages


def native_suite(
    root: Path, work: Path, verdict: Verdict, name: str, assembly: Path, xunit: bool
) -> None:
    print(build_info(assembly), flush=True)
    if xunit:
        expected, code = vstest(root, work, assembly)
        key = "testName"
    else:
        expected, code = mtp(root, work, assembly)
        key = "testId"
    verdict.exit(name, code)
    results = ElementTree.parse(work / "tests.trx").iterfind(
        "./{*}Results/{*}UnitTestResult"
    )
    verdict.coverage(
        name,
        expected,
        ((case.get(key, ""), case.get("outcome", "").lower()) for case in results),
    )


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
    if not methods or len(set(methods)) != len(methods):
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


def vstest(root: Path, work: Path, assembly: Path) -> tuple[list[str], int]:
    command = ["dotnet", "vstest", assembly]
    selection = work / "names.txt"
    subprocess.run(
        [
            *command,
            "--ListFullyQualifiedTests",
            f"--ListTestsTargetPath:{selection}",
        ],
        cwd=root,
        check=True,
    )
    methods = selection.read_text(encoding="utf-8-sig").splitlines()
    listing = subprocess.check_output(
        [*command, "--ListTests"],
        cwd=root,
        env={**os.environ, "DOTNET_CLI_UI_LANGUAGE": "en-US", "VSLANG": "1033"},
        encoding="utf-8",
    )
    expected = vstest_cases(methods, listing)
    for case in expected:
        print("Native test", case)
    tests = subprocess.run(
        [*command, "--Logger:trx;LogFileName=tests.trx", f"--ResultsDirectory:{work}"],
        cwd=root,
    )
    return expected, tests.returncode


def mtp(root: Path, work: Path, assembly: Path) -> tuple[list[str], int]:
    command = ["dotnet", assembly]
    discovery = report_object(
        subprocess.check_output([*command, "--list-tests", "json"], cwd=root),
        "test discovery",
    )
    if discovery.get("schemaVersion") != 1:
        raise ValueError("Unsupported MSTest discovery schema.")
    cases = discovery.get("tests")
    if not isinstance(cases, list) or not all(
        isinstance(case, dict) and isinstance(case.get("uid"), str) for case in cases
    ):
        raise ValueError("Missing MSTest discovery IDs.")
    expected = [case["uid"] for case in cases]
    for case in cases:
        print("Native test", case["uid"], case.get("displayName", ""))
    tests = subprocess.run(
        [
            *command,
            "--results-directory",
            work,
            "--report-trx",
            "--report-trx-filename",
            "tests.trx",
        ],
        cwd=root,
    )
    return expected, tests.returncode


def node_suites(root: Path, work: Path, verdict: Verdict) -> None:
    """Keep package builds and pack/unpack hooks away from the user's checkout."""
    with verdict.checking("node selection"):
        revision = git(root, "rev-parse", "HEAD").decode().strip()
        check_checkout(root, revision)
        for index, version in enumerate(node.versions(root)):
            with verdict.checking(f"node {version}"):
                env = node.environment(root, version)
                directory = work / str(index)
                checkout = directory / "checkout"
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
                git(checkout, "checkout", "-q", "--detach", revision)
                check_checkout(checkout, revision)
                node.verify(checkout, directory / "reports", verdict, version, env)
                check_checkout(checkout, revision)
        check_checkout(root, revision)


def check(root: Path, base: str, head: str, candidate: str, attempt: str) -> int:
    if not attempt.strip():
        raise ValueError("Missing run and attempt reference.")
    print(
        f"Attempt {attempt}\nBase {base}\nHead {head}\nCandidate {candidate}",
        flush=True,
    )
    check_checkout(root, candidate)
    verdict = Verdict()
    with TemporaryDirectory() as directory:
        work = Path(directory)
        with verdict.checking("tools"):
            subprocess.run(
                ["mise", "ls", "--project", "--no-truncate"], cwd=root, check=True
            )
            subprocess.run(["dotnet", "--version"], cwd=root, check=True)
            subprocess.run(["dotnet", "--list-runtimes"], cwd=root, check=True)
        with verdict.checking("files"):
            verdict.exit(
                "files", subprocess.run(["hk", "check", "--all"], cwd=root).returncode
            )
        with verdict.checking("message scope"):
            commits, full = incoming(root, base, head)
            if not full:
                print("Full history is required for message coverage.", flush=True)
                verdict.gaps.add("message scope")
            messages(root, work / "message", commits, verdict)
        with verdict.checking("pytest selection"):
            pytest_suites(root, work, verdict)
        with verdict.checking("eng build"):
            build = (work / "eng.log").read_text(encoding="utf-8").strip()
            if not build:
                raise ValueError("Missing CLI build details.")
            print(build, flush=True)
        with verdict.checking("native"):
            native(root, work / "native", verdict)
        with verdict.checking("node workspace"):
            if node.required(root):
                node_suites(root, work / "node", verdict)
        with verdict.checking("final checkout"):
            check_checkout(root, candidate)
    return verdict.finish()
