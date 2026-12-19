"""Verify one PR merge on a fresh runner. Never read another attempt's reports."""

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
from tempfile import NamedTemporaryFile, TemporaryDirectory
from xml.etree import ElementTree

from . import acceptance, adr_index, bootstrap, native_locations, node, trace_input


@dataclass
class Verdict:
    failures: set[str] = field(default_factory=set)
    gaps: set[str] = field(default_factory=set)
    selections: dict[str, list[str]] = field(default_factory=dict)
    outcomes: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    subtests: dict[str, dict[str, Counter[str]]] = field(default_factory=dict)
    exits: dict[str, int] = field(default_factory=dict)
    inputs: dict[str, list[str]] = field(default_factory=dict)
    tools: dict[str, str] = field(default_factory=dict)
    routes: list[dict[str, str]] = field(default_factory=list)
    requirements: list[dict] = field(default_factory=list)
    decisions: list[dict[str, str]] | None = None
    bases: dict[str, list[str]] = field(default_factory=dict)
    trace: dict | None = None
    model_cases: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    node_versions: list[str] = field(default_factory=list)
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
                self.failures.add(name)
                self.exits[name] = error.returncode

    def exit(self, name: str, code: int) -> None:
        self.exits[name] = code
        print(f"{name} exited {code}", flush=True)
        if code:
            self.failures.add(name)
        if code < 0:
            self.gaps.add(name)

    def coverage(
        self, name: str, expected: list[str], observations: Iterable[tuple[str, str]]
    ) -> None:
        """CIProtocol.Summary for reports generated inside this attempt."""
        self.selections[name] = expected
        wanted = set(expected)
        if not wanted or len(wanted) != len(expected) or "" in wanted:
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
    root: Path, base: str, candidate: str | None = None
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
    for name in ("CI_TLC_REPORT", "CI_ENG_LOG", "CI_PYTEST_REPORT"):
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
        verdict.routes = acceptance.check_declarations(root, owners, files, sources)
        verdict.bases = sources
    with verdict.checking("decision declarations"):
        records = adr_index.declarations(root, owners, files, observe=True)
        verdict.decisions = [r for r in records if r["status"] == "Accepted"]


def require_rows(
    expected: list[dict[str, str]], rows: list[dict], label: str
) -> dict[tuple[str, str], dict]:
    wanted = {(r["owner"], r["id"]): r for r in expected}
    if len(wanted) != len(expected):
        raise ValueError(f"Ambiguous expected {label} declarations.")
    seen = {}
    for row in rows:
        match row:
            case {"declaration": {"owner": str(owner), "id": str(key)} as declaration}:
                pair = (owner, key)
            case _:
                raise ValueError(f"Malformed {label} observation.")
        if pair in seen or wanted.get(pair) != declaration:
            raise ValueError(f"Different or repeated {label}: {owner} {key}.")
        seen[pair] = row
    if missing := wanted.keys() - seen.keys():
        raise ValueError(f"Missing {label}: {sorted(missing)}.")
    return seen


def trace_observations(
    observations: dict, owners: set[str], guides: list[dict]
) -> dict:
    """Compare the projection to the same request's raw eng observations."""
    match observations:
        case {"scopes": list(scopes), "files": dict(files)}:
            pass
        case _:
            raise ValueError("Missing verified trace observations.")
    expected = {}
    for scope in scopes:
        match scope:
            case {
                "owner": {"root": str(root), "kind": str(kind)} as owner,
                "assetRoot": str(base),
            } if root in owners and root not in expected:
                # These are wire-shape checks, not a second owner resolver.
                if (
                    (kind == "repository") != (root == ".")
                    or kind
                    not in {"repository", "component", "group", "joint-contract"}
                    or (
                        kind == "component"
                        and not all(
                            isinstance(owner.get(key), str) and owner[key].strip()
                            for key in ("id", "primaryProject")
                        )
                    )
                    or (
                        kind == "joint-contract"
                        and not isinstance(owner.get("participants"), list)
                    )
                    or base != acceptance.assets(Path(root)).as_posix()
                ):
                    raise ValueError(f"Malformed verified owner: {root}.")
                guide = {"owner": owner, "index": f"{base}/docs/README.md"}
                if root != ".":
                    parent = scope.get("parentRoot")
                    if (
                        not isinstance(parent, str)
                        or parent == root
                        or parent not in owners
                    ):
                        raise ValueError(f"Missing verified parent for {root}.")
                    guide["parentRoot"] = parent
                if files.get(guide["index"]) != root:
                    raise ValueError(f"Missing verified document index for {root}.")
                expected[root] = guide
            case _:
                raise ValueError("Invalid trace scope observation.")
    if owners != expected.keys():
        raise ValueError("Missing verified trace scopes.")
    for guide in guides:
        match guide:
            case {"owner": {"root": str(root)}} if guide == expected.pop(root, None):
                continue
        raise ValueError("Different or repeated trace guide.")
    if expected:
        raise ValueError("Missing trace guides.")
    if any(
        not isinstance(value, str) or value not in owners for value in files.values()
    ):
        raise ValueError("Invalid file observation.")
    return files


