"""Verify one PR merge on a fresh runner. Never read another attempt's reports."""

import json
import os
import subprocess
import sys
import tomllib
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from xml.etree import ElementTree

from . import (
    acceptance,
    adr_index,
    bootstrap,
    native_locations,
    node,
    node_execution,
    pytest_execution,
)
from .selection import Expansion, admit, reconcile
from .trace_report import trace_evidence


@dataclass
class Verdict:
    failures: set[str] = field(default_factory=set)
    gaps: set[str] = field(default_factory=set)
    selections: dict[str, list[str]] = field(default_factory=dict)
    outcomes: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    subtests: dict[str, dict[str, Counter[str]]] = field(default_factory=dict)
    exits: dict[str, int] = field(default_factory=dict)
    conflicting_exits: dict[str, list[int]] = field(default_factory=dict)
    inputs: dict[str, list[str]] = field(default_factory=dict)
    tools: dict[str, str] = field(default_factory=dict)
    routes: list[dict[str, str]] = field(default_factory=list)
    requirements: list[dict] = field(default_factory=list)
    decisions: list[dict[str, str]] | None = None
    bases: dict[str, list[str]] = field(default_factory=dict)
    trace: dict | None = None
    plan: dict | None = None
    expansion: Expansion = field(default_factory=Expansion)
    pytest_executions: dict[str, dict] = field(default_factory=dict)
    # Transient: the verified bytes, not a later read, supply case findings.
    verified_phases: dict[str, bytes] = field(default_factory=dict, repr=False)
    model_cases: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    node_versions: list[str] = field(default_factory=list)
    node_setup: dict[str, dict] = field(default_factory=dict)
    node_executions: dict[str, dict] = field(default_factory=dict)
    node_diagnostics: dict[str, dict] = field(default_factory=dict)
    display_names: dict[str, dict[str, str]] = field(default_factory=dict)
    native_locations: dict[str, dict[str, dict[str, str]]] = field(default_factory=dict)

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
                self.exit(name, error.returncode)

    def exit(self, name: str, code: int) -> None:
        first = self.exits.setdefault(name, code)
        if code != first:
            self.gaps.add(name + " conflicting exits")
            codes = self.conflicting_exits.setdefault(name, [first])
            if code not in codes:
                codes.append(code)
        print(f"{name} exited {code}", flush=True)
        if code:
            self.failures.add(name)
        if code < 0:
            self.gaps.add(name)

    def select(self, name: str, items: list[str]) -> None:
        """A suite can only be bound once, before dispatch."""
        if name in self.selections or name in self.exits or name in self.outcomes:
            raise ValueError(f"Repeated or late selection for {name}.")
        self.selections[name] = items.copy()

    def coverage(
        self, name: str, expected: list[str], observations: Iterable[tuple[str, str]]
    ) -> None:
        """CIProtocol.Summary for reports generated inside this attempt."""
        # Never create an expected set after receiving results. An unbound
        # suite can still supply failures but cannot qualify any witness.
        original = self.selections.get(name, [])
        if Counter(original) != Counter(expected):
            self.gaps.add(f"{name} selection")
        wanted = set(original)
        if not wanted or len(wanted) != len(original) or "" in wanted:
            self.gaps.add(f"{name} selection")
        outcomes: dict[str, set[str]] = defaultdict(set)
        for item, status in observations:
            outcomes[item].add(status)
            if status == "failed":
                self.failures.add(f"{name} {item}")
        self.outcomes[name] = {key: sorted(states) for key, states in outcomes.items()}
        for item in wanted | outcomes.keys():
            if item not in wanted or outcomes.get(item) not in ({"passed"}, {"failed"}):
                self.gaps.add(f"{name} {item}")
        print(
            f"{name}: {len(wanted)} expected items, {len(outcomes)} reported",
            flush=True,
        )

    def pytest_coverage(
        self, name: str, phases: list[str], rows: Iterable[str]
    ) -> None:
        """CI-003: project dynamic children onto their actual parent phase."""
        parents: dict[str, set[str]] = defaultdict(set)
        children: dict[str, Counter[str]] = defaultdict(Counter)
        for number, row in enumerate(rows, 1):
            try:
                data = json.loads(row)
            except json.JSONDecodeError:
                data = None
            match data:
                case [str(node), str(phase), str(status), bool(child)]:
                    item = f"{node} {phase}"
                case _:
                    self.gaps.add(f"{name} invalid pytest report line {number}")
                    continue
            if child:
                children[item][status] += 1
            else:
                parents[item].add(status)

        if children:
            self.subtests[name] = dict(children)
        for item, counts in children.items():
            if item not in parents:
                self.gaps.add(f"{name} {item}")
                if "failed" in counts:
                    self.failures.add(f"{name} {item}")
                continue
            # One passed child never cancels a sibling failure. A top-level
            # pass means the method finished, not that every child passed.
            problems = counts.keys() - {"passed"}
            if problems:
                if parents[item] == {"passed"}:
                    parents[item].clear()
                parents[item].update(problems)
        self.coverage(
            name,
            phases,
            ((item, status) for item, states in parents.items() for status in states),
        )

    def cases_for(self, file: str, name: str, missing: str) -> dict[str, list[str]]:
        checks: dict[str, list[str]] = {}
        if not file.endswith((".py", ".cs")):
            package, _, test = file.partition("/tests/")
            for version in self.node_versions:
                suite = f"node {version} {package} test"
                if name == "test:delivery":
                    suite += ":delivery"
                    if suite in self.exits and file in self.inputs.get(suite, []):
                        checks[suite] = []
                else:
                    matches = [
                        case
                        for case in self.selections.get(suite, [])
                        if case.partition("::")[0] == test
                        and case.partition("::")[2].split(" > ")[-1] == name
                    ]
                    if matches:
                        checks[suite] = matches
                if suite not in checks:
                    self.gaps.add(f"{missing} [{version}]")
            return checks

        for suite, items in self.selections.items():
            if file.endswith(".cs"):
                # Join through this target's compile inputs. Keep the runner's
                # actual discovery ID for the TRX comparison, not a method count.
                if not suite.startswith("native ") or file not in self.inputs.get(
                    suite, []
                ):
                    continue
                display = self.display_names.get(suite, {})
                observed = self.native_locations.get(suite, {})
                matches = [
                    item
                    for item in items
                    if display.get(item, item).partition("(")[0].split(".")[-1] == name
                    and observed.get(item) == {"file": file, "method": name}
                ]
            else:
                if suite not in {"repository", "models"} and not suite.startswith(
                    "python "
                ):
                    continue
                scope = (
                    suite.removeprefix("python ")
                    if suite.startswith("python ")
                    else "."
                )
                matches = [
                    item
                    for item in items
                    if item.endswith(" call")
                    and (Path(scope) / item.partition("::")[0]).as_posix() == file
                    and item.removesuffix(" call").partition("[")[0].split("::")[-1]
                    == name
                ]
            if matches:
                checks[suite] = matches
        return checks

    def bind(self) -> None:
        """Cross-reference the plan with this attempt, never infer a pass here."""
        for route in self.routes:
            label = f"{route['owner']} {route['id']}"
            models: dict[str, list[str]] = {}
            checks: dict[str, list[str]] = {}
            if config := route.get("config"):
                for suite, item in self.model_cases.get(config, []):
                    selected = self.selections.get(suite, [])
                    if item in selected and item in self.outcomes.get(suite, {}):
                        models.setdefault(suite, []).append(item)
                if not models:
                    self.gaps.add(f"{label} model {config}")
            if "manual" not in route:
                file, name = route["test"], route["witness"]
                missing = f"{label} test {file}::{name}"
                checks = self.cases_for(file, name, missing)
                if not checks:
                    self.gaps.add(missing)
            self.requirements.append({**route, "checks": checks, "modelChecks": models})

    def save(self, path: Path | None, request: dict[str, str]) -> Path:
        """Only export normalized observations. Reports never supply runner inputs."""
        result: dict[str, object] = {
            "request": request,
            "tools": self.tools,
            "inputs": self.inputs,
            "requirements": self.requirements,
            "selected": self.selections,
            "outcomes": self.outcomes,
            "subtests": self.subtests,
            "exits": self.exits,
            "failures": sorted(self.failures),
            "gaps": sorted(self.gaps),
        }
        if self.conflicting_exits:
            result["conflictingExits"] = self.conflicting_exits
        if self.plan is not None:
            result.update(self.plan)
        result["expansion"] = {
            **asdict(self.expansion),
            "nodeVersions": self.node_versions,
        }
        if (
            self.node_versions
            or self.node_setup
            or self.node_executions
            or self.node_diagnostics
        ):
            result.update(
                nodeSetup=self.node_setup,
                nodeExecutions=self.node_executions,
                nodeDiagnostics=self.node_diagnostics,
            )
        if self.pytest_executions:
            result["pytestExecutions"] = self.pytest_executions
        if self.native_locations:
            result["nativeLocations"] = self.native_locations
        if self.bases:
            result["basisLinks"] = self.bases
        if self.decisions is not None:
            result["decisionDeclarations"] = self.decisions
        if self.trace is not None:
            result["trace"] = self.trace
        with (
            path.open("x", encoding="utf-8")
            if path is not None
            else NamedTemporaryFile(
                "w",
                prefix="ci-evidence-",
                suffix=".json",
                encoding="utf-8",
                delete=False,
            )
        ) as stream:
            json.dump(result, stream, sort_keys=True)
            stream.write("\n")
            return Path(stream.name)

    def finish(self) -> int:
        for label, items in (("Failures", self.failures), ("Gaps", self.gaps)):
            print(f"{label}: {json.dumps(sorted(items))}")
        return int(bool(self.failures or self.gaps))


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root)


