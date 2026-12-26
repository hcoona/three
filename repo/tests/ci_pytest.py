"""Report native pytest IDs to the CI command only when loaded with -p."""

import glob
import hashlib
import json
import os
import re
import stat
import sys
import tomllib
from collections import Counter
from collections.abc import Generator, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

import pluggy
import pytest


def runtime() -> dict[str, str]:
    return {
        "directory": str(Path.cwd()),
        "python": sys.version,
        "executable": sys.executable,
        "prefix": sys.prefix,
        "pytest": pytest.__version__,
        "plugin": str(Path(__file__).resolve()),
    }


ORIGINAL = "repo/tests/test_ownership.py::test_tlc"
MODEL_SLOTS = ("models", "independent", "companion")
FAMILY = re.compile(
    r"(?:[A-Za-z0-9_][A-Za-z0-9_.-]*/)+tests/test_[A-Za-z0-9_]+\.py::test_[A-Za-z0-9_]+"
)


class Enrollment(NamedTuple):
    independent: frozenset[str] = frozenset()
    companion: frozenset[str] = frozenset()
    digest: str | None = None


def enrollment() -> Enrollment:
    """Native discovery proposes slots. The supervisor checks the grant separately."""
    path = Path("pyproject.toml")
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return Enrollment()
    if not stat.S_ISREG(mode):
        raise pytest.UsageError("Expected a regular shared pytest manifest.")
    raw = path.read_bytes()
    try:
        table = tomllib.loads(raw.decode("utf-8")).get("tool", {}).get("eng", {})
        approved = table.get("independent-tlc", [])
        late = table.get("companion-tlc", [])
    except (ValueError, AttributeError) as error:
        raise pytest.UsageError("Invalid shared pytest manifest.") from error
    for names in (approved, late):
        if (
            not isinstance(names, list)
            or not all(isinstance(v, str) and FAMILY.fullmatch(v) for v in names)
            or len(names) != len(set(names))
        ):
            raise pytest.UsageError("Expected distinct independent TLC families.")
    if ORIGINAL in late or not set(late).issubset(approved):
        raise pytest.UsageError(
            "Expected companion families from explicit additional approvals."
        )
    return Enrollment(
        frozenset(approved),
        frozenset(late),
        hashlib.sha256(raw).hexdigest() if approved else None,
    )


def private_parameters(item: pytest.Function) -> bool:
    """Check the locked pytest definitions, not just parameter and fixture names."""
    from _pytest import python, tmpdir

    params = set(item.callspec.params)
    fixtures = {"tmp_path", "tmp_path_factory", "request"}
    if (
        not params
        or params & fixtures
        or set(item.fixturenames) != params | fixtures
        or set(item._fixtureinfo.argnames) != params | {"tmp_path"}
    ):
        return False

    def active(name: str):
        definitions = item._fixtureinfo.name2fixturedefs.get(name)
        # Re-registering even the same implementation can change its
        # lifetime and share a directory across otherwise isolated cases.
        return definitions[0] if definitions and len(definitions) == 1 else None

    for name, original, scope in (
        ("tmp_path", tmpdir.tmp_path, "function"),
        ("tmp_path_factory", tmpdir.tmp_path_factory, "session"),
    ):
        definition = active(name)
        if (
            definition is None
            or definition.scope != scope
            or definition.baseid
            or definition.func is not getattr(original, "__wrapped__", None)
        ):
            return False
    # An indirect fixture may have a callspec and accept only request.
    return all(type(active(p)) is python.DirectParamFixtureDef for p in params)


def assignment(item: pytest.Item, approved: Enrollment) -> str:
    if not item.get_closest_marker("tlc"):
        return "repository"
    if not isinstance(item, pytest.Function) or "eng_assembly" in item.fixturenames:
        return "models"
    family, parameter, _ = item.nodeid.partition("[")
    if not parameter or not item.nodeid.endswith("]"):
        return "models"
    if family == ORIGINAL and item.originalname == "test_tlc":
        return "independent"
    if (
        family in approved.independent
        and isinstance(item.parent, pytest.Module)
        and item.path == Path.cwd() / family.partition("::")[0]
        and item.originalname == family.partition("::")[2]
        and hasattr(item, "callspec")
        and private_parameters(item)
    ):
        return "companion" if family in approved.companion else "independent"
    return "models"


