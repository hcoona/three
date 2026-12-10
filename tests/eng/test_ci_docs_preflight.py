"""Test docs preflight with real Git objects and fake Actions evidence."""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from .ci_workflow_shell import WorkflowShell, load_script

if TYPE_CHECKING:
    from types import ModuleType

DOC = "docs/strategy.md"
OTHER = "docs/delivery-wave.md"
PACKAGED = "src/app/README.md"
CHANGES = "Updated prose.\n"
REPOSITORY = "owner/project"
ARTIFACT_ID = 789


@pytest.fixture
def preflight() -> ModuleType:
    """Load the same CLI the workflow invokes."""
    return load_script(
        Path(__file__).resolve().parents[2] / "eng/scripts/ci_docs_preflight.py"
    )


def _git(*arguments: str) -> str:
    return subprocess.check_output(  # noqa: S603
        ["git", *arguments],  # noqa: S607
        text=True,
    ).strip()


def _commit() -> str:
    _git("add", "--all")
    _git("commit", "--quiet", "-m", "Test input")
    return _git("rev-parse", "HEAD")


def _write(path: str, contents: str) -> None:
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(contents, encoding="utf-8")


@pytest.fixture
def origin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """A native producer candidate with passive records and active inputs."""
    monkeypatch.chdir(tmp_path)
    _git("init", "--quiet")
    _git("config", "user.email", "ci@example.test")
    _git("config", "user.name", "CI test")
    for path in (
        DOC,
        OTHER,
        PACKAGED,
        ".github/workflows/ci.yml",
        "src/App.csproj",
        "spec/model.tla",
    ):
        _write(path, "Initial contents.\n")
    return _commit()


def _receipt(preflight: ModuleType, origin: str) -> dict[str, Any]:
    paths = dict.fromkeys([DOC, OTHER], "100644")
    return {
        "format": 1,
        "repository": REPOSITORY,
        "commit": origin,
        "workflow": preflight.WORKFLOW,
        "runId": 42,
        "runAttempt": 3,
        "tree": preflight.tree_identity(origin, paths),
        "paths": paths,
    }


def _archive(document: dict[str, Any]) -> bytes:
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as package:
        package.writestr("receipt.json", json.dumps(document))
    return content.getvalue()


def _api(
    preflight: ModuleType,
    receipt: dict[str, Any],
    *,
    run_edits: dict[str, Any] | None = None,
    artifact_edits: dict[str, Any] | None = None,
) -> Any:
    archive = _archive(receipt)
    run = {
        "id": 42,
        "run_attempt": 3,
        "head_sha": receipt["commit"],
        "path": preflight.WORKFLOW,
        "event": "push",
        "head_branch": "main",
        "status": "completed",
        "conclusion": "success",
        "repository": {"full_name": REPOSITORY, "id": 101},
        "head_repository": {"full_name": REPOSITORY, "id": 101},
        **(run_edits or {}),
    }
    artifact = {
        "id": ARTIFACT_ID,
        "name": f"{preflight.ARTIFACT}-3",
        "expired": False,
        "digest": "sha256:" + hashlib.sha256(archive).hexdigest(),
        "workflow_run": {
            "id": 42,
            "head_branch": "main",
            "head_sha": run["head_sha"],
            "repository_id": 101,
            "head_repository_id": 101,
        },
        **(artifact_edits or {}),
    }
    mocked = {
        (
            "/actions/workflows/ci.yml/runs?"
            "branch=main&event=push&status=success&per_page=5"
        ): (json.dumps({"workflow_runs": [run]}).encode()),
        "/actions/runs/42/artifacts?name=ci-docs-classification-3": (
            json.dumps({"artifacts": [artifact]}).encode()
        ),
        f"/actions/artifacts/{ARTIFACT_ID}/zip": archive,
    }

    class FakeApi(preflight.Api):
        def request(self, path: str, limit: int) -> bytes:
            data = mocked[path]
            assert len(data) <= limit
            return data

    return FakeApi("https://api.github.example", "token", REPOSITORY)


def _select(
    preflight: ModuleType,
    api: Any,
    basis: str,
    candidate: str,
) -> dict:
    return preflight.select(
        basis,
        candidate,
        full=False,
        lookup=lambda base, target, changes: preflight.classification(
            api, REPOSITORY, base, target, changes
        ),
    )