def trace_evidence(
    code: int,
    data: bytes,
    routes: list[dict[str, str]],
    decisions: list[dict[str, str]] | None,
    bases: dict[str, list[str]],
) -> dict:
    """TraceEvidence.Admit compares identities, not policy or test results."""
    if code or not routes or decisions is None:
        raise ValueError("Trace process failed or declarations unavailable.")
    try:
        result = json.loads(data.decode("utf-8"), object_pairs_hook=trace_input.unique)
    except RecursionError as error:
        raise ValueError("Invalid nested trace document.") from error
    match result:
        case {
            "status": "ok",
            "diagnostics": [],
            "trace": {
                "guides": list(guides),
                "requirements": list(requirements),
                "decisions": list(links),
                "observations": dict(observations),
            } as trace,
        } if result.keys() == {"status", "diagnostics", "trace"} and trace.keys() == {
            "guides",
            "decisions",
            "observations",
            "requirements",
        }:
            pass
        case _:
            raise ValueError("Expected one complete checkout trace.")
    owners = {r["owner"] for r in routes}
    files = trace_observations(observations, owners, guides)
    promises = require_rows(routes, requirements, "requirement")
    constraints = require_rows(decisions, links, "decision")
    for row in promises.values():
        actual = row["declaration"]
        fields = {"declaration", "implementationOwner", "bases"}
        if not row.get("bases") or row["bases"] != bases.get(actual["requirement"]):
            raise ValueError(f"Different basis for {actual['requirement']}.")
        if "test" in actual:
            fields.add("testOwner")
        if (
            row.keys() != fields
            or any(
                files.get(actual[key].partition("#")[0]) != actual["owner"]
                for key in ("requirement", "acceptance", "spec", "config")
                if key in actual
            )
            or row["implementationOwner"] != files.get(actual["implementation"])
            or row["implementationOwner"] is None
            or (
                "test" in actual
                and (
                    row["testOwner"] is None
                    or row["testOwner"] != files.get(actual["test"])
                )
            )
        ):
            raise ValueError(
                f"Invalid evidence owner for {actual['owner']} {actual['id']}."
            )
    for row in constraints.values():
        match row:
            case {
                "ruleOwner": str(rule),
                "harnessOwner": str(owner),
                "requirementId": str(key),
            }:
                target = promises.get((owner, key))
                if (
                    row.keys()
                    == {"declaration", "ruleOwner", "harnessOwner", "requirementId"}
                    and files.get(row["declaration"]["record"])
                    == row["declaration"]["owner"]
                    and rule == files.get(row["declaration"]["rule"].partition("#")[0])
                    and owner
                    == files.get(row["declaration"]["harness"].partition("#")[0])
                    and target
                    and target["declaration"]["acceptance"]
                    == row["declaration"]["harness"]
                ):
                    continue
        raise ValueError("Missing or inconsistent qualified decision target.")
    return trace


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


def check_python(
    root: Path, work: Path, verdict: Verdict, *, require_trace: bool = False
) -> None:
    selected = None
    with verdict.checking("eng build"):
        entry = build_eng(root, work, verdict)
        record = build_info(entry)
        verdict.inputs["eng build"] = eng_payload(record)
        print(record, flush=True)
        with (work / "eng.ready").open("x", encoding="utf-8") as stream:
            stream.write(record)
        selected = record

    if require_trace:
        with verdict.checking("trace"):
            verify_trace(root, work, selected, verdict)

    # A failed build must not suppress tests that don't need the CLI.
    with verdict.checking("pytest selection"):
        pytest_suites(root, work, verdict)
    for suite in ("repository", "models"):
        with verdict.checking(f"eng build {suite}"):
            log = work / f"eng-{suite}.log"
            observed = log.read_text(encoding="utf-8").removesuffix("\n")
            print(observed, flush=True)
            verdict.inputs[f"eng build {suite}"] = eng_payload(observed)
            if observed != selected:
                raise ValueError("Worker did not use the selected CLI build.")


def pytest_suites(root: Path, work: Path, verdict: Verdict) -> None:
    configs = sources(root, ":(glob)**/verification/*.cfg")
    plan = pytest_plan(root)
    for index, (project, modules) in enumerate(plan.items()):
        label = "" if project == root else project.relative_to(root).as_posix()
        selection = f"pytest selection {label}".rstrip()
        with verdict.checking(selection):
            directory = work / f"python-{index}"
            directory.mkdir()
            pytest_project(project, directory, verdict, label, modules, set(plan))
    used: set[Path] = set()
    for index, project in enumerate(plan):
        report = work / f"python-{index}/tlc.jsonl"
        if not report.exists():
            continue
        suite = (
            "models"
            if project == root
            else f"python {project.relative_to(root).as_posix()}"
        )
        try:
            for row in report.read_text(encoding="utf-8").splitlines():
                data = json.loads(row)
                if (
                    not isinstance(data, list)
                    or len(data) != 2
                    or not all(isinstance(v, str) for v in data)
                ):
                    raise ValueError("Expected TLC configuration and case")
                path, case = Path(data[0]), data[1] + " call"
                if not path.is_absolute() or case not in verdict.selections.get(
                    suite, []
                ):
                    raise ValueError(f"Unselected TLC observation: {case}")
                used.add(path)
                if path in configs:
                    key = path.relative_to(root).as_posix()
                    verdict.model_cases.setdefault(key, []).append((suite, case))
        except (OSError, ValueError) as error:
            print(f"Invalid TLC report: {error}", flush=True)
            verdict.gaps.add("TLC configuration report")
    check_inputs(root, verdict, "TLC configuration", configs, used)