def review_scope(
    root: Path,
    base: str,
    candidate: str | None = None,
    *,
    inventory: dict[str, str] | None = None,
) -> dict[str, list[str]]:
    """Show both sides of moves. These are review prompts, not test filters."""
    old = (
        git(root, "rev-parse", "--verify", "--end-of-options", base + "^{commit}")
        .decode()
        .strip()
    )
    end = [candidate] if candidate is not None else []
    fields = git(
        root, "diff", "--no-renames", "--name-status", "-z", old, *end, "--"
    ).split(b"\0")[:-1]
    changes = {
        os.fsdecode(file): status.decode()
        for status, file in zip(fields[::2], fields[1::2], strict=True)
    }
    if candidate is None:
        for raw in git(root, "ls-files", "-z", "--others", "--exclude-standard").split(
            b"\0"
        ):
            if raw:
                changes[os.fsdecode(raw)] = "A"
    if inventory is not None:
        inventory.update(changes)
    review: dict[str, list[str]] = {"deleted": [], "criteria": [], "automation": []}
    for name, status in sorted(changes.items()):
        file = Path(name)
        if status == "D":
            review["deleted"].append(name)
        if {"tests", "specs", "verification", "docs"} & set(file.parts):
            review["criteria"].append(name)
        reader = any(
            file.is_relative_to(area)
            for area in (
                "scopes/eng/src",
                "repo/verification/catalog",
                "eng/src",
                "verification/catalog",
            )
        )
        build = file.suffix.lower() in {".csproj", ".props", ".targets"}
        if build or file.name == "repoCatalog.pkl":
            # A new ancestor can change effective imports without a project edit.
            review["guidance"] = [
                "repo/docs/02-architecture/repository-layout.md#msbuild-imports",
                "repo/verification/component-layout.md#shared-properties-and-package-versions",
            ]
        if (
            reader
            or file.parts[0] in {"scripts", ".github"}
            or file.is_relative_to("repo/scripts")
            or file.name
            in {
                "hk.pkl",
                "repoCatalog.pkl",
                "AGENTS.md",
                "SKILL.md",
                "pyproject.toml",
                "package.json",
                "mise.toml",
                "apm.yml",
                "global.json",
            }
            or file.name.startswith(("tsconfig", "vitest.config"))
            or build
        ):
            review["automation"].append(name)
    if review["automation"]:
        review.setdefault("guidance", []).append(
            "repo/docs/02-architecture/engineering-platform.md#where-to-add-behavior"
        )
    return review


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