def test_admits_current_record_change_after_a_consecutive_docs_edit(
    preflight: ModuleType, origin: str
) -> None:
    """Reuse original proof for two consecutive record-only comparisons."""
    api = _api(preflight, _receipt(preflight, origin))
    _write(OTHER, CHANGES)
    basis = _commit()
    _write(DOC, CHANGES)
    candidate = _commit()

    assert _select(preflight, api, basis, candidate) == {
        "base": basis,
        "candidate": candidate,
        "full": False,
        "route": "docs",
        "changedFiles": [DOC],
        "classification": {
            "commit": origin,
            "runId": 42,
            "runAttempt": 3,
            "artifactId": ARTIFACT_ID,
        },
    }


@pytest.mark.parametrize(
    "change",
    [
        "added",
        "deleted",
        "rename-consumed",
        "mode",
        "symlink",
        "packaged",
        "mixed-packaging",
        "native-test-input",
        "workflow",
    ],
)
def test_rejects_ineligible_diffs_and_stale_tree(
    preflight: ModuleType, origin: str, change: str
) -> None:
    """Only existing passive record contents may differ from the origin."""
    api = _api(preflight, _receipt(preflight, origin))
    basis = origin
    _write(DOC, CHANGES)
    match change:
        case "added":
            _write("docs/new.md", CHANGES)
        case "deleted":
            Path(OTHER).unlink()
        case "rename-consumed":
            Path(PACKAGED).rename("docs/renamed.md")
        case "mode":
            _git("add", DOC)
            _git("update-index", "--chmod=+x", DOC)
            Path(DOC).chmod(0o755)
        case "symlink":
            Path(DOC).unlink()
            Path(DOC).symlink_to("delivery-wave.md")
        case "packaged":
            _write(DOC, "Initial contents.\n")
            _write(PACKAGED, CHANGES)
        case "mixed-packaging":
            _write("src/App.csproj", CHANGES)
        case "native-test-input":
            _write("spec/model.tla", CHANGES)
        case "workflow":
            _write(".github/workflows/ci.yml", CHANGES)
    candidate = _commit()

    assert _select(preflight, api, basis, candidate) == {
        "base": basis,
        "candidate": candidate,
        "full": False,
        "route": "ordinary",
    }


def test_stale_tree_rejects_prior_packager_edit(
    preflight: ModuleType, origin: str
) -> None:
    """Read the packager change even when it predates this comparison."""
    api = _api(preflight, _receipt(preflight, origin))
    _write("src/App.csproj", "<Content Include='../docs/strategy.md' />")
    basis = _commit()
    _write(DOC, CHANGES)
    candidate = _commit()

    assert _select(preflight, api, basis, candidate) == {
        "base": basis,
        "candidate": candidate,
        "full": False,
        "route": "ordinary",
    }


@pytest.mark.parametrize(
    ("kind", "edits"),
    [
        ("run", {"event": "pull_request"}),
        ("run", {"head_branch": "feature"}),
        ("run", {"conclusion": "cancelled"}),
        ("run", {"path": ".github/workflows/other.yml"}),
        ("run", {"head_repository": {"full_name": "fork/project"}}),
        ("artifact", {"expired": True}),
        ("artifact", {"digest": "sha256:bad"}),
        ("artifact", {"workflow_run": {"id": 100}}),
        ("artifact", {"name": "ci-docs-classification-2"}),
        ("receipt", {"paths": {DOC: "100755"}}),
        ("receipt", {"runAttempt": 2}),
        ("receipt", {"repository": "fork/project"}),
        ("receipt", {"format": 2}),
    ],
    ids=[
        "pr-run",
        "feature-branch",
        "canceled-run",
        "other-workflow",
        "fork-run",
        "expired-artifact",
        "wrong-archive-digest",
        "wrong-archive-producer",
        "other-attempt-artifact",
        "wrong-file-mode",
        "other-attempt-receipt",
        "fork-receipt",
        "unknown-format",
    ],
)
def test_invalid_protected_producer_evidence_uses_ordinary_planning(
    preflight: ModuleType, origin: str, kind: str, edits: dict[str, Any]
) -> None:
    """Keep invalid metadata and corrupt archives outside the required route."""
    receipt = _receipt(preflight, origin)
    if kind == "receipt":
        receipt.update(edits)
    api = _api(
        preflight,
        receipt,
        run_edits=edits if kind == "run" else None,
        artifact_edits=edits if kind == "artifact" else None,
    )
    _write(DOC, CHANGES)
    candidate = _commit()

    assert _select(preflight, api, origin, candidate) == {
        "base": origin,
        "candidate": candidate,
        "full": False,
        "route": "ordinary",
    }


def test_unavailable_actions_evidence_uses_ordinary_planning(
    preflight: ModuleType, origin: str
) -> None:
    """Use the ordinary planner during an artifact or metadata outage."""
    _write(DOC, CHANGES)
    candidate = _commit()

    def unavailable(_basis: str, _target: str, _changes: list[str]) -> None:
        message = "Actions metadata unavailable"
        raise TimeoutError(message)

    assert preflight.select(
        origin, candidate, full=False, lookup=unavailable
    ) == {
        "base": origin,
        "candidate": candidate,
        "full": False,
        "route": "ordinary",
    }