class Unresolved:
    """Keep broken project boundaries out of a different environment."""

    def __init__(self, roots: list[str]) -> None:
        self.project = Path.cwd()
        self.roots = tuple(Path(root) for root in roots)

    def excludes(self, path: Path) -> bool:
        path = Path(os.path.abspath(path))
        # A valid nested project still owns its own subtree, but not the
        # rest of a broken enclosing project.
        return any(
            path.is_relative_to(root)
            and not (root in self.project.parents and path.is_relative_to(self.project))
            for root in self.roots
        )

    @pytest.hookimpl(tryfirst=True)
    def pytest_ignore_collect(self, collection_path: Path) -> bool | None:
        return True if self.excludes(collection_path) else None

    def pytest_configure(self, config: pytest.Config) -> None:
        # Explicit initial paths bypass pytest_ignore_collect. Keep the
        # original testpaths setting for the independent coverage check.
        config.args[:] = [
            arg
            for arg in config.args
            if not self.excludes(Path(arg.partition("::")[0]))
        ]


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_load_initial_conftests(early_config: pytest.Config) -> Generator[None]:
    # Monitor whole hook calls, outside *all* wrappers. A later tryfirst
    # wrapper can still interrupt a finish that looked successful inside.
    manager = early_config.pluginmanager
    observer: Discovery | Execution | None = None
    interrupted = False
    loop_completed = False

    def require_boundary(name: str) -> None:
        nonlocal interrupted
        if name not in (
            "pytest_cmdline_main",
            "pytest_runtestloop",
            "pytest_sessionfinish",
            "pytest_unconfigure",
        ):
            return
        # pluggy wraps the previous dispatcher when installing another
        # monitor. Its public after callback would run *after* ours.
        # Observe the locked implementation, never replace it.
        if (
            boundary is None
            or getattr(manager, "_inner_hookexec", None) is not boundary
        ):
            interrupted = True

    def before(name: str, implementations: Sequence, args: Mapping) -> None:
        nonlocal observer, interrupted
        require_boundary(name)
        if name == "pytest_cmdline_main":
            ticket = os.environ["CI_PYTEST_TICKET"]
            report = Path(os.environ["CI_PYTEST_REPORT"])
            observer = (
                Discovery(ticket, report)
                if early_config.option.collectonly
                else Execution(ticket, report)
            )
            manager.register(observer)
        elif name in ("pytest_keyboard_interrupt", "pytest_internalerror"):
            interrupted = True

    def after(
        outcome: pluggy.Result, name: str, implementations: Sequence, args: Mapping
    ) -> None:
        nonlocal loop_completed
        require_boundary(name)
        if observer is None or outcome.exception is not None:
            return
        if name == "pytest_runtestloop":
            loop_completed = True
        elif name == "pytest_sessionfinish" and loop_completed and not interrupted:
            observer.finish = int(args["session"].exitstatus)
        elif name == "pytest_cmdline_main":
            # Native command cleanup returned. The supervisor still needs
            # the real process exit and both streams to close.
            if interrupted:
                observer.finish = None
            observer.publish(int(outcome.get_result()))

    manager.add_hookcall_monitoring(before, after)
    boundary = getattr(manager, "_inner_hookexec", None)
    blocked = os.environ.pop("CI_PYTEST_UNRESOLVED", None)
    if not blocked:
        yield
        return

    # Only on a permanently gapped run. Pytest 9 also probes test*
    # children for early conftests, before any collection hook runs.
    quarantine = Unresolved(json.loads(blocked))
    manager.register(quarantine)
    within = manager._is_in_confcutdir
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            manager,
            "_is_in_confcutdir",
            lambda path: not quarantine.excludes(path) and within(path),
        )
        yield


class Session:
    def __init__(self, ticket: str, report: Path) -> None:
        self.ticket = ticket
        self.report = report
        self.finish: int | None = None
        self.identity = runtime()
        self.approved = Enrollment() if ticket.endswith(":isolated") else enrollment()
        if self.approved.digest:
            self.identity["enrollmentHash"] = self.approved.digest