def sources(root: Path, pattern: str) -> set[Path]:
    if not (root / ".git").exists():
        return set()
    names = git(
        root,
        "ls-files",
        "-z",
        "--cached",
        "--others",
        "--exclude-standard",
        "--",
        pattern,
    )
    return {root / os.fsdecode(raw) for raw in names.split(b"\0") if raw}


def check_inputs(
    root: Path, verdict: Verdict, name: str, expected: set[Path], seen: set[Path]
) -> None:
    verdict.inputs[name] = sorted(
        path.relative_to(root).as_posix() for path in expected
    )
    verdict.inputs[f"{name} observed"] = sorted(
        path.relative_to(root).as_posix() for path in seen & expected
    )
    for path in expected - seen:
        verdict.gaps.add(f"{name} {path.relative_to(root).as_posix()}")


# ENG-004: bootstrap the direct CLI once per job, before the workers
# have different report settings. Never use the catalog to find its reader.
ENG_ENTRY = bootstrap.ENG_ENTRY


def worker_environment() -> dict[str, str]:
    env = {**os.environ, "PYTEST_ADDOPTS": ""}
    for name in (
        "CI_TLC_REPORT",
        "CI_ENG_LOG",
        "CI_PYTEST_REPORT",
        "CI_PYTEST_TICKET",
        "CI_PYTEST_WORK",
        "CI_PYTEST_PYTHON",
        "PYTEST_CURRENT_TEST",
    ):
        env.pop(name, None)
    return env


