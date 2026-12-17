"""Report native pytest IDs to the CI command only when loaded with -p."""

import glob
import json
import os
from pathlib import Path

import pytest

from scripts.ci import git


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

        # testpaths alone cannot tell us about a newly added suite. Compare
        # conventional test modules against pytest's actual collection, not
        # just the configured roots. Standalone plugin fixtures have no Git.
        if (root / ".git").exists():
            modules = git(
                root,
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
                "--",
                ":(glob)**/tests/**/test_*.py",
                ":(glob)**/tests/**/*_test.py",
            )
            for raw in modules.split(b"\0"):
                if raw and root / os.fsdecode(raw) not in collected:
                    self.gaps.add(os.fsdecode(raw))

        cases = [
            (item.nodeid, "models" if item.get_closest_marker("tlc") else "repository")
            for item in session.items
        ]
        Path(os.environ["CI_PYTEST_REPORT"]).write_text(
            json.dumps({"cases": cases, "gaps": sorted(self.gaps)}), encoding="utf-8"
        )


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    # Preserve observations already made even if the process stops mid-suite.
    status = "inconclusive" if hasattr(report, "wasxfail") else report.outcome
    with Path(os.environ["CI_PYTEST_REPORT"]).open("a", encoding="utf-8") as stream:
        print(json.dumps([report.nodeid, report.when, status]), file=stream)