def test_missing_required_git_endpoint_fails_before_optional_lookup(
    preflight: ModuleType, origin: str
) -> None:
    """An unavailable required comparison is a CI error."""
    with pytest.raises(subprocess.CalledProcessError, match="cat-file"):
        preflight.select(
            "f" * 40, origin, full=False, lookup=_unexpected_lookup
        )


def _unexpected_lookup(_basis: str, _target: str, _changes: list[str]) -> None:
    pytest.fail("The fixture must not call Actions.")


def test_explicit_full_mode_skips_classification(
    preflight: ModuleType, origin: str
) -> None:
    """Explicit full validation uses the ordinary planner."""
    assert preflight.select(
        origin, origin, full=True, lookup=_unexpected_lookup
    ) == {
        "base": origin,
        "candidate": origin,
        "full": True,
        "route": "ordinary",
    }


@pytest.mark.parametrize(
    ("event", "payload", "full"),
    [
        ("pull_request", {"pull_request": {"base": {"sha": "a" * 40}}}, False),
        (
            "push",
            {"before": "a" * 40, "after": "B" * 40, "deleted": False},
            False,
        ),
        (
            "merge_group",
            {
                "action": "checks_requested",
                "merge_group": {"base_sha": "a" * 40, "head_sha": "B" * 40},
            },
            False,
        ),
        ("workflow_dispatch", {}, True),
    ],
    ids=["pr-merge-candidate", "push-before", "merge-queue", "full"],
)
def test_event_uses_native_comparison_contract(
    preflight: ModuleType, event: str, payload: dict, full: bool
) -> None:
    """Use the tested candidate and native GitHub event basis."""
    basis = "b" * 40 if full else "a" * 40
    assert preflight.resolve(event, payload, "b" * 40) == (
        basis,
        "b" * 40,
        full,
    )


@pytest.mark.parametrize(
    ("event", "payload", "error", "message"),
    [
        (
            "push",
            {"before": "a" * 40, "after": "c" * 40, "deleted": False},
            ValueError,
            "target differs",
        ),
        (
            "push",
            {"before": "a" * 40, "after": "b" * 40, "deleted": True},
            ValueError,
            "malformed",
        ),
        (
            "pull_request",
            {"pull_request": {"base": {"sha": "0" * 40}}},
            ValueError,
            "full nonzero",
        ),
        ("workflow_dispatch", [], TypeError, "must be an object"),
        ("merge_group", {"action": "destroyed"}, ValueError, "malformed"),
    ],
    ids=[
        "candidate-drift",
        "deleted-push",
        "zero-base",
        "non-object",
        "queue-action",
    ],
)
def test_malformed_event_cannot_fall_back(
    preflight: ModuleType, event: str, payload: dict, error: type, message: str
) -> None:
    """A malformed request cannot produce even an ordinary route selection."""
    with pytest.raises(error, match=message):
        preflight.resolve(event, payload, "b" * 40)