def build_eng(root: Path, work: Path, verdict: Verdict | None = None) -> Path:
    def completed(code: int) -> None:
        if verdict is not None:
            verdict.exit("eng build", code)

    entry, _ = bootstrap.build(root, work, worker_environment(), on_success=completed)
    return entry


def worker_eng(log: Path) -> Path:
    """Observe the prepared tool before use. No selection means no launch."""
    expected = (log.parent / "eng.ready").read_text(encoding="utf-8")
    entry = log.parent / ENG_ENTRY
    observed = build_info(entry)
    with log.open("x", encoding="utf-8") as stream:
        print(observed, file=stream)
    if observed != expected:
        raise ValueError("Selected CLI path or payload changed before use.")
    return entry


def observe_declarations(root: Path, verdict: Verdict) -> None:
    """Seal both declaration sets independently of the trace that arrives."""
    owners, files = acceptance.inventory(root)
    with verdict.checking("requirement declarations"):
        sources = {}
        verdict.routes = acceptance.check_declarations(
            root, owners, files, sources, observe=True
        )
        verdict.bases = sources
    with verdict.checking("decision declarations"):
        records = adr_index.declarations(root, owners, files, observe=True)
        verdict.decisions = [r for r in records if r["status"] == "Accepted"]


def verify_trace(
    root: Path, work: Path, selected: str | None, verdict: Verdict
) -> None:
    """Consume the job selection before testing. Never rebuild or retry."""
    if selected is None:
        raise ValueError("No job tool for trace verification.")
    entry = work / ENG_ENTRY
    observed = build_info(entry)
    verdict.inputs["eng build trace"] = eng_payload(observed)
    print(observed, flush=True)
    if observed != selected:
        raise ValueError("Selected CLI changed before trace verification.")
    result = subprocess.run(
        ["dotnet", entry, "verify", "trace"],
        cwd=root,
        env=worker_environment(),
        stdout=subprocess.PIPE,
    )
    verdict.exit("trace", result.returncode)
    if result.returncode:
        print(result.stdout.decode("utf-8", errors="replace"), flush=True)
    verdict.trace = trace_evidence(
        result.returncode,
        result.stdout,
        verdict.routes,
        verdict.decisions,
        verdict.bases,
    )
    # The trace is authoritative. Preserve the earlier order for report consumers.
    qualified = {
        (d["owner"], d["id"]): d
        for row in verdict.trace["requirements"]
        if (d := row["declaration"])
    }
    verdict.routes = [qualified[r["owner"], r["id"]] for r in verdict.routes]


def discovery_inputs(root: Path) -> dict:
    """Capture the full Git selection independently of the plan reply."""

    def names(pattern: str) -> list[str]:
        return sorted(p.relative_to(root).as_posix() for p in sources(root, pattern))

    return {
        "dotnetProjects": names(":(glob,icase)**/tests/**/*.csproj"),
        "dotnetSources": names(":(glob,icase)**/tests/**/*.cs"),
        "configurations": names(":(glob)**/verification/*.cfg"),
        "pytestManifests": names(":(glob)**/tests/pyproject.toml"),
        "pytestModules": sorted(
            set(names(":(glob)**/tests/**/test_*.py"))
            | set(names(":(glob)**/tests/**/*_test.py"))
        ),
        "nodeWorkspace": (root / "pnpm-workspace.yaml").is_file(),
        "nodeTests": sorted(
            p.relative_to(root).as_posix() for p in node.test_files(root)
        ),
    }


def verify_plan(
    root: Path,
    work: Path,
    selected: str | None,
    verdict: Verdict,
    request: dict[str, str],
    paths: dict[str, str],
) -> None:
    if selected is None:
        raise ValueError("No job tool for planning.")
    inputs = discovery_inputs(root)
    entry = work / ENG_ENTRY
    observed = build_info(entry)
    verdict.inputs["eng build plan"] = eng_payload(observed)
    print(observed, flush=True)
    if observed != selected:
        raise ValueError("Selected CLI changed before planning.")
    result = subprocess.run(
        [
            "dotnet",
            entry,
            "plan",
            "--base",
            request["base"],
            "--head",
            request["head"],
            "--candidate",
            request["candidate"],
            "--attempt",
            request["attempt"],
        ],
        cwd=root,
        env=worker_environment(),
        stdout=subprocess.PIPE,
    )
    verdict.exit("plan", result.returncode)
    if result.returncode:
        print(result.stdout.decode("utf-8", errors="replace"), flush=True)
        raise ValueError("Plan process failed.")
    verdict.plan = admit(result.stdout, request, verdict.trace, paths, inputs)


