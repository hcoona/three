"""Report native pytest IDs to the CI command only when loaded with -p."""

import glob
import json
import os
import sys
from pathlib import Path

import pytest


def pytest_configure(config: pytest.Config) -> None:
    # Only the unfiltered discovery pass must account for deselected items.
    # The two execution passes deliberately filter by the tlc marker.
    if config.option.collectonly:
        config.pluginmanager.register(Discovery())


class Discovery:
    def __init__(self) -> None:
        self.gaps: set[str] = set()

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

        cases = [
            (item.nodeid, "models" if item.get_closest_marker("tlc") else "repository")
            for item in session.items
        ]
        selection = {
            "cases": cases,
            "gaps": sorted(self.gaps),
            "modules": sorted({str(item.path) for item in session.items}),
            "python": sys.version,
        }
        Path(os.environ["CI_PYTEST_REPORT"]).write_text(
            json.dumps(selection), encoding="utf-8"
        )


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    # Preserve observations already made even if the process stops mid-suite.
    status = "inconclusive" if hasattr(report, "wasxfail") else report.outcome
    with Path(os.environ["CI_PYTEST_REPORT"]).open("a", encoding="utf-8") as stream:
        child = isinstance(report, pytest.SubtestReport)
        print(json.dumps([report.nodeid, report.when, status, child]), file=stream)
