"""Check Node suite selection independently of the reported Vitest results."""

import json
import subprocess
from pathlib import Path

import pytest

from repo.scripts import ci, node
from scopes.eng.tests.test_node_execution import VERSION, calls, git, member, programs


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
        node.verify(
            root, root.parent, ci.Verdict(), "26.0.0", {}, tool=None, request={}
        )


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


@pytest.mark.parametrize("nested", [True, False])
def test_vitest_binding_uses_the_leaf_title(tmp_path: Path, nested: bool) -> None:
    owner = tmp_path / "scopes/tests"
    file = str(owner / "tests/read.test.ts")
    listing = [dict(file=file, name="neighbor > read")]
    assertion = dict(
        title="read" if nested else "neighbor > read",
        ancestorTitles=["neighbor"] if nested else [],
        status="passed",
    )
    report = dict(
        success=True,
        testResults=[dict(name=file, status="passed", assertionResults=[assertion])],
    )
    route = dict(
        owner="scopes/tests",
        id="READ-001",
        test="scopes/tests/tests/read.test.ts",
        witness="read",
    )
    job = ci.Verdict(routes=[route], node_versions=["22"])
    job.expansion.members["22"] = ["scopes/tests"]
    suite = "node 22 scopes/tests test"
    job.select(suite, node.selected_cases(owner, listing)[1])
    node.compare(owner, listing, report, job, suite)
    assert not job.gaps and not job.failures
    job.bind()
    assert bool(job.requirements[0]["checks"]) == nested
    assert bool(job.gaps) != nested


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
    tmp_path: Path,
    git_worktree: Path,
    eng_assembly: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = git_worktree
    owner = member(root, ["typecheck", "test"])
    (owner / "tests/excluded.test.ts").touch()
    revision = commit_workspace(root)
    env = programs(tmp_path, fault="types")
    monkeypatch.setattr(node, "versions", lambda _: [VERSION])
    monkeypatch.setattr(node, "environment", lambda *_: env)
    verdict = ci.Verdict(tools={"pnpm": "12.0.0"})
    ci.node_suites(
        root,
        tmp_path / "work",
        verdict,
        request={"attempt": "frozen", "candidate": revision},
        tool=(eng_assembly, ci.build_info(eng_assembly)),
    )
    commands = [[name, *args] for _, _, name, args in calls(tmp_path)]
    assert ["pnpm", "install", "--frozen-lockfile"] in commands
    assert ["pnpm", "run", "typecheck", "--listFiles", "--pretty", "false"] in commands
    assert any(
        c[:5] == ["pnpm", "exec", "vitest", "list", "--no-static-parse"]
        for c in commands
    )
    assert verdict.outcomes["node 26.0.0 reader test"] == {
        "example.test.ts::first": ["passed"]
    }
    assert verdict.failures == {
        "node 26.0.0 reader typecheck",
        "eng node 26.0.0 reader typecheck",
    }
    assert verdict.gaps == {
        "node 26.0.0 selection reader/tests/excluded.test.ts",
        "node 26.0.0 reader typecheck tests/excluded.test.ts",
    }


def test_types_require_actual_compiler_inputs(tmp_path: Path) -> None:
    regular = tmp_path / "regular.test.ts"
    script = tmp_path / "dynamic.test.mjs"
    regular.write_text("export {}")
    script.write_text("export {}")
    files = {regular, script}

    verdict = ci.Verdict()
    node.check_types(tmp_path, files, verdict, "types", str(script))
    assert verdict.gaps == {"types regular.test.ts", "types unchecked dynamic.test.mjs"}
    script.write_text("// @ts-check\nexport {}")
    clean = ci.Verdict()
    node.check_types(tmp_path, {script}, clean, "types", str(script))
    assert clean.finish() == 0


def commit_workspace(root: Path) -> str:
    git(root, "add", ".")
    git(root, "commit", "-qm", "test: Select the Node Inputs")
    return git(root, "rev-parse", "HEAD")


def test_node_checks_keep_the_selected_revision(
    git_worktree: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    eng_assembly: Path,
) -> None:
    root = git_worktree
    # Preserve the dirty-clone control at the real process boundary.
    member(root, ["build"])
    (root / "reader/tests/example.test.ts").unlink()
    revision = commit_workspace(root)
    versions = ["22.0.0", "26.0.0"]
    monkeypatch.setattr(node, "versions", lambda _: versions)
    monkeypatch.setattr(
        node, "environment", lambda _, v: programs(tmp_path, v, "dirty")
    )
    verdict = ci.Verdict(tools={"pnpm": "12.0.0"})
    ci.node_suites(
        root,
        tmp_path / "work",
        verdict,
        tool=(eng_assembly, ci.build_info(eng_assembly)),
        request={"attempt": "versions", "candidate": revision},
    )
    attempts = [
        (v, Path(path).parent)
        for v, path, _, args in calls(tmp_path)
        if args == ["run", "build"]
    ]
    assert [v for v, _ in attempts] == versions
    assert len({clone for _, clone in attempts}) == 2
    for version, checkout in attempts:
        assert not checkout.samefile(root)
        assert git(checkout, "rev-parse", "HEAD") == revision
        assert (checkout / "input").read_text() == (
            "changed by a pack hook" if version == "22.0.0" else "committed"
        )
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