def prepare_eng(root: Path, work: Path, verdict: Verdict) -> str | None:
    selected = None
    with verdict.checking("eng build"):
        entry = build_eng(root, work, verdict)
        record = build_info(entry)
        verdict.inputs["eng build"] = eng_payload(record)
        print(record, flush=True)
        with (work / "eng.ready").open("x", encoding="utf-8") as stream:
            stream.write(record)
        selected = record

    return selected


def check_python(root: Path, work: Path, verdict: Verdict) -> None:
    python_workers(root, work, verdict, prepare_eng(root, work, verdict))


def python_workers(
    root: Path,
    work: Path,
    verdict: Verdict,
    selected: str | None,
    request: dict[str, str] | None = None,
) -> None:
    # A failed build must not suppress tests that don't need the CLI.
    with verdict.checking("pytest selection"):
        tool = (work / ENG_ENTRY, selected) if selected is not None else None
        pytest_suites(root, work, verdict, tool, request)
    for suite in ("repository", "models"):
        with verdict.checking(f"eng build {suite}"):
            log = work / f"eng-{suite}.log"
            observed = log.read_text(encoding="utf-8").removesuffix("\n")
            print(observed, flush=True)
            verdict.inputs[f"eng build {suite}"] = eng_payload(observed)
            if observed != selected:
                raise ValueError("Worker did not use the selected CLI build.")


def pytest_suites(
    root: Path,
    work: Path,
    verdict: Verdict,
    tool: tuple[Path, str] | None,
    request: dict[str, str] | None = None,
) -> None:
    configs = sources(root, ":(glob)**/verification/*.cfg")
    plan = pytest_plan(root)
    verdict.expansion.python = {
        "" if project == root else project.relative_to(root).as_posix(): sorted(
            p.relative_to(root).as_posix() for p in modules
        )
        for project, modules in plan.items()
    }
    used: set[Path] = set()
    subject = request or {"candidate": "local", "attempt": "local-" + uuid.uuid4().hex}
    for index, (project, modules) in enumerate(plan.items()):
        label = "" if project == root else project.relative_to(root).as_posix()
        selection = f"pytest selection {label}".rstrip()
        with verdict.checking(selection):
            directory = work / f"python-{index}"
            directory.mkdir()
            pytest_project(
                root,
                project,
                directory,
                verdict,
                label,
                modules,
                set(plan),
                tool,
                subject,
                configs,
                used,
            )
    check_inputs(root, verdict, "TLC configuration", configs, used)


