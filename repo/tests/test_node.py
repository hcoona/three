"""Check Node suite selection independently of the reported Vitest results."""

import json
import subprocess
from pathlib import Path

import pytest

from repo.scripts import ci, node


def test_workspace_required_for_unselected_tests(git_worktree: Path) -> None:
    root = git_worktree
    assert not node.required(root)
    suite = root / "Shop/Parser/tests"
    suite.mkdir(parents=True)
    (suite / "order.test.ts.snap").touch()
    assert not node.required(root)
    (suite / "order.test.ts").touch()
    assert node.required(root)
    with pytest.raises(ValueError, match="pnpm-workspace"):
        node.verify(root, root.parent, ci.Verdict(), "26.0.0", {})


def test_missing_and_corrupt_node_evidence(tmp_path: Path) -> None:
    report = tmp_path / "results.json"
    with pytest.raises(ValueError, match=r"Cannot read .*results.json"):
        node.read_json(report)
    report.write_bytes(b"{")
    with pytest.raises(ValueError, match=r"Invalid JSON in .*results.json"):
        node.read_json(report)
    with pytest.raises(ValueError, match="pnpm list"):
        node.decode(b"not json", "pnpm list")


def test_mise_node_targets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def inventory(versions: list[str]) -> bytes:
        return json.dumps([{"version": v} for v in versions]).encode()

    matrix = ["22.22.2", "24.22.1", "26.15.0"]
    for values in ([], ["26"], ["26.15.0", "26.15.0"], matrix):
        data = inventory(values)
        monkeypatch.setattr(
            subprocess, "check_output", lambda *_, data=data, **kw: data
        )
        if values == matrix:
            assert node.versions(tmp_path) == matrix
        else:
            with pytest.raises(ValueError):
                node.versions(tmp_path)


def test_node_members(tmp_path: Path) -> None:
    member = tmp_path / "nested package"
    data = [{"path": str(tmp_path)}, {"path": str(member)}]
    assert node.members(tmp_path, data) == [member]
    for invalid in ([], {}, [*data, {}], [*data, data[-1]], [{"path": "/"}]):
        with pytest.raises(ValueError):
            node.members(tmp_path, invalid)


@pytest.mark.parametrize("fault", ["omitted", "skipped", "failed", "duplicate", "ok"])
def test_vitest_cases(tmp_path: Path, fault: str) -> None:
    owner = tmp_path / "reader"
    first = owner / "tests/a.test.ts"
    second = owner / "tests/b.test.ts"
    selection = [
        {"file": str(path), "name": "group > read"} for path in (first, second)
    ]
    result: dict = {
        "success": fault != "failed",
        "testResults": [
            {
                "name": str(path),
                "status": "passed",
                "assertionResults": [
                    {"ancestorTitles": ["group"], "title": "read", "status": "passed"}
                ],
            }
            for path in (first, second)
        ],
    }
    rows = result["testResults"]
    if fault == "omitted":
        rows[1] = rows[0]
    elif fault in ("skipped", "failed"):
        status = "pending" if fault == "skipped" else fault
        rows[1]["assertionResults"][0]["status"] = status
    elif fault == "duplicate":
        selection.append(selection[-1])

    verdict = ci.Verdict()
    verdict.select("reader", node.selected_cases(owner, selection)[1])
    node.compare(owner, selection, result, verdict, "reader")
    assert bool(verdict.failures) == (fault == "failed")
    assert bool(verdict.gaps) == (fault in {"omitted", "skipped", "duplicate"})
    if fault in ("omitted", "skipped"):
        assert any("b.test.ts" in gap for gap in verdict.gaps)


def test_unselected_member_is_a_gap(git_worktree: Path) -> None:
    root = git_worktree
    (root / "pnpm-workspace.yaml").touch()
    (root / "tests").mkdir()
    (root / "tests/extra.spec.mjs").touch()
    (root / "node_modules").mkdir()
    (root / "node_modules/ignored.test.js").touch()
    (root / ".gitignore").write_text("node_modules/\n")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    assert node.test_files(root) == {root / "tests/extra.spec.mjs"}


