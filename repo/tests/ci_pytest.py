"""Report native pytest IDs to the CI command only when loaded with -p."""

import glob
import hashlib
import json
import os
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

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


def assignment(item: pytest.Item) -> str:
    if not item.get_closest_marker("tlc"):
        return "repository"
    # A fixed, reviewed family: private tmp_path, no CLI consumer.
    if (
        isinstance(item, pytest.Function)
        and item.nodeid.partition("[")[0] == "repo/tests/test_ownership.py::test_tlc"
        and item.originalname == "test_tlc"
        and "eng_assembly" not in item.fixturenames
    ):
        return "independent"
    return "models"


def pytest_load_initial_conftests(early_config: pytest.Config) -> None:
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


class Session:
    def __init__(self, ticket: str, report: Path) -> None:
        self.ticket = ticket
        self.report = report
        self.finish: int | None = None
        self.identity = runtime()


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
                (item.nodeid, "isolated" if mode == "isolated" else assignment(item))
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


class Execution(Session):
    def __init__(self, ticket: str, report: Path) -> None:
        super().__init__(ticket, report)
        self.slot = ticket.partition(":")[2]
        self.cases: list[str] = []
        self.digest = hashlib.sha256()

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        if self.slot not in ("independent", "models"):
            return
        kept, others = [], []
        for item in items:
            (kept if assignment(item) == self.slot else others).append(item)
        items[:] = kept
        config.hook.pytest_deselected(items=others)

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session: pytest.Session) -> None:
        self.cases = [item.nodeid for item in session.items]
        expected = json.loads(self.report.with_name("assigned.json").read_bytes())
        if Counter(self.cases) != Counter(expected):
            pytest.exit("Worker collection differs from selection.", returncode=4)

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
            stream.write(data)
        self.digest.update(data)

    def publish(self, returned: int) -> None:
        session = {
            "ticket": self.ticket,
            "runtime": self.identity,
            "cases": self.cases,
            "finish": self.finish,
            "returned": returned,
            "phaseHash": self.digest.hexdigest(),
        }
        with self.report.with_name("session.json").open(
            "x", encoding="utf-8"
        ) as stream:
            json.dump(session, stream)