def pytest_project(
    checkout: Path,
    root: Path,
    work: Path,
    verdict: Verdict,
    label: str,
    modules: set[Path],
    roots: set[Path],
    tool: tuple[Path, str] | None,
    request: dict[str, str],
    configs: set[Path],
    used: set[Path],
) -> None:
    # Collect once without a marker filter. Neither worker defines its own scope.
    env = worker_environment()
    invocation = uuid.uuid4().hex
    if label:
        if not (root / "uv.lock").is_file():
            raise ValueError(f"Missing test lockfile: {label}/uv.lock")
        command = ["uv", "run", "--locked", "--project", ".", "python"]
        env.pop("VIRTUAL_ENV", None)
        env["UV_PROJECT_ENVIRONMENT"] = str(work / "venv")
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    else:
        command = [sys.executable]
    command.extend(["-m", "pytest", "-p", "repo.tests.ci_pytest", "-q"])
    selection = work / "selection.json"
    check = f"pytest selection {label}".rstrip()
    collection = subprocess.run(
        [*command, "--collect-only"],
        cwd=root,
        env={
            **env,
            "CI_PYTEST_REPORT": str(selection),
            "CI_PYTEST_TICKET": invocation + (":isolated" if label else ":shared"),
        },
    )
    verdict.exit(check, collection.returncode)
    if collection.returncode:
        verdict.gaps.add(check)
    discovery = pytest_execution.document(selection.read_bytes())
    runtime = discovery.get("runtime")
    if (
        not isinstance(runtime, dict)
        or not isinstance(runtime.get("python"), str)
        or discovery.get("invocation") != invocation
        or not all(
            isinstance(discovery.get(k), list) for k in ("cases", "modules", "gaps")
        )
        or not all(
            isinstance(value, str)
            for key in ("modules", "gaps")
            for value in discovery[key]
        )
    ):
        raise ValueError("Invalid pytest discovery.")
    verdict.tools[check] = runtime["python"]
    print(f"{check}: {runtime['python']}", flush=True)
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
    if any(
        type(discovery.get(key)) is not int or discovery[key] != 0
        for key in ("finish", "returned")
    ):
        raise ValueError("Incomplete pytest discovery.")
    project = label or "."
    assignments = pytest_execution.select(verdict, project, discovery["cases"])
    execution = f"pytest execution {label}".rstrip()
    order: dict = {
        "checkout": str(checkout),
        "project": project,
        "attempt": request["attempt"],
        "candidate": request["candidate"],
        "invocation": invocation,
        "runtime": runtime,
        "assignments": assignments,
    }
    record: dict = {"order": order, "admitted": False}
    verdict.pytest_executions[project] = record
    ready = False
    if tool:
        entry, selected = tool
        with verdict.checking(f"eng build {execution}"):
            observed = build_info(entry)
            verdict.inputs[f"eng build {execution}"] = eng_payload(observed)
            if observed != selected:
                raise ValueError("Selected CLI path or payload changed before use.")
            order.update(tool=str(entry), assemblyHash=bootstrap.digest(entry))
            ready = True
    if ready and all(assignments.values()):
        with verdict.checking(execution):
            process = pytest_execution.start(root, work, order, env)
            if process is None:
                ready = False
            else:
                try:
                    with process:
                        answer, _ = process.communicate(json.dumps(order).encode())
                finally:
                    if process.returncode is not None:
                        verdict.exit(execution, process.returncode)
                        record["exit"] = process.returncode
                pytest_execution.receive(verdict, work, record, answer)
    else:
        ready = False

    if not record["admitted"]:
        verdict.gaps.add(execution)
    if not ready:
        pytest_execution.diagnose(verdict, work, order, command, env)
    pytest_execution.observations(verdict, work, record, configs, used)


def build_info(assembly: Path) -> str:
    lines = [f"Running dotnet {assembly}"]
    if not assembly.is_file():
        raise FileNotFoundError(assembly)
    for path in sorted(assembly.parent.rglob("*")):
        if path.is_file() and path.suffix in {".dll", ".json", ".so", ".dylib"}:
            digest = bootstrap.digest(path)
            lines.append(f"{digest}  {path.relative_to(assembly.parent).as_posix()}")
    return "\n".join(lines)


def eng_payload(build: str) -> list[str]:
    lines = build.splitlines()
    if not lines or not lines[0].startswith("Running dotnet "):
        raise ValueError("Missing CLI build details.")
    seen = set()
    for row in lines[1:]:
        digest, _, name = row.partition("  ")
        if (
            not name
            or name in seen
            or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)
        ):
            raise ValueError("Invalid CLI payload record.")
        seen.add(name)
    if "eng.dll" not in seen:
        raise ValueError("Missing CLI assembly digest.")
    return lines[1:]


ENG_TESTS = "scopes/eng/tests/Eng.Tests/Eng.Tests.csproj"