class Discovery(Session):
    def __init__(self, ticket: str, report: Path) -> None:
        super().__init__(ticket, report)
        self.gaps: set[str] = set()
        self.selection: dict = {}

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.skipped or report.failed:
            self.gaps.add(report.nodeid)

    def pytest_deselected(self, items: list[pytest.Item]) -> None:
        self.gaps.update(item.nodeid for item in items)

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        # pytest silently drops an unmatched testpaths pattern if another
        # matches. Require evidence from every configured test root.
        root = session.config.rootpath
        collected = {
            p for item in session.items for p in (item.path, *item.path.parents)
        }
        for pattern in session.config.getini("testpaths"):
            paths = glob.iglob(pattern, root_dir=root, recursive=True)
            if not any(root / path in collected for path in paths):
                self.gaps.add(f"testpaths {pattern}")

        invocation, _, mode = self.ticket.partition(":")
        self.selection = {
            "invocation": invocation,
            "runtime": self.identity,
            "cases": [
                (
                    item.nodeid,
                    "isolated"
                    if mode == "isolated"
                    else assignment(item, self.approved),
                )
                for item in session.items
            ],
            "gaps": sorted(self.gaps),
            "modules": sorted({str(item.path) for item in session.items}),
        }
        # Keep known omissions if the process disappears after collection.
        self.report.write_text(json.dumps(self.selection), encoding="utf-8")

    def publish(self, returned: int) -> None:
        if self.selection:
            self.selection.update(finish=self.finish, returned=returned)
            self.report.write_text(json.dumps(self.selection), encoding="utf-8")


def worker_hints(ticket: str, assigned: list[str]) -> dict[tuple[str, str], bytes]:
    """Sample positions in the assignment, not a count of successful tests."""
    if not assigned or not re.fullmatch(
        r"[0-9a-f]{32}:(repository|independent|models|companion)", ticket
    ):
        return {}
    size = len(assigned)
    hints = {}
    for index in {i * (size - 1) // 63 for i in range(64)}:
        node = assigned[index]
        digest = hashlib.sha256(node.encode("utf-8", "surrogatepass")).hexdigest()
        for phase in ("setup", "teardown"):
            hints[node, phase] = (
                f"\npytest hint {ticket} {phase} {index + 1}/{size} sha256={digest}\n"
            ).encode("ascii")
    return hints


class Execution(Session):
    def __init__(self, ticket: str, report: Path) -> None:
        super().__init__(ticket, report)
        self.slot = ticket.partition(":")[2]
        self.cases: list[str] = []
        self.modules: list[str] = []
        self.digest = hashlib.sha256()
        self.hints: dict[tuple[str, str], bytes] | None = None

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        if self.slot not in MODEL_SLOTS:
            return
        kept, others = [], []
        for item in items:
            (kept if assignment(item, self.approved) == self.slot else others).append(
                item
            )
        items[:] = kept
        config.hook.pytest_deselected(items=others)

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session: pytest.Session) -> None:
        self.cases = [item.nodeid for item in session.items]
        self.modules = sorted({str(item.path) for item in session.items})
        expected = json.loads(self.report.with_name("assigned.json").read_bytes())
        if Counter(self.cases) != Counter(expected) or (
            self.slot in MODEL_SLOTS
            and any(
                assignment(item, self.approved) != self.slot for item in session.items
            )
        ):
            pytest.exit("Worker collection differs from selection.", returncode=4)
        if self.hints is None:
            self.hints = worker_hints(self.ticket, expected)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        row = {
            "ticket": self.ticket,
            "node": report.nodeid,
            "phase": report.when,
            "status": "inconclusive" if hasattr(report, "wasxfail") else report.outcome,
            "child": isinstance(report, pytest.SubtestReport),
        }
        data = (json.dumps(row) + "\n").encode()
        with self.report.open("ab") as stream:
            written = stream.write(data)
        self.digest.update(data)

        if self.hints and written == len(data) and not row["child"]:
            hint = self.hints.pop((report.nodeid, report.when), None)
            if hint is not None:
                # One optional log write, even on a short write. Never retry
                # or let a missing hint suppress the actual session evidence.
                try:
                    os.write(2, hint)
                except OSError:
                    pass

    def publish(self, returned: int) -> None:
        session = {
            "ticket": self.ticket,
            "runtime": self.identity,
            "cases": self.cases,
            "modules": self.modules,
            "finish": self.finish,
            "returned": returned,
            "phaseHash": self.digest.hexdigest(),
        }
        with self.report.with_name("session.json").open(
            "x", encoding="utf-8"
        ) as stream:
            json.dump(session, stream)
