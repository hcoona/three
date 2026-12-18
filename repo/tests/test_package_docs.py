"""A repository-relative link can fail after packing a README."""

import pytest

from repo.tests.library import check_readme


def test_archive_links() -> None:
    files = {"README.md", "CHANGELOG.md", "Guide A.md"}
    check_readme(
        "[changes](CHANGELOG.md#v1) [site](https://example.org/) "
        "[top](#readme) [guide](./Guide%20A.md)",
        files,
    )
    for target in ("docs/guide.md", "../README.md", "tests/test_package.py"):
        with pytest.raises(AssertionError, match="Missing README target"):
            check_readme(f"[guide]({target})", files)
