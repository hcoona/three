"""Keep skipped component cases visible and fail standalone qualification."""

import pytest

SKIPPED = pytest.StashKey[bool]()


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    report = yield
    if report.skipped:
        item.session.stash[SKIPPED] = True
    return report


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    if not exitstatus and session.stash.get(SKIPPED, False):
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
