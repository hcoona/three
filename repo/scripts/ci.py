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
    assessment,
    bootstrap,
    dotnet_execution,
    dotnet_setup,
    node,
    node_execution,
    pytest_execution,
)
from .selection import Expansion, admit
from .trace_report import trace_evidence


@dataclass
class Verdict:
    """Native observations and negative facts. Only eng assesses a full job."""

    ledger: assessment.Ledger = field(default_factory=assessment.Ledger, repr=False)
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
    dotnet_setup: dict[str, dict] = field(default_factory=dict)
    dotnet_executions: dict[str, dict] = field(default_factory=dict)
    node_versions: list[str] = field(default_factory=list)
    node_setup: dict[str, dict] = field(default_factory=dict)
    node_executions: dict[str, dict] = field(default_factory=dict)
    node_diagnostics: dict[str, dict] = field(default_factory=dict)
    node_titles: dict[str, dict[str, str]] = field(default_factory=dict)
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
                # A prerequisite failed. Only the actual launch site can
                # attribute an exit to the requested check.
                self.failures.add(f"{name} prerequisite exited {error.returncode}")

    def exit(self, name: str, code: int) -> None:
        self.ledger.process(name, code)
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
        self.ledger.selections.setdefault(
            name, assessment.digest(assessment.encode(items))
        )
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
        self.ledger.outcomes.setdefault(
            name, assessment.digest(assessment.encode(self.outcomes[name]))
        )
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
            self.ledger.subtests.setdefault(
                name, assessment.digest(assessment.encode(self.subtests[name]))
            )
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
            for version in self.node_versions:
                # A member or a subdirectory of its suite may itself be named tests.
                owners = [
                    member
                    for member in self.expansion.members.get(version, [])
                    if file.startswith(member + "/tests/")
                ]
                if len(owners) != 1:
                    self.gaps.add(f"{missing} [{version}]")
                    continue
                package = owners[0]
                test = file.removeprefix(package + "/tests/")
                suite = f"node {version} {package} test"
                if name == "test:delivery":
                    suite += ":delivery"
                    record = self.node_executions.get(suite, {})
                    if (
                        self.exits.get(suite) == 0
                        and record.get("admitted") is True
                        and record.get("order", {}).get("deliveryFile")
                        == "tests/" + test
                        and self.inputs.get(suite) == [file]
                    ):
                        checks[suite] = []
                else:
                    matches = [
                        case
                        for case in self.selections.get(suite, [])
                        if case.partition("::")[0] == test
                        and self.node_titles.get(suite, {}).get(case) == name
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
                # Only VSTest uses a display row as its key, verified at
                # discovery. An MTP UID and its label need not name the method.
                observed = self.native_locations.get(suite, {})
                matches = [
                    item
                    for item in items
                    if item in self.outcomes.get(suite, {})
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
                # Keep every journal row but credit a given witness only once.
                for suite, item in dict.fromkeys(self.model_cases.get(config, [])):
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
        self.ledger.seal("requirements", self.requirements)

    def observations(self, request: dict[str, str]) -> dict:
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
            or self.node_titles
        ):
            result.update(
                nodeSetup=self.node_setup,
                nodeExecutions=self.node_executions,
                nodeDiagnostics=self.node_diagnostics,
                nodeTitles=self.node_titles,
            )
        if self.pytest_executions:
            result["pytestExecutions"] = self.pytest_executions
        if self.dotnet_setup or self.dotnet_executions:
            result.update(
                dotnetSetup=self.dotnet_setup, dotnetExecutions=self.dotnet_executions
            )
        if self.native_locations:
            result["nativeLocations"] = self.native_locations
        if self.bases:
            result["basisLinks"] = self.bases
        if self.decisions is not None:
            result["decisionDeclarations"] = self.decisions
        if self.trace is not None:
            result["trace"] = self.trace
        return result

    def save(
        self,
        path: Path | None,
        request: dict[str, str],
        *,
        publication: bytes | None = None,
    ) -> Path:
        """Use the exact frozen job bytes, or export a standalone observation."""
        data = (
            publication
            if publication is not None
            else assessment.encode(self.observations(request)) + b"\n"
        )
        with (
            path.open("xb")
            if path is not None
            else NamedTemporaryFile(
                "wb", prefix="ci-evidence-", suffix=".json", delete=False
            )
        ) as stream:
            stream.write(data)
            result = Path(stream.name)
        if publication is None and (result.is_symlink() or result.read_bytes() != data):
            raise ValueError("Changed evidence publication.")
        return result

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
            or file.parent.parts[-2:] == (".apm", "hooks")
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
                "apm.lock.yaml",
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


def pytest_plan(
    root: Path, *, unresolved: set[Path] | None = None
) -> dict[Path, set[Path]]:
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
            try:
                with path.open("rb") as stream:
                    data = tomllib.load(stream)
            except OSError, ValueError, RecursionError:
                if unresolved is None:
                    raise
                # Keep its modules visible, but never lend them to the
                # enclosing project or launch an unknown environment.
                unresolved.add(path.parent)
                plan[path.parent] = set()
                continue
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
        "CI_PYTEST_UNRESOLVED",
        "PYTEST_CURRENT_TEST",
    ):
        env.pop(name, None)
    return env