def test_unlisted_file_survives_duplicate_pass(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = git_worktree
    (root / "pnpm-workspace.yaml").write_text("packages: [reader]\n")
    owner = root / "reader"
    tests = owner / "tests"
    tests.mkdir(parents=True)
    included = tests / "example.test.ts"
    included.touch()
    (tests / "excluded.test.ts").touch()
    (owner / "package.json").write_text(
        '{"scripts":{"test":"vitest run","typecheck":"tsgo --noEmit"}}'
    )
    calls: list[list[str]] = []

    def fake(command: list[str], **kwargs) -> subprocess.CompletedProcess:
        calls.append(command)
        if "--no-static-parse" in command:
            listing = [{"file": str(included), "name": "first"}]
            Path(command[-1].split("=", 1)[1]).write_text(json.dumps(listing))
        if "--reporter=json" in command:
            passed = {"title": "first", "ancestorTitles": [], "status": "passed"}
            file = {
                "name": str(included),
                "assertionResults": [passed, passed],
                "status": "passed",
            }
            data = {"success": True, "testResults": [file]}
            Path(command[-1].split("=", 1)[1]).write_text(json.dumps(data))
        if "typecheck" in command:
            assert "--listFiles" in command
            return subprocess.CompletedProcess(command, 1, stdout=str(included))
        return subprocess.CompletedProcess(command, 0)

    def output(command: list[str], **kwargs) -> bytes:
        assert command[:3] == ["pnpm", "-r", "list"]
        return json.dumps([{"path": str(owner)}]).encode()

    files = node.test_files(root)
    monkeypatch.setattr(node, "test_files", lambda _: files)
    monkeypatch.setattr(subprocess, "run", fake)
    monkeypatch.setattr(subprocess, "check_output", output)
    verdict = ci.Verdict()
    node.verify(root, tmp_path / "reports", verdict, "26.0.0", {})
    assert ["pnpm", "install", "--frozen-lockfile"] in calls
    assert verdict.failures == {"node 26.0.0 reader typecheck"}
    assert verdict.gaps == {
        "node 26.0.0 selection reader/tests/excluded.test.ts",
        "node 26.0.0 reader typecheck tests/excluded.test.ts",
    }


def test_types_require_actual_compiler_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    regular = tmp_path / "regular.test.ts"
    script = tmp_path / "dynamic.test.mjs"
    regular.write_text("export {}")
    script.write_text("export {}")
    files = {regular, script}

    def run(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, stdout=str(script))

    monkeypatch.setattr(subprocess, "run", run)
    verdict = ci.Verdict()
    node.check_types(tmp_path, files, verdict, "types", {})
    assert verdict.gaps == {"types regular.test.ts", "types unchecked dynamic.test.mjs"}
    script.write_text("// @ts-check\nexport {}")
    clean = ci.Verdict()
    node.check_types(tmp_path, {script}, clean, "types", {})
    assert clean.finish() == 0


def test_node_checks_keep_the_selected_revision(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = git_worktree
    (root / "input").write_text("committed")
    ci.git(root, "add", "input")
    ci.git(
        root,
        "-c",
        "user.name=CI",
        "-c",
        "user.email=ci@example.invalid",
        "commit",
        "-qm",
        "test: Select the Node Inputs",
    )
    revision = ci.git(root, "rev-parse", "HEAD")

    attempts = []

    def mutate(checkout: Path, work: Path, verdict: ci.Verdict, version, env) -> None:
        assert env["VERSION"] == version
        attempts.append(version)
        assert not checkout.samefile(root)
        assert ci.git(checkout, "rev-parse", "HEAD") == revision
        assert (checkout / "input").read_text() == "committed"
        if version == "22.0.0":
            (checkout / "input").write_text("changed by a pack hook")

    monkeypatch.setattr(node, "versions", lambda _: ["22.0.0", "26.0.0"])
    monkeypatch.setattr(node, "environment", lambda _, v: {"VERSION": v})
    monkeypatch.setattr(node, "verify", mutate)
    verdict = ci.Verdict()
    ci.node_suites(root, tmp_path / "work", verdict)
    assert attempts == ["22.0.0", "26.0.0"]
    assert verdict.gaps == {"node 22.0.0"}
    assert (root / "input").read_text() == "committed"


def test_vitest_rejects_unrecognized_shapes(tmp_path: Path) -> None:
    file = str(tmp_path / "tests/one.test.js")
    for listing, report in [
        ({"file": file}, {}),
        ([{"file": file}], {}),
        ([{"file": file, "name": "a"}], {"success": True}),
        ([{"file": str(tmp_path.parent / "elsewhere"), "name": "a"}], {}),
    ]:
        with pytest.raises(ValueError):
            node.compare(tmp_path, listing, report, ci.Verdict(), "test")