def pytest_project(
    root: Path,
    work: Path,
    verdict: Verdict,
    label: str,
    modules: set[Path],
    roots: set[Path],
) -> None:
    # Collect once without a marker filter. Neither worker defines its own scope.
    env = worker_environment()
    suites = [("repository", "not tlc"), ("models", "tlc")]
    if label:
        if not (root / "uv.lock").is_file():
            raise ValueError(f"Missing test lockfile: {label}/uv.lock")
        command = ["uv", "run", "--locked", "--project", ".", "python"]
        env.pop("VIRTUAL_ENV", None)
        env["UV_PROJECT_ENVIRONMENT"] = str(work / "venv")
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
        suites = [(f"python {label}", "")]
    else:
        command = [sys.executable]
    command.extend(["-m", "pytest", "-p", "repo.tests.ci_pytest", "-q"])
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
    verdict.tools[check] = discovery["python"]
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
            phases = [
                f"{node} {phase}"
                for node in expected
                for phase in ("setup", "call", "teardown")
            ]
            verdict.selections[name] = phases
            if not label:
                env["CI_ENG_LOG"] = str(work.parent / f"eng-{name}.log")
            if name == "models" or label:
                env["CI_TLC_REPORT"] = str(work / "tlc.jsonl")
            report = work / f"{index}.jsonl"
            tests = subprocess.run(
                [*command, *(["-m", marker] if marker else [])],
                cwd=root,
                env={**env, "CI_PYTEST_REPORT": str(report)},
            )
            verdict.exit(name, tests.returncode)
            with report.open(encoding="utf-8") as stream:
                verdict.pytest_coverage(name, phases, stream)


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
            for number, framework in enumerate(frameworks):
                target = f"{name} [{framework}]"
                with verdict.checking(target):
                    output = directory / str(number)
                    output.mkdir()
                    inputs: set[Path] = set()
                    suite = native_build(root, build, output, framework, inputs)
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
    if xunit:
        expected, code = vstest(root, work, assembly, locate=locate)
        key = "testName"
    else:
        expected, code = mtp(root, work, assembly)
        names = work / "display.json"
        if names.is_file():
            verdict.display_names[name] = report_object(
                names.read_bytes(), "MTP display names"
            )
        key = "testId"
    verdict.exit(name, code)
    verdict.selections[name] = expected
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
                if xunit
                else native_locations.mtp(root, work / "locations.json", expected)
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
    root: Path, work: Path, assembly: Path, *, locate: bool = False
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
    (work / "locations.json").write_text(json.dumps(cases), encoding="utf-8")
    (work / "display.json").write_text(
        json.dumps(
            {
                case["uid"]: case["displayName"]
                for case in cases
                if isinstance(case.get("displayName"), str)
            }
        ),
        encoding="utf-8",
    )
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
        verdict.node_versions = node.versions(root)
        for index, version in enumerate(verdict.node_versions):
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
    if report is not None and (
        report.resolve().is_relative_to(root.resolve())
        or report.exists()
        or report.is_symlink()
    ):
        raise ValueError("Use a fresh report path outside the checkout.")
    check_checkout(root, candidate)
    verdict = Verdict()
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
        with verdict.checking("files"):
            verdict.exit(
                "files", subprocess.run(["hk", "check", "--all"], cwd=root).returncode
            )
        with verdict.checking("requirements"):
            observe_declarations(root, verdict)
        with verdict.checking("message scope"):
            commits, full = incoming(root, base, head)
            if not full:
                print("Full history is required for message coverage.", flush=True)
                verdict.gaps.add("message scope")
            messages(root, work / "message", commits, verdict)
        with verdict.checking("review scope"):
            changes = review_scope(root, base, candidate)
            verdict.inputs.update(changes)
            print("Inputs for independent review:", json.dumps(changes), flush=True)
        check_python(root, work, verdict, require_trace=True)
        with verdict.checking("native"):
            native(root, work / "native", verdict)
        with verdict.checking("node workspace"):
            if node.required(root):
                node_suites(root, work / "node", verdict)
        with verdict.checking("requirement evidence"):
            verdict.bind()
        with verdict.checking("final checkout"):
            check_checkout(root, candidate)
    result = verdict.save(
        report, {"base": base, "head": head, "candidate": candidate, "attempt": attempt}
    )
    print(f"Evidence: {result}")
    return verdict.finish()