def build_eng(root: Path, work: Path, verdict: Verdict | None = None) -> Path:
    def completed(code: int) -> None:
        if verdict is not None:
            verdict.exit("eng build", code)

    try:
        entry, _ = bootstrap.build(
            root, work, worker_environment(), on_success=completed
        )
    except subprocess.CalledProcessError as error:
        if verdict is None:
            # Standalone builders receive the original native failure.
            raise
        completed(error.returncode)
        raise ValueError(f"eng build exited {error.returncode}.") from error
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
    verdict.ledger.seal("trace", verdict.trace)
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
    for key in ("plan", "impact"):
        verdict.ledger.seal(key, verdict.plan[key])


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
    during_wait: Callable[[], None] | None = None,
) -> None:
    # A failed build must not suppress tests that don't need the CLI.
    with verdict.checking("pytest selection"):
        tool = (work / ENG_ENTRY, selected) if selected is not None else None
        pytest_suites(root, work, verdict, tool, request, during_wait)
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
    during_wait: Callable[[], None] | None = None,
) -> None:
    configs = sources(root, ":(glob)**/verification/*.cfg")
    unresolved: set[Path] = set()
    plan = pytest_plan(root, unresolved=unresolved)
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
        if project in unresolved:
            verdict.gaps.add(f"{selection}/pyproject.toml")
            continue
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
                unresolved,
                tool,
                subject,
                configs,
                used,
                None if label else during_wait,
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
    unresolved: set[Path],
    tool: tuple[Path, str] | None,
    request: dict[str, str],
    configs: set[Path],
    used: set[Path],
    during_wait: Callable[[], None] | None = None,
) -> None:
    # Collect once without a marker filter. Neither worker defines its own scope.
    env = worker_environment()
    blocked = sorted(str(p) for p in unresolved if root in p.parents)
    if blocked:
        # Only disjoint, unresolved projects. Keep the ordinary overlap
        # check for every recognized project, including valid isolated ones.
        env["CI_PYTEST_UNRESOLVED"] = json.dumps(blocked)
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
    # Bind the native discovery before launch, not a copy of the Git plan.
    verdict.inputs[check] = discovery["modules"].copy()
    verdict.ledger.inputs.setdefault(
        check, assessment.digest(assessment.encode(verdict.inputs[check]))
    )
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
                        answer = pytest_execution.exchange(
                            process, json.dumps(order).encode(), during_wait
                        )
                finally:
                    if process.returncode is not None:
                        verdict.exit(execution, process.returncode)
                        record["exit"] = process.returncode
                pytest_execution.receive(verdict, work, record, answer)
                executed = {
                    file
                    for row in record["workers"]
                    for file in row["session"]["modules"]
                }
                if sorted(executed) != verdict.inputs[check]:
                    verdict.gaps.add(check + " modules")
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


