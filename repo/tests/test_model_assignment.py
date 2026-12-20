"""PLATFORM-010: native fixture identity and physical-to-logical attribution."""

import hashlib
import json
from pathlib import Path

import pytest

from repo.scripts import ci
from repo.tests.ci_pytest import enrollment
from repo.tests.worktrees import ROOT
from scopes.eng.tests.test_enrollment import CONFIG, EXTRA, FAMILY, SIBLING, sample
from scopes.eng.tests.test_execution import MODEL, PLAIN, REGULAR


def test_model_assignment(
    git_worktree: Path,
    eng_assembly: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = git_worktree
    sample(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    # Explicit enrollment is necessary, not sufficient.
    # Only one additional family actually meets the native requirements.
    families = [FAMILY]
    ordered = {MODEL, SIBLING}
    regular = {REGULAR}
    for i, (marker, arg, definition) in enumerate(
        [
            ("", "", ""),
            (
                "@pytest.mark.tlc",
                ", indirect=True",
                "@pytest.fixture\ndef value(request): return request.param",
            ),
            (
                "@pytest.mark.tlc",
                "",
                "@pytest.fixture\ndef tmp_path(tmp_path_factory): return tmp_path_factory.mktemp('replacement')",
            ),
            (
                "@pytest.mark.tlc",
                "",
                "@pytest.fixture\ndef tmp_path_factory(tmp_path_factory): return tmp_path_factory",
            ),
            (
                "@pytest.mark.tlc",
                "",
                "@pytest.fixture\ndef eng_assembly(): return 1\n@pytest.fixture(autouse=True)\ndef hidden(eng_assembly): pass",
            ),
            (
                "@pytest.mark.tlc",
                "",
                "@pytest.fixture(autouse=True)\ndef shared(): pass",
            ),
        ]
    ):
        file = f"scopes/Example/tests/test_peer{i}.py"
        (root / file).write_text(f"""import os,pytest
{definition}
{marker}
@pytest.mark.parametrize("value",[1]{arg})
def test_extra(value,tmp_path):
    assert "CI_ENG_LOG" in os.environ
""")
        family = file + "::test_extra"
        families.append(family)
        (ordered if marker else regular).add(family + "[1]")
    # The same function name in a different, unlisted module isn't a grant.
    file = "scopes/Other/tests/test_other.py"
    (root / file).parent.mkdir(parents=True)
    (root / file).write_text("""import pytest

@pytest.mark.tlc
@pytest.mark.parametrize("value", [1])
def test_extra(value, tmp_path): pass
""")
    ordered.add(file + "::test_extra[1]")
    file = "scopes/Example/tests/test_plain.py"
    (root / file).write_text("""import pytest

@pytest.mark.tlc
def test_extra(tmp_path): pass
""")
    families.append(file + "::test_extra")
    ordered.add(families[-1])
    manifest = root / "pyproject.toml"
    manifest.write_text("[tool.eng]\nindependent-tlc = " + json.dumps(families) + "\n")
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, (eng_assembly, ci.build_info(eng_assembly)))
    batch = job.pytest_executions["."]
    slots = batch["order"]["assignments"]
    assert not job.gaps and not job.failures and batch["admitted"]
    assert set(slots["repository"]) == regular
    assert set(slots["independent"]) == {PLAIN, EXTRA}
    assert set(slots["models"]) == ordered
    assert (
        batch["order"]["runtime"]["enrollmentHash"]
        == hashlib.sha256(manifest.read_bytes()).hexdigest()
    )
    for label, tests in (("repository", regular), ("models", ordered | {PLAIN, EXTRA})):
        phases = {
            node + " " + phase
            for node in tests
            for phase in ("setup", "call", "teardown")
        }
        assert set(job.selections[label]) == phases
        assert job.outcomes[label] == {p: ["passed"] for p in phases}


@pytest.mark.parametrize("supervised", [True, False])
def test_independent_result(
    supervised: bool,
    git_worktree: Path,
    tmp_path: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    root = git_worktree
    sample(root)
    (root / "fail").touch()
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    tool = None
    if supervised:
        tool = (eng_assembly, ci.build_info(eng_assembly))
    else:
        (root / "diagnose").touch()
    job = ci.Verdict()
    ci.pytest_suites(root, tmp_path, job, tool)
    batch = job.pytest_executions["."]
    assert batch["admitted"] is supervised
    ticket = batch["order"]["invocation"] + ":independent"
    assert (root / "issued").read_text() == ticket
    assert (
        job.exits["independent"] == 1
        and job.exits["models"] == job.exits["repository"] == 0
    )
    assert job.outcomes["models"][EXTRA + " call"] == ["failed"]
    assert job.outcomes["models"][SIBLING + " call"] == ["passed"]
    assert job.failures == {"independent", "models " + EXTRA + " call"} | (
        {"pytest execution"} if supervised else set()
    )
    if supervised:
        assert not job.gaps
        assert batch["configurations"] == {"independent": [[CONFIG, EXTRA]] * 2}
        assert job.model_cases[CONFIG] == [("models", EXTRA + " call")] * 2
    else:
        assert "pytest execution" in job.gaps and "pytest execution" not in job.exits
        assert not batch["configurations"]


@pytest.mark.parametrize(
    "bad", ["link", "duplicate", "pattern", "parameter", "string", "key"]
)
def test_invalid_approval(bad: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "pyproject.toml"
    assert enrollment() == (frozenset(), None)
    values = {
        "duplicate": [FAMILY, FAMILY],
        "pattern": [FAMILY + "*"],
        "parameter": [EXTRA],
        "string": FAMILY,
    }.get(bad, [FAMILY])
    path.write_text("[tool.eng]\nindependent-tlc = " + json.dumps(values) + "\n")
    if bad == "link":
        path.symlink_to(path.rename(tmp_path / "linked.toml"))
    if bad == "key":
        with path.open("a") as out:
            print("independent-tlc = []", file=out)
    with pytest.raises(pytest.UsageError):
        enrollment()