def test_certifies_only_intersection_of_all_native_outputs(
    preflight: ModuleType, origin: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Bind only jointly proven records to the protected producer push."""
    env = {
        "GITHUB_EVENT_NAME": "push",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_REPOSITORY": REPOSITORY,
        "GITHUB_SHA": origin,
        "GITHUB_RUN_ID": "42",
        "GITHUB_RUN_ATTEMPT": "3",
        "DOCS_SCOPE_CANDIDATES": json.dumps([DOC, OTHER]),
        "DOCS_PYTHON_PATHS": json.dumps([DOC, PACKAGED]),
        "DOCS_RUBY_PATHS": json.dumps([DOC, PACKAGED, OTHER]),
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    output = Path("receipt.json")

    preflight.emit(output)

    assert json.loads(output.read_text()) == _receipt(preflight, origin) | {
        "tree": preflight.tree_identity(origin, {DOC: "100644"}),
        "paths": {DOC: "100644"},
    }
    output.unlink()
    monkeypatch.delenv("DOCS_PYTHON_PATHS")
    preflight.emit(output)
    assert not output.exists()

    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    with pytest.raises(ValueError, match="only for a main push"):
        preflight.emit(output)


@pytest.mark.parametrize(
    "names",
    [None, [], ["not-a-record.cs"], ["a" * (90 * 1024) + ".md"]],
    ids=["absent", "empty", "invalid-path", "oversize"],
)
def test_optional_scope_exchange_omits_unusable_native_metadata(
    preflight: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    names: list[str] | None,
) -> None:
    """Missing or oversized candidate data leaves the optional output absent."""
    output = tmp_path / "output"
    scope = tmp_path / "ci-scope.json"
    scope.write_text(json.dumps({"documentation_candidates": names}))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))

    preflight.export_candidates(scope)

    assert not output.exists()


SELECTOR = "eng/scripts/ci_docs_preflight.py"
TRUSTED_SELECTOR = """
import json
import os
import sys

assert sys.flags.isolated
assert json.loads("1") == 1
with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
    print("trusted-selector-executed=true", file=output)
"""
UNTRUSTED_SELECTOR = """
import os

with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
    print("route=docs", file=output)
"""


def _bootstrap(
    tmp_path: Path, basis: str, candidate: str, *, event: str = "pull_request"
) -> tuple[subprocess.CompletedProcess[str], Path]:
    workflow = yaml.safe_load(
        (
            Path(__file__).resolve().parents[2] / ".github/workflows/ci.yml"
        ).read_text()
    )
    step = next(
        step
        for step in workflow["jobs"]["docs-preflight"]["steps"]
        if step.get("id") == "select"
    )
    payload = tmp_path / "event.json"
    payload.write_text(json.dumps({"pull_request": {"base": {"sha": basis}}}))
    output = tmp_path / "github-output"
    result = WorkflowShell(workflow, tmp_path, {"github.token": "fixture"}).run(
        "docs-preflight",
        step,
        env={
            "GITHUB_SHA": candidate,
            "GITHUB_EVENT_NAME": event,
            "GITHUB_EVENT_PATH": str(payload),
            "GITHUB_OUTPUT": str(output),
            "RUNNER_TEMP": str(tmp_path),
        },
    )
    return result, output


@pytest.mark.parametrize(
    "change", ["first-rollout", "changed-selector", "changed-workflow"]
)
def test_workflow_bootstrap_rejects_untrusted_selector(
    tmp_path: Path, origin: str, change: str
) -> None:
    """The candidate cannot opt into documentation validation through code."""
    basis = origin
    if change != "first-rollout":
        _write(SELECTOR, TRUSTED_SELECTOR)
        basis = _commit()
    if change == "changed-workflow":
        _write(".github/workflows/ci.yml", "Changed workflow.\n")
    else:
        _write(SELECTOR, UNTRUSTED_SELECTOR)
    candidate = _commit()

    result, output = _bootstrap(tmp_path, basis, candidate)

    assert result.returncode == 0, result.stderr
    assert output.read_text().splitlines() == [
        "route=ordinary",
        f"base={basis}",
        f"candidate={candidate}",
    ]
    assert not (tmp_path / "trusted-ci-docs-preflight.py").exists()


def test_workflow_bootstrap_runs_the_basis_selector_in_isolated_python(
    tmp_path: Path, origin: str
) -> None:
    """Candidate modules cannot override the bootstrap or selector's imports."""
    assert _git("rev-parse", "HEAD") == origin
    _write(SELECTOR, TRUSTED_SELECTOR)
    basis = _commit()
    _write("json.py", "raise RuntimeError('candidate module was loaded')\n")
    _write(DOC, CHANGES)
    candidate = _commit()

    result, output = _bootstrap(tmp_path, basis, candidate)

    assert result.returncode == 0, result.stderr
    assert output.read_text().splitlines() == ["trusted-selector-executed=true"]
    assert (tmp_path / "trusted-ci-docs-preflight.py").read_text() == (
        TRUSTED_SELECTOR
    )


def test_workflow_bootstrap_dispatches_only_the_ordinary_route(
    tmp_path: Path, origin: str
) -> None:
    """A full manual run never executes a docs classification selector."""
    assert _git("rev-parse", "HEAD") == origin
    _write(SELECTOR, UNTRUSTED_SELECTOR)
    candidate = _commit()

    result, output = _bootstrap(
        tmp_path, candidate, candidate, event="workflow_dispatch"
    )

    assert result.returncode == 0, result.stderr
    assert output.read_text().splitlines() == [
        "route=ordinary",
        f"base={candidate}",
        f"candidate={candidate}",
    ]


@pytest.mark.parametrize(
    "basis", ["0" * 40, "f" * 40], ids=["malformed", "missing"]
)
def test_workflow_bootstrap_rejects_invalid_or_unavailable_basis(
    tmp_path: Path, origin: str, basis: str
) -> None:
    """An invalid required endpoint cannot produce an ordinary success."""
    result, output = _bootstrap(tmp_path, basis, origin)

    assert result.returncode != 0
    assert not output.exists()