def native(root: Path, work: Path, verdict: Verdict) -> None:
    # Test roots may also contain helpers. MSBuild decides which outputs
    # are test applications. Ownership is checked separately by eng.
    projects = {
        path.relative_to(root).as_posix()
        for path in sources(root, ":(glob,icase)**/tests/**/*.csproj")
    }
    required = sources(root, ":(glob,icase)**/tests/**/*.cs")
    compiled: set[Path] = set()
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
            verdict.expansion.frameworks[project] = frameworks.copy()
            for number, framework in enumerate(frameworks):
                target = f"{name} [{framework}]"
                with verdict.checking(target):
                    output = directory / str(number)
                    output.mkdir()
                    inputs: set[Path] = set()
                    suite = native_build(root, build, output, framework, inputs)
                    verdict.expansion.builds[target] = (
                        "helper" if suite is None else "tests"
                    )
                    compiled.update(inputs)
                    if suite is not None:
                        verdict.inputs[target] = sorted(
                            p.relative_to(root).as_posix() for p in inputs & required
                        )
                        native_suite(root, output, verdict, target, *suite)
                    elif project == ENG_TESTS:
                        verdict.gaps.add(target)
                    else:
                        print(f"Build only: {target}", flush=True)
    check_inputs(root, verdict, "C# test input", required, compiled)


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
    root: Path, build: list[str], work: Path, framework: str, compiled: set[Path]
) -> tuple[Path, bool] | None:
    report = work / "build.json"
    flags = ("IsTestProject", "IsTestingPlatformApplication", "UsingMSTestSdk")
    subprocess.run(
        [
            *build,
            "-target:Build",
            f"-p:TargetFramework={framework}",
            "-getProperty:TargetPath,TargetFramework," + ",".join(flags),
            "-getItem:PackageReference,Compile",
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
    items = result.get("Items")
    files = items.get("Compile") if isinstance(items, dict) else None
    if not isinstance(files, list) or not all(
        isinstance(file, dict)
        and isinstance(file.get("FullPath"), str)
        and Path(file["FullPath"]).is_absolute()
        for file in files
    ):
        raise ValueError("Missing MSBuild compile inputs.")
    compiled.update(Path(file["FullPath"]) for file in files)
    if "true" not in values:
        return None
    assembly = Path(props["TargetPath"]).resolve()
    if not assembly.is_relative_to(work.parent.resolve()) or not assembly.is_file():
        raise ValueError(f"Missing test executable for {framework}.")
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
    locate = any(
        route.get("test", "").endswith(".cs")
        and route["test"] in verdict.inputs.get(name, [])
        for route in verdict.routes
    )

    def select(cases: list[str]) -> None:
        verdict.select(name, cases)

    discovery = None
    if xunit:
        expected, code = vstest(root, work, assembly, locate=locate, select=select)
        key = "testName"
    else:
        discovery, code = mtp(root, work, assembly, select=select)
        expected = [case["uid"] for case in discovery.cases]
        verdict.display_names[name] = {
            case["uid"]: case["displayName"]
            for case in discovery.cases
            if isinstance(case.get("displayName"), str)
        }
        key = "testId"
    verdict.exit(name, code)
    if name not in verdict.selections:
        verdict.gaps.add(name + " selection")
    results = ElementTree.parse(work / "tests.trx").iterfind(
        "./{*}Results/{*}UnitTestResult"
    )
    verdict.coverage(
        name,
        expected,
        ((case.get(key, ""), case.get("outcome", "").lower()) for case in results),
    )

    if locate:
        with verdict.checking(name + " source locations"):
            verdict.native_locations[name] = (
                native_locations.vstest(
                    root, work / "discovery.log", assembly, expected
                )
                if discovery is None
                else native_locations.mtp(root, discovery, expected)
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


def vstest(
    root: Path,
    work: Path,
    assembly: Path,
    *,
    locate: bool = False,
    select: Callable[[list[str]], None],
) -> tuple[list[str], int]:
    command = ["dotnet", "vstest", assembly]
    selection = work / "names.txt"
    subprocess.run(
        [
            *command,
            "--ListFullyQualifiedTests",
            f"--ListTestsTargetPath:{selection}",
            *([f"--Diag:{work / 'discovery.log'}"] if locate else []),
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
    select(expected)
    for case in expected:
        print("Native test", case)
    tests = subprocess.run(
        [*command, "--Logger:trx;LogFileName=tests.trx", f"--ResultsDirectory:{work}"],
        cwd=root,
    )
    return expected, tests.returncode


def mtp(
    root: Path, work: Path, assembly: Path, *, select: Callable[[list[str]], None]
) -> tuple[native_locations.MtpDiscovery, int]:
    command = ["dotnet", assembly]
    discovery = native_locations.discover_mtp(
        subprocess.check_output([*command, "--list-tests", "json"], cwd=root)
    )
    select([case["uid"] for case in discovery.cases])
    for case in discovery.cases:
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
    return discovery, tests.returncode


def node_suites(
    root: Path,
    work: Path,
    verdict: Verdict,
    *,
    request: dict[str, str],
    tool: tuple[Path, str] | None,
) -> None:
    """Keep package builds and pack/unpack hooks away from the user's checkout."""
    with node_execution.prerequisites(verdict):
        revision = request["candidate"]
        check_checkout(root, revision)
        verdict.node_versions = node.versions(root)
        for index, version in enumerate(verdict.node_versions):
            with node_execution.prerequisites(verdict, version):
                env = node.environment(root, version)
                directory = work / str(index)
                checkout = directory / ("checkout-" + uuid.uuid4().hex)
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
                try:
                    node.verify(
                        checkout,
                        directory / "reports",
                        verdict,
                        version,
                        env,
                        tool=tool,
                        request=request,
                    )
                finally:
                    check_checkout(checkout, revision)
        check_checkout(root, revision)
    with verdict.checking("node coverage"):
        node_execution.close(verdict, request, tool)


def check_report(root: Path, report: Path | None) -> None:
    if report is not None and (
        report.resolve().is_relative_to(root.resolve())
        or report.exists()
        or report.is_symlink()
    ):
        raise ValueError("Use a fresh report path outside the checkout.")


def check_node(root: Path, report: Path | None = None) -> int:
    """Standalone committed-workspace consumer, not a whole-attempt verdict."""
    check_report(root, report)
    revision = git(root, "rev-parse", "HEAD").decode().strip()
    check_checkout(root, revision)
    request = {"candidate": revision, "attempt": "local-" + uuid.uuid4().hex}
    verdict = Verdict()
    with TemporaryDirectory() as directory:
        work = Path(directory)
        selected = None
        if node.required(root):
            with verdict.checking("pnpm selection"):
                (verdict.tools["pnpm"],) = node.versions(root, "pnpm")
            selected = prepare_eng(root, work, verdict)
        tool = (work / ENG_ENTRY, selected) if selected else None
        node_suites(root, work / "node", verdict, request=request, tool=tool)
    if report is not None:
        print(f"Evidence: {verdict.save(report, request)}")
    return verdict.finish()


def check(
    root: Path,
    base: str,
    head: str,
    candidate: str,
    attempt: str,
    report: Path | None = None,
) -> int:
    if not attempt.strip():
        raise ValueError("Missing run and attempt reference.")
    print(
        f"Attempt {attempt}\nBase {base}\nHead {head}\nCandidate {candidate}",
        flush=True,
    )
    check_report(root, report)
    check_checkout(root, candidate)
    verdict = Verdict()
    request = {"base": base, "head": head, "candidate": candidate, "attempt": attempt}
    with TemporaryDirectory() as directory:
        work = Path(directory)
        with verdict.checking("tools"):
            inventory = subprocess.check_output(
                ["mise", "ls", "--project", "--json"], cwd=root
            )
            for name, entries in report_object(inventory, "mise").items():
                if (
                    not isinstance(entries, list)
                    or not entries
                    or not all(
                        isinstance(entry, dict)
                        and isinstance(entry.get("version"), str)
                        for entry in entries
                    )
                ):
                    raise ValueError(f"Invalid tool identity: {name}")
                verdict.tools[name] = ", ".join(entry["version"] for entry in entries)
            for option in ("--version", "--list-runtimes"):
                output = subprocess.check_output(
                    ["dotnet", option], cwd=root, text=True
                )
                verdict.tools["dotnet " + option] = "\n".join(
                    line.partition(" [")[0] for line in output.splitlines()
                )
            print(json.dumps(verdict.tools), flush=True)
        with verdict.checking("requirements"):
            observe_declarations(root, verdict)
        with verdict.checking("message scope"):
            commits, full = incoming(root, base, head)
            if not full:
                print("Full history is required for message coverage.", flush=True)
                verdict.gaps.add("message scope")
            verdict.expansion.commits = commits.copy()
        paths = {}
        with verdict.checking("review scope"):
            changes = review_scope(root, base, candidate, inventory=paths)
            verdict.inputs.update(changes)
            print("Inputs for independent review:", json.dumps(changes), flush=True)
        selected = prepare_eng(root, work, verdict)
        with verdict.checking("trace"):
            verify_trace(root, work, selected, verdict)
        with verdict.checking("plan"):
            verify_plan(root, work, selected, verdict, request, paths)
        with verdict.checking("files"):
            verdict.exit(
                "files", subprocess.run(["hk", "check", "--all"], cwd=root).returncode
            )
        with verdict.checking("messages"):
            messages(root, work / "message", verdict.expansion.commits.copy(), verdict)
        python_workers(root, work, verdict, selected, request)
        with verdict.checking("native"):
            native(root, work / "native", verdict)
        with verdict.checking("node workspace"):
            if node.required(root):
                tool = (work / ENG_ENTRY, selected) if selected is not None else None
                node_suites(root, work / "node", verdict, request=request, tool=tool)
        with verdict.checking("plan coverage"):
            reconcile(verdict)
        with verdict.checking("requirement evidence"):
            verdict.bind()
        with verdict.checking("final checkout"):
            check_checkout(root, candidate)
    result = verdict.save(report, request)
    print(f"Evidence: {result}")
    return verdict.finish()