def native(
    root: Path,
    work: Path,
    verdict: Verdict,
    tool: dotnet_execution.Tool | None = None,
    request: dict[str, str] | None = None,
) -> None:
    # Git defines the input inventory, MSBuild supplies the per-target expansion.
    projects = {
        path.relative_to(root).as_posix()
        for path in sources(root, ":(glob,icase)**/tests/**/*.csproj")
    }
    required = sources(root, ":(glob,icase)**/tests/**/*.cs")
    compiled: set[Path] = set()
    if ENG_TESTS not in projects:
        verdict.gaps.add(f"native {ENG_TESTS}")
    subject = request or {
        "candidate": "worktree",
        "attempt": "local-" + uuid.uuid4().hex,
    }
    if projects:
        host = dotnet_setup.program(root, verdict)
        for path in sorted(projects):
            name = f"native {path}"
            with verdict.checking(name):
                project = dotnet_setup.prepare(root, work, verdict, path, host, subject)
                frameworks = project.restore()
                seen = set()
                for number, framework in enumerate(frameworks):
                    target = f"{name} [{framework}]"
                    with verdict.checking(target):
                        output = project.directory / str(number)
                        build, inputs = project.build(
                            target, output, framework, required
                        )
                        compiled.update(inputs)
                        if build["kind"] == "helper":
                            if path == ENG_TESTS:
                                verdict.gaps.add(target)
                            else:
                                print(f"Build only: {target}", flush=True)
                            continue
                        assembly = Path(build["assembly"])
                        if assembly in seen:
                            raise ValueError(
                                "Shared executable path across test frameworks."
                            )
                        seen.add(assembly)
                        native_suite(
                            root,
                            output,
                            verdict,
                            target,
                            assembly,
                            build["runner"] == "vstest",
                            project.record,
                            build,
                            tool,
                        )
    check_inputs(root, verdict, "C# test input", required, compiled)
    dotnet_execution.close(verdict, root, subject, tool, projects)


def native_suite(
    root: Path,
    work: Path,
    verdict: Verdict,
    name: str,
    assembly: Path,
    xunit: bool,
    setup: dict,
    target: dict,
    tool: dotnet_execution.Tool | None,
) -> None:
    print(build_info(assembly), flush=True)
    locate = any(
        route.get("test", "").endswith(".cs")
        and route["test"] in verdict.inputs.get(name, [])
        for route in verdict.routes
    )
    cases = dotnet_setup.discover(
        root,
        work,
        verdict,
        name,
        assembly,
        xunit,
        target,
        setup["host"]["path"],
        locate,
    )
    dotnet_execution.dispatch(
        verdict,
        name,
        work,
        dotnet_execution.order_for(setup, target, cases),
        tool if dotnet_setup.unique_cases(cases) else None,
    )


def check_dotnet(root: Path, report: Path | None = None) -> int:
    """Verify the working tree, including uncommitted test inputs."""
    check_report(root, report)
    request = {"candidate": "worktree", "attempt": "local-" + uuid.uuid4().hex}
    verdict = Verdict()
    with TemporaryDirectory() as directory:
        work = Path(directory)
        selected = prepare_eng(root, work, verdict)
        tool = (work / ENG_ENTRY, selected) if selected else None
        with verdict.checking("native"):
            native(root, work / "native", verdict, tool, request)
    if report is not None:
        print(f"Evidence: {verdict.save(report, request)}")
    return verdict.finish()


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


def collect_suites(
    root: Path,
    work: Path,
    verdict: Verdict,
    selected: str | None,
    request: dict[str, str],
) -> None:
    """PLATFORM-013: one caller records all stages, even without a shared launch."""
    pending = True

    def collect_native() -> None:
        nonlocal pending
        if not pending:
            raise ValueError("Repeated native dispatch.")
        pending = False
        tool = (work / ENG_ENTRY, selected) if selected is not None else None
        with verdict.checking("native"):
            native(root, work / "native", verdict, tool, request)
        verdict.ledger.checkpoint(verdict, "dotnet")
        with verdict.checking("node workspace"):
            if node.required(root):
                node_suites(root, work / "node", verdict, request=request, tool=tool)
        verdict.ledger.checkpoint(verdict, "node")

    # Timing hint only. node.required must still check for loose tests.
    overlap = (root / "pnpm-workspace.yaml").is_file()
    python_workers(
        root, work, verdict, selected, request, collect_native if overlap else None
    )
    verdict.ledger.checkpoint(verdict, "python")
    if pending:
        collect_native()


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
            verdict.ledger.history(commits, full)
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
        verdict.ledger.checkpoint(verdict, "scope")
        with verdict.checking("files"):
            verdict.exit(
                "files", subprocess.run(["hk", "check", "--all"], cwd=root).returncode
            )
        with verdict.checking("messages"):
            messages(root, work / "message", verdict.expansion.commits.copy(), verdict)
        collect_suites(root, work, verdict, selected, request)
        with verdict.checking("requirement evidence"):
            verdict.bind()
        with verdict.checking("final checkout"):
            check_checkout(root, candidate)
        verdict.ledger.checkpoint(verdict, "links")
        return assessment.publish(root, work, verdict, selected, request, report)
