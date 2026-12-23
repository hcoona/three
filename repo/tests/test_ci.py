"""Exercise CI-001 to CI-003 on local merges and native runner observations."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from repo.scripts import acceptance, bootstrap, ci, dotnet_setup, trx
from repo.tests.worktrees import copy_working_files

ROOT = Path(__file__).resolve().parents[2]


def commit(root: Path, tree: str, message: bytes, *parents: str) -> str:
    return (
        subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=CI",
                "-c",
                "user.email=ci@example.invalid",
                "commit-tree",
                tree,
                *(arg for parent in parents for arg in ("-p", parent)),
            ],
            cwd=root,
            input=message,
        )
        .decode()
        .strip()
    )


@pytest.mark.parametrize("format_name", ["sha1", "sha256"])
def test_merge_messages(git_worktree: Path, tmp_path: Path, format_name: str) -> None:
    root = git_worktree / "pull request"
    subprocess.run(
        ["git", "init", "-q", f"--object-format={format_name}", root], check=True
    )
    # Even --no-dev checks the locked workspace, including member metadata.
    copy_working_files(
        ROOT,
        root,
        "hk.pkl",
        ":(glob)**/pyproject.toml",
        "uv.lock",
        ".gitignore",
        "repo/scripts",
    )
    ci.git(root, "add", ".")
    tree = ci.git(root, "write-tree").decode().strip()
    shared = commit(root, tree, b"excluded shared ancestor")
    base = commit(root, tree, b"excluded target commit", shared)
    bad = commit(root, tree, b"missing prefix", shared)
    wrong_title = commit(root, tree, b"fix: correct the Title", bad)
    valid = "fix: Check the Entire Message\n\n原文\r\nLast line".encode()
    head = commit(root, tree, valid, wrong_title)
    merge = commit(root, tree, b"excluded merge message", base, head)
    ci.git(root, "switch", "-q", "--detach", merge)
    ci.check_checkout(root, merge)
    # All commits share a tree. Only the requested merge supplies the candidate.
    with pytest.raises(ValueError, match="HEAD"):
        ci.check_checkout(root, head)
    with pytest.raises(ValueError, match="parents"):
        ci.incoming(root, head, base)
    commits, complete = ci.incoming(root, base, head)
    assert complete
    assert sorted(commits) == sorted([bad, wrong_title, head])
    verdict = ci.Verdict()
    path = tmp_path / "saved message"
    ci.messages(root, path, [bad, wrong_title, head], verdict)
    assert path.read_bytes() == valid
    assert verdict.failures == {f"message {bad}", f"message {wrong_title}"}
    assert not verdict.gaps
    assert verdict.finish() == 1

    (root / "new file").touch()
    with pytest.raises(ValueError, match="local changes"):
        ci.check_checkout(root, merge)


def test_empty_and_shallow_history(git_worktree: Path, tmp_path: Path) -> None:
    tree = ci.git(git_worktree, "write-tree").decode().strip()
    head = commit(git_worktree, tree, b"base already contains this commit")
    base = commit(git_worktree, tree, b"target", head)
    merge = commit(git_worktree, tree, b"merge", base, head)
    ci.git(git_worktree, "update-ref", "HEAD", merge)
    assert ci.incoming(git_worktree, base, head) == ([], True)
    shallow = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "-q", "--depth=1", git_worktree.as_uri(), shallow], check=True
    )
    assert ci.incoming(shallow, base, head) == ([], False)


@pytest.mark.parametrize("truncate_base", [False, True])
def test_partial_message_scope(
    git_worktree: Path, tmp_path: Path, truncate_base: bool
) -> None:
    tree = ci.git(git_worktree, "write-tree").decode().strip()
    root = commit(git_worktree, tree, b"root")
    base = commit(git_worktree, tree, b"base", root) if truncate_base else root
    first = commit(git_worktree, tree, b"first", root)
    head = commit(git_worktree, tree, b"head", first)
    merge = commit(git_worktree, tree, b"merge", base, head)
    ci.git(git_worktree, "update-ref", "HEAD", merge)
    shallow = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "-q", "--depth=2", git_worktree.as_uri(), shallow], check=True
    )
    # The source side stops at head. Only a complete target ancestry
    # proves that a visible source commit is new.
    expected = [] if truncate_base else [head]
    assert ci.incoming(shallow, base, head) == (expected, False)


def test_no_native_suite_is_a_gap(git_worktree: Path, tmp_path: Path) -> None:
    verdict = ci.Verdict()
    ci.native(git_worktree, tmp_path, verdict)
    assert verdict.gaps == {"native scopes/eng/tests/Eng.Tests/Eng.Tests.csproj"}


def test_two_native_suites_and_a_helper(
    git_worktree: Path, tmp_path: Path, eng_assembly: Path
) -> None:
    """Identical assembly names and test IDs must not hide a second suite."""
    root = git_worktree
    # Use the real locked test build with small, independent scenario inputs.
    copy_working_files(
        ROOT,
        root,
        "global.json",
        "scopes/eng/src",
        "scopes/eng/tests/Eng.Tests/*.csproj",
        "scopes/eng/tests/Eng.Tests/packages.lock.json",
    )
    second = root / "other group/eng"
    shutil.copytree(root / "scopes/eng", second)
    # Even with a single member, TargetFrameworks creates an outer build.
    # Its empty flags cannot identify the test runner in the inner build.
    project = second / "tests/Eng.Tests/Eng.Tests.csproj"
    content = project.read_text().replace("TargetFramework>", "TargetFrameworks>")
    content = content.replace(
        "<IsTestProject>", """<IsTestProject Condition="'$(TargetFramework)' != ''">"""
    )
    project.write_text(content)
    for owner, works in ((root / "scopes/eng", "true"), (second, "false")):
        (owner / "tests/Eng.Tests/Case.cs").write_text(
            "using Microsoft.VisualStudio.TestTools.UnitTesting;\n"
            "[TestClass] public sealed class Case {\n"
            f"    [TestMethod] public void Check() => Assert.IsTrue({works});\n"
            "}\n"
        )
    other = root / "scopes/eng/tests/Eng.Tests/Other.cs"
    other.write_text("class Other {}")
    # The same failing file moved beside its project must not go unnoticed.
    orphan = second / "tests/Uncompiled.cs"
    orphan.write_text("class Uncompiled {}")
    helper = root / "tests/Support"
    helper.mkdir(parents=True)
    (helper / "Shared.cs").write_text("public class Shared {}")
    (helper / "Support.csproj").write_text(
        '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        "<TargetFramework>net11.0</TargetFramework></PropertyGroup></Project>\n"
    )
    wrong = other.relative_to(root).as_posix()
    correct = other.with_name("Case.cs").relative_to(root).as_posix()
    verdict = ci.Verdict(
        routes=[
            {"owner": "scopes/eng", "id": key, "test": path, "witness": "Check"}
            for key, path in (("RIGHT-001", correct), ("WRONG-001", wrong))
        ]
    )
    ci.native(
        root, tmp_path / "native", verdict, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert verdict.gaps == {"C# test input other group/eng/tests/Uncompiled.cs"}
    failed = "native other group/eng/tests/Eng.Tests/Eng.Tests.csproj [net11.0]"
    (item,) = verdict.selections[failed]
    assert verdict.failures == {failed, "eng " + failed, failed + " " + item}
    assert verdict.dotnet_executions[failed]["admitted"]
    assert (
        verdict.expansion.builds["native tests/Support/Support.csproj [net11.0]"]
        == "helper"
    )
    verdict.bind()
    assert verdict.requirements[0]["checks"]
    assert not verdict.requirements[1]["checks"]
    assert f"scopes/eng WRONG-001 test {wrong}::Check" in verdict.gaps
    result = json.loads(
        verdict.save(tmp_path / "observed.json", {"attempt": "one"}).read_bytes()
    )
    suite = f"native {ci.ENG_TESTS} [net11.0]"
    (case,) = result["selected"][suite]
    assert result["nativeLocations"][suite][case] == {
        "method": "Check",
        "file": correct,
    }


def test_mtp_rows_bind_by_source_and_method(
    git_worktree: Path, tmp_path: Path, eng_assembly: Path
) -> None:
    """All three matching UIDs count, including a failing custom-named row."""
    root = git_worktree
    copy_working_files(
        ROOT,
        root,
        "global.json",
        "scopes/eng/src",
        "scopes/eng/tests/Eng.Tests/*.csproj",
        "scopes/eng/tests/Eng.Tests/packages.lock.json",
    )
    directory = (root / ci.ENG_TESTS).parent
    reader = directory / "Reader.cs"
    reader.write_text(
        """using Microsoft.VisualStudio.TestTools.UnitTesting;
[TestClass]
public sealed class Reader {
    [TestMethod]
    [DataRow(1)]
    [DataRow(2, DisplayName = "Sale price")]
    [DataRow(3, DisplayName = "Prices.Write(other)")]
    public void Read(int price) => Assert.AreNotEqual(2, price);

    [TestMethod(DisplayName = "Reader.Read")]
    public void Write() => Assert.IsTrue(true);
}
"""
    )
    (directory / "Other.cs").write_text(
        """using Microsoft.VisualStudio.TestTools.UnitTesting;
[TestClass]
public sealed class Other {
    [TestMethod] public void Read() => Assert.IsTrue(true);
}
"""
    )
    file = reader.relative_to(root).as_posix()
    job = ci.Verdict(
        routes=[
            {"owner": "scopes/eng", "id": "READ-001", "test": file, "witness": "Read"}
        ]
    )
    ci.native(
        root, tmp_path / "native", job, (eng_assembly, ci.build_info(eng_assembly))
    )
    job.bind()
    suite = f"native {ci.ENG_TESTS} [net11.0]"
    selected = job.selections[suite]
    assert len(selected) == 5 and not job.gaps
    # Get the expected IDs from the original runner listing, independently
    # of the normalized location map and without interpreting any title.
    (listing,) = (tmp_path / "native").glob("project-*/0/listing.txt")
    cases = json.loads(listing.read_bytes())["tests"]
    assert [case["uid"] for case in cases] == selected
    wanted = [
        case["uid"]
        for case in cases
        if case["type"]["typeName"] == "Reader" and case["type"]["methodName"] == "Read"
    ]
    assert len(wanted) == 3
    assert job.requirements[0]["checks"] == {suite: wanted}
    (failed,) = [case["uid"] for case in cases if case["displayName"] == "Sale price"]
    assert failed in wanted and job.outcomes[suite][failed] == ["failed"]
    assert job.failures == {suite, "eng " + suite, f"{suite} {failed}"}


def test_tlc_coverage_uses_owner_paths(
    eng_assembly: Path,
    git_worktree: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = git_worktree
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (root / "pytest.ini").write_text("[pytest]\nmarkers = tlc\n")
    for owner in ("A", "B"):
        directory = root / owner / "verification"
        directory.mkdir(parents=True)
        (directory / "Same.cfg").touch()
    # A repeated run and a generated copy do not cover the other owner.
    (root / "test_suite.py").write_text(
        "import pytest, os, json\nfrom pathlib import Path\n"
        "def test_regular(): pass\n"
        "@pytest.mark.tlc\ndef test_model(tmp_path):\n"
        "    with Path(os.environ['CI_TLC_REPORT']).open('a') as f:\n"
        "        for base in (Path.cwd()/'A', Path.cwd()/'A', tmp_path):\n"
        "            print(json.dumps([os.environ['CI_PYTEST_TICKET'],str(base/'verification/Same.cfg'),'test_suite.py::test_model']),file=f)\n"
    )
    verdict = ci.Verdict()
    ci.pytest_suites(
        root, tmp_path, verdict, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert verdict.gaps == {"TLC configuration B/verification/Same.cfg"}
    assert not verdict.failures


def test_vstest_selection_preserves_theory_rows() -> None:
    methods = ["Example.Read", "Example.Write"]
    cases = ["Example.Read", 'Example.Write(text: "a(b)")', 'Example.Write(text: "b")']
    header = "VSTest version 18.12.0 (x64)\n\nThe following Tests are available:\n"
    listed = header + "".join(f"    {case}\n" for case in cases)
    assert dotnet_setup.vstest_cases(methods, listed) == cases
    for malformed in (
        listed.replace("Tests", "Items"),
        listed + "warning\n",
        listed + "    Example.Read\n",
        listed.replace("    Example.Read\n", ""),
        listed + "    Example.Unknown\n",
    ):
        with pytest.raises(ValueError):
            dotnet_setup.vstest_cases(methods, malformed)
    verdict = ci.Verdict()
    verdict.select("xunit", cases)
    verdict.coverage("xunit", cases, [(case, "passed") for case in cases[:2]])
    assert verdict.gaps == {f"xunit {cases[2]}"}


def test_ambiguous_vstest_display_names_identify_the_method() -> None:
    header = "VSTest version 18.12.0 (x64)\n\nThe following Tests are available:\n"
    row = '    Cases.Endpoint(value: "truncated"···)\n'
    with pytest.raises(ValueError, match=r"Duplicate .*Cases\.Endpoint"):
        dotnet_setup.vstest_cases(["Cases.Endpoint"], header + row + row)


def test_deferred_vstest_rows_do_not_replace_discovery() -> None:
    verdict = ci.Verdict()
    verdict.select("suite", ["Cases.Read"])
    verdict.coverage(
        "suite",
        ["Cases.Read"],
        [("Cases.Read(a)", "passed"), ("Cases.Read(b)", "failed")],
    )
    assert verdict.gaps == {
        "suite Cases.Read",
        "suite Cases.Read(a)",
        "suite Cases.Read(b)",
    }
    assert verdict.failures == {"suite Cases.Read(b)"}


@pytest.mark.parametrize(("xunit", "key"), [(True, "testName"), (False, "testId")])
def test_native_result_identity(tmp_path: Path, xunit: bool, key: str) -> None:
    assembly = tmp_path / "test.dll"
    assembly.touch()
    names = ["Cases.First", "Cases.Second"]
    # The other TRX field cannot supply a missing identity.
    other = "testId" if xunit else "testName"
    uid = names[1 if xunit else 0]
    data = (
        f'<TestRun xmlns="{trx.NS[1:-1]}"><Results>'
        f'<UnitTestResult {key}="Cases.First" {other}="Cases.Second" executionId="run" outcome="Passed"/>'
        f'</Results><TestDefinitions><UnitTest id="{uid}" name="Cases.First"><Execution id="run"/>'
        f'<TestMethod codeBase="{assembly}"/></UnitTest></TestDefinitions>'
        '<ResultSummary outcome="Completed"><Counters total="1" passed="1" executed="1" failed="0"/></ResultSummary></TestRun>'
    ).encode()
    verdict = ci.Verdict()
    suite = "suite [net11.0]"
    verdict.select(suite, names)
    trx.project(verdict, suite, assembly, "vstest" if xunit else "mtp", names, data)
    assert not verdict.failures
    assert verdict.gaps == {"suite [net11.0] Cases.Second"}


def test_build_info_identifies_dependencies_by_relative_path(tmp_path: Path) -> None:
    assembly = tmp_path / "eng.dll"
    assembly.write_bytes(b"tool")
    (tmp_path / "Dep.dll").write_bytes(b"portable")
    runtime = tmp_path / "runtimes/linux/lib"
    runtime.mkdir(parents=True)
    (runtime / "Dep.dll").write_bytes(b"platform")
    lines = ci.build_info(assembly).splitlines()
    artifacts = {line.split("  ", 1)[1] for line in lines[1:]}
    assert artifacts == {"eng.dll", "Dep.dll", "runtimes/linux/lib/Dep.dll"}


@pytest.mark.parametrize(
    ("reports", "failures", "gaps"),
    [
        ([("b", "passed"), ("a", "passed"), ("b", "passed")], set(), set()),
        ([("a", "passed"), ("a", "passed")], set(), {"b"}),
        ([("a", "failed")], {"a"}, {"b"}),
        ([("a", "passed"), ("b", "skipped")], set(), {"b"}),
        ([("a", "passed"), ("b", "failed")], {"b"}, set()),
        ([("a", "passed"), ("a", "failed"), ("b", "passed")], {"a"}, {"a"}),
        ([("a", "passed"), ("c", "passed")], set(), {"b", "c"}),
        ([("a", "passed"), ("b", "passed"), ("c", "passed")], set(), {"c"}),
        ([("a", "passed"), ("b", "passed"), ("c", "failed")], {"c"}, {"c"}),
    ],
)
def test_coverage(
    reports: list[tuple[str, str]],
    failures: set[str],
    gaps: set[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    verdict = ci.Verdict()
    verdict.select("suite", ["a", "b"])
    verdict.coverage("suite", ["a", "b"], reports)
    reported = len({item for item, _ in reports})
    assert f"2 expected items, {reported} reported" in capsys.readouterr().out
    assert verdict.failures == {f"suite {item}" for item in failures}
    assert verdict.gaps == {f"suite {item}" for item in gaps}
    assert verdict.finish() == int(bool(failures or gaps))


def worker_checkout(root: Path) -> None:
    copy_working_files(
        ROOT,
        root,
        "repo/scripts",
        "repo/tests/__init__.py",
        "repo/tests/worktrees.py",
        "repo/tests/ci_pytest.py",
        "global.json",
        "scopes/eng/src",
    )
    (root / "pytest.ini").write_text(
        "[pytest]\naddopts = -p repo.tests.worktrees\nmarkers = tlc\n"
    )
    (root / "test_probe.py").write_text(
        """import subprocess
from pathlib import Path

import pytest


def use(name, entry):
    assert b"eng verify catalog" in subprocess.check_output(["dotnet", entry, "--help"])
    Path(name).write_text(str(entry))


def test_repository(eng_assembly):
    use("first", eng_assembly)
    if Path("change").exists():
        # Whitespace leaves the file valid but changes the selected payload.
        deps = eng_assembly.with_suffix(".deps.json")
        deps.write_bytes(deps.read_bytes() + b" ")


@pytest.mark.tlc
def test_model(eng_assembly):
    use("second", eng_assembly)


def test_independent():
    Path("independent").touch()
"""
    )


def test_completed_build_is_not_a_selection(
    git_worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CI-002: neither a warm developer record nor exit zero supplies a job tool."""
    root = git_worktree
    worker_checkout(root)
    cache = tmp_path / "cache"
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache))
    monkeypatch.setenv("MISE_ORIGINAL_CWD", str(root))
    env = ci.worker_environment()
    user = [sys.executable, "-m", "repo.scripts", "--", "--help"]
    subprocess.run(user, cwd=root, env=env, check=True)
    (cached,) = (cache / "eng").rglob("eng.dll")
    assert cached.parents[1].name == bootstrap.input_key(root, tmp_path, env)

    attempts = []
    run = subprocess.run

    def observe(command, **kwargs):
        if command[:2] == ["dotnet", "build"]:
            attempts.append(command[command.index("--output") + 1] / "eng.dll")
        return run(command, **kwargs)

    monkeypatch.setattr(subprocess, "run", observe)
    first, second = root / "first", root / "second"

    def job(name: str) -> dict:
        work = tmp_path / name
        work.mkdir()
        verdict = ci.Verdict()
        ci.check_python(root, work, verdict)
        assert attempts == [work / ci.ENG_ENTRY]
        attempts.clear()
        report = verdict.save(tmp_path / f"{name}.json", {"attempt": name})
        result = json.loads(report.read_bytes())
        assert result["outcomes"]["repository"][
            "test_probe.py::test_independent call"
        ] == ["passed"]
        assert (root / "independent").is_file()
        (root / "independent").unlink()
        return result

    successful = job("complete")
    assert not successful["failures"] and not successful["gaps"]
    assert (
        first.read_text()
        == second.read_text()
        == str(tmp_path / "complete" / ci.ENG_ENTRY)
    )
    assert first.read_text() != str(cached)
    first.unlink()
    second.unlink()

    (root / "Directory.Build.targets").write_text(
        '<Project><Target Name="Drop" AfterTargets="Build">'
        '<Delete Files="$(TargetDir)Tomlyn.dll" /></Target></Project>'
    )
    incomplete = job("incomplete")
    assert not first.exists() and not second.exists()
    assert not (tmp_path / "incomplete/eng.ready").exists()
    assert "eng build" not in incomplete["inputs"]
    assert {"eng build", "eng build repository", "eng build models"} <= set(
        incomplete["gaps"]
    )
    assert "eng build" not in incomplete["failures"]
    assert incomplete["exits"]["eng build"] == 0


def test_one_eng_build_serves_both_workers(git_worktree: Path, tmp_path: Path) -> None:
    """ENG-004 / CI-002: one attempt, two real pytest processes."""
    root = git_worktree
    worker_checkout(root)
    project = root / "scopes/eng/src/eng.csproj"
    project.write_text(
        project.read_text().replace(
            "</Project>",
            """    <Target Name="RecordBuild" AfterTargets="Build">
        <WriteLinesToFile File="attempts.txt" Lines="$(TargetPath)" Overwrite="false" />
        <Error Condition="Exists('stop')" Text="Stopped after producing the CLI." />
        <Error Condition="'$(CI_TLC_REPORT)$(CI_ENG_LOG)$(CI_PYTEST_REPORT)' != ''"
               Text="Worker-specific build environment." />
    </Target>
</Project>""",
        )
    )
    # Only the child gets stale destinations. The parent still needs its
    # own report path for the call phase, before fixture teardown.
    stale = tmp_path / "other-job"
    env = os.environ.copy()
    for name in ("CI_TLC_REPORT", "CI_ENG_LOG", "CI_PYTEST_REPORT"):
        env[name] = str(stale)

    def run(code: int, reason: str = "") -> list[str]:
        result = subprocess.run(
            [sys.executable, "-m", "repo.scripts", "test-python"],
            cwd=root,
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        assert result.returncode == code, result.stdout
        assert reason in result.stdout, result.stdout
        assert not stale.exists()
        assert (root / "independent").is_file()
        (root / "independent").unlink()
        return project.with_name("attempts.txt").read_text().splitlines()

    first, second = root / "first", root / "second"
    attempts = run(0)
    assert attempts == [first.read_text()] == [second.read_text()]
    first.unlink()
    second.unlink()
    (root / "change").touch()
    assert len(run(1, "Selected CLI path or payload changed before use.")) == 2
    assert first.is_file() and not second.exists()
    (root / "change").unlink()
    first.unlink()

    # A successful write followed by a failed build is not a selection.
    project.with_name("stop").touch()
    attempts = run(1, "Stopped after producing the CLI.")
    assert len(set(attempts)) == len(attempts) == 3
    assert not first.exists() and not second.exists()


def test_worker_rejects_unavailable_or_relocated_cli(tmp_path: Path) -> None:
    entry = tmp_path / ci.ENG_ENTRY
    entry.parent.mkdir(parents=True)
    entry.write_bytes(b"tool")
    log = tmp_path / "worker.log"
    with pytest.raises(FileNotFoundError):
        ci.worker_eng(log)
    ready = tmp_path / "eng.ready"
    ready.write_text(ci.build_info(entry).replace(str(entry), "another/eng.dll"))
    with pytest.raises(ValueError, match="path or payload"):
        ci.worker_eng(log)
    ready.write_text(ci.build_info(entry))
    entry.unlink()
    with pytest.raises(FileNotFoundError):
        ci.worker_eng(tmp_path / "other.log")


def test_eng_payload_survives_cleanup(tmp_path: Path) -> None:
    assembly = tmp_path / "eng.dll"
    assembly.write_bytes(b"reader")
    build = ci.build_info(assembly)
    payload = ci.eng_payload(build)
    assert len(payload) == 1 and payload[0].endswith("  eng.dll")
    assembly.write_bytes(b"changed rule")
    assert ci.eng_payload(ci.build_info(assembly)) != payload
    with pytest.raises(ValueError, match="digest"):
        ci.eng_payload(build.splitlines()[0])
    with pytest.raises(ValueError, match="payload"):
        ci.eng_payload(build + "\n" + payload[0])
    verdict = ci.Verdict()
    verdict.inputs["eng build repository"] = payload
    assembly.unlink()
    report = verdict.save(tmp_path / "evidence.json", {"attempt": "local"})
    assert json.loads(report.read_bytes())["inputs"]["eng build repository"] == payload


def test_attempt_evidence_is_fresh(tmp_path: Path) -> None:
    report = tmp_path / "result.json"
    verdict = ci.Verdict()
    verdict.select("app", ["open", "save"])
    verdict.exit("app", 1)
    verdict.coverage("app", ["open", "save"], [("open", "failed"), ("open", "passed")])
    request = {"candidate": "current", "attempt": "2", "base": "A", "head": "B"}
    assert verdict.save(report, request) == report
    result = json.loads(report.read_bytes())
    assert result["request"] == request
    assert result["gaps"] == ["app open", "app save"]
    assert result["failures"] == ["app", "app open"]
    assert result["selected"]["app"] == ["open", "save"]
    assert result["outcomes"]["app"] == {"open": ["failed", "passed"]}
    assert result["exits"]["app"] == 1
    with pytest.raises(FileExistsError):
        ci.Verdict().save(report, {"attempt": "3"})
    assert json.loads(report.read_bytes()) == result


def test_review_includes_the_old_path_and_new_gate(git_worktree: Path) -> None:
    root = git_worktree
    (root / "tests").mkdir()
    old = root / "tests/test_outcome.py"
    old.write_text("def test_save(): pass")
    ci.git(root, "add", ".")
    original = commit(root, ci.git(root, "write-tree").decode().strip(), b"base")
    ci.git(root, "update-ref", "HEAD", original)
    old.rename(root / "helper.py")
    (root / "hk.pkl").touch()
    review = ci.review_scope(root, "HEAD")
    assert review["deleted"] == ["tests/test_outcome.py"]
    assert review["criteria"] == ["tests/test_outcome.py"]
    assert review["automation"] == ["hk.pkl"]
    assert not any(ci.review_scope(root, original, original).values())


@pytest.mark.parametrize("missing", ["ci", "node_execution"])
def test_review_shows_an_unavailable_driver(git_worktree: Path, missing: str) -> None:
    root = git_worktree
    copy_working_files(ROOT, root, "repo/scripts")
    ci.git(root, "add", ".")
    base = commit(root, ci.git(root, "write-tree").decode().strip(), b"base")
    ci.git(root, "update-ref", "HEAD", base)
    old = f"repo/scripts/{missing}.py"
    new = "repo/scripts/replacement.py"
    (root / old).rename(root / new)

    command = [sys.executable, "-E", "-S", "-B", "-m", "repo.scripts"]
    args = [*command, "review-scope", "--base"]
    scope = json.loads(subprocess.check_output([*args, base], cwd=root))
    assert scope == ci.review_scope(root, base)
    assert scope["deleted"] == [old]
    assert scope["automation"] == sorted([old, new])
    unknown = subprocess.run([*args, "no-such-base"], cwd=root, capture_output=True)
    assert unknown.returncode and not unknown.stdout

    # An available review is not a successful package check.
    failed = subprocess.run([*command, "script-policy"], cwd=root, capture_output=True)
    assert failed.returncode and not failed.stdout and missing.encode() in failed.stderr


def test_review_shows_locked_inputs(git_worktree: Path) -> None:
    """PLATFORM-001: a new tool or package graph needs no manifest edit."""
    root = git_worktree
    copy_working_files(ROOT, root, "repo/scripts")
    (root / "mise.lock").write_text('[[tools.hk]]\nversion = "2.16.0"\n')
    ci.git(root, "add", ".")
    base = commit(root, ci.git(root, "write-tree").decode().strip(), b"base")
    ci.git(root, "update-ref", "HEAD", base)
    (root / "mise.lock").write_text('[[tools.hk]]\nversion = "2.18.0"\n')
    command = [sys.executable, "-E", "-S", "-B", "-m", "repo.scripts"]
    args = [*command, "review-scope", "--base", base]
    review = json.loads(subprocess.check_output(args, cwd=root))
    assert review["automation"] == ["mise.lock"]
    assert review["guidance"] == [
        "repo/docs/02-architecture/engineering-platform.md#where-to-add-behavior"
    ]

    others = [
        ".config/dotnet-tools.json",
        "NuGet.Config",
        "pnpm-workspace.yaml",
        "scopes/Orders/example/pnpm-lock.yaml",
        "scopes/Orders/.mise/locks/npm-clock/1.0.0/aube-lock.yaml",
        "scopes/Orders/src/packages.lock.json",
        "scopes/Orders/src/packages.Orders.Data.lock.json",
        "scopes/Orders/tests/uv.lock",
        "scopes/Clock/Gemfile",
        "scopes/Clock/Gemfile.lock",
        "scopes/Clock/Rakefile",
        "scopes/Clock/clock.gemspec",
        "scopes/Clock/.bundle/config",
        "scopes/Clock/.rspec",
        "scopes/Clock/.standard.yml",
    ]
    for name in [*others, "order.lock"]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    local = json.loads(subprocess.check_output(args, cwd=root))
    assert local["automation"] == sorted(["mise.lock", *others])
    assert local["criteria"] == ["scopes/Orders/tests/uv.lock"]
    ci.git(root, "add", ".")
    head = commit(root, ci.git(root, "write-tree").decode().strip(), b"locks", base)
    inventory = {}
    assert ci.review_scope(root, base, head, inventory=inventory) == local
    assert inventory == {
        "mise.lock": "M",
        "order.lock": "A",
        **dict.fromkeys(others, "A"),
    }


def test_review_recalls_imports_on_a_move(git_worktree: Path) -> None:
    root = git_worktree
    prior = root / "Directory.Packages.props"
    prior.touch()
    ci.git(root, "add", ".")
    base = commit(root, ci.git(root, "write-tree").decode().strip(), b"base")
    ci.git(root, "update-ref", "HEAD", base)
    expected = [
        "repo/docs/02-architecture/repository-layout.md#msbuild-imports",
        "repo/verification/component-layout.md#shared-properties-and-package-versions",
        "repo/docs/02-architecture/engineering-platform.md#where-to-add-behavior",
    ]
    for link in expected:
        path, anchor = link.split("#")
        assert acceptance.has_heading(ROOT / path, anchor)
    assert "guidance" not in ci.review_scope(root, base)
    prior.unlink()
    assert ci.review_scope(root, base)["guidance"] == expected
    prior.touch()
    for name in (
        "Directory.Build.props",
        "Build.targets",
        "App.csproj",
        "repoCatalog.pkl",
    ):
        (root / name).touch()
        assert ci.review_scope(root, base)["guidance"] == expected
        (root / name).unlink()


def test_reader_changes_trigger_engineering_review(git_worktree: Path) -> None:
    root = git_worktree
    path = root / "scopes/eng/src/Ownership.cs"
    path.parent.mkdir(parents=True)
    path.touch()
    ci.git(root, "add", ".")
    base = commit(root, ci.git(root, "write-tree").decode().strip(), b"reader")
    ci.git(root, "update-ref", "HEAD", base)
    path.write_text("// A rule changed without a catalog change.\n")
    review = ci.review_scope(root, base)
    assert review["automation"] == ["scopes/eng/src/Ownership.cs"]
    assert review["guidance"] == [
        "repo/docs/02-architecture/engineering-platform.md#where-to-add-behavior"
    ]
    path.unlink()
    assert ci.review_scope(root, base)["automation"] == ["scopes/eng/src/Ownership.cs"]


def test_route_binds_exact_case_and_model_observation() -> None:
    verdict = ci.Verdict()
    route = {
        "id": "RULE-001",
        "owner": "Shop",
        "test": "Shop/tests/test_match.py",
        "witness": "test_price",
        "config": "Shop/verification/Same.cfg",
    }
    verdict.routes = [
        route,
        {"owner": "Shop", "id": "RULE-002", "manual": "review wording"},
    ]
    correct = "test_match.py::Suite::test_price[2] call"
    other = "test_match.py::Suite::test_price_in_dollars call"
    suite = "python Shop/tests"
    verdict.select(suite, [other])
    verdict.select("repository", ["Else/tests/" + correct])
    verdict.coverage(suite, [other], [(other, "passed")])
    verdict.coverage(
        "repository", ["Else/tests/" + correct], [("Else/tests/" + correct, "passed")]
    )
    verdict.bind()
    assert verdict.gaps == {
        "Shop RULE-001 test Shop/tests/test_match.py::test_price",
        "Shop RULE-001 model Shop/verification/Same.cfg",
    }
    assert not verdict.requirements[1]["checks"]

    ready = ci.Verdict(routes=[route])
    ready.select(suite, [other, correct])
    ready.select("models", ["test_model.py::test_tlc call"])
    ready.coverage(suite, [other, correct], [(other, "passed"), (correct, "failed")])
    ready.model_cases[route["config"]] = [("models", "test_model.py::test_tlc call")]
    ready.coverage(
        "models",
        ["test_model.py::test_tlc call"],
        [("test_model.py::test_tlc call", "passed")],
    )
    ready.bind()
    assert ready.requirements[0]["checks"] == {suite: [correct]}
    assert ready.requirements[0]["modelChecks"] == {
        "models": ["test_model.py::test_tlc call"]
    }
    assert ready.failures == {f"{suite} {correct}"}
    assert not ready.gaps


def test_route_requires_each_node_runtime() -> None:
    route = {
        "id": "APP-001",
        "owner": "Store",
        "test": "Store/tests/api.test.ts",
        "witness": "reads",
    }
    verdict = ci.Verdict(routes=[route])
    verdict.node_versions = ["22.0.0", "24.0.0"]
    for version, title in zip(verdict.node_versions, ["reads", "writes"], strict=True):
        verdict.expansion.members[version] = ["Store"]
        name = f"node {version} Store test"
        case = f"api.test.ts::API > {title}"
        verdict.node_titles[name] = {case: title}
        verdict.select(name, [case])
        verdict.coverage(name, [case], [(case, "passed")])
    verdict.bind()
    assert verdict.gaps == {
        "Store APP-001 test Store/tests/api.test.ts::reads [24.0.0]"
    }


def test_route_does_not_use_another_assembly_or_an_unobserved_model() -> None:
    file = "Shop/tests/Prices/Case.cs"
    route = {
        "owner": "Shop",
        "id": "SHOP-001",
        "test": file,
        "witness": "Read",
        "config": "Shop/verification/One.cfg",
    }
    verdict = ci.Verdict(routes=[route])
    verdict.inputs["native Prices [net11.0]"] = [file]
    verdict.inputs["native Other [net11.0]"] = ["Other/tests/Case.cs"]
    for suite, case in (("Prices", "Write"), ("Other", "Read")):
        item = f"Sample.{case}(1)"
        name = f"native {suite} [net11.0]"
        verdict.native_locations[name] = {
            item: {"method": case, "file": verdict.inputs[name][0]}
        }
        verdict.select(name, [item])
        verdict.coverage(name, [item], [(item, "passed")])
    verdict.model_cases[route["config"]] = [("models", "not-reported call")]
    verdict.bind()
    assert len(verdict.gaps) == 2
    assert not verdict.requirements[0]["checks"]


def test_exit_and_required_work_are_separate() -> None:
    verdict = ci.Verdict()
    verdict.select("empty", [])
    verdict.select("failed", ["a"])
    verdict.exit("empty", 0)
    verdict.coverage("empty", [], [])
    verdict.coverage("failed", ["a"], [("a", "passed")])
    verdict.exit("failed", 1)
    with verdict.checking("missing"):
        raise FileNotFoundError()
    assert verdict.gaps == {"empty selection", "missing"}
    assert verdict.failures == {"failed"}


def test_subtest_failures_are_not_conflicting_parent_reports(
    eng_assembly: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CI-003: mixed siblings are different observations of one invocation."""
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "pytest.ini").write_text("[pytest]\nmarkers = tlc\n")
    (tmp_path / "test_reviews.py").write_text(
        """import unittest

import pytest


class Reviews(unittest.TestCase):
    def test_publication(self):
        for complete in (True, False, True):
            with self.subTest(complete=complete):
                self.assertTrue(complete)


@pytest.mark.tlc
def test_unavailable(subtests):
    with subtests.test():
        pass
    with subtests.test():
        pytest.skip("missing render")
""",
        encoding="utf-8",
    )
    verdict = ci.Verdict()
    ci.pytest_suites(
        tmp_path, tmp_path, verdict, (eng_assembly, ci.build_info(eng_assembly))
    )
    call = "test_reviews.py::Reviews::test_publication call"
    unavailable = "test_reviews.py::test_unavailable call"
    assert verdict.failures == {"pytest execution", "repository", f"repository {call}"}
    assert verdict.gaps == {f"models {unavailable}"}
    assert verdict.outcomes["repository"][call] == ["failed"]
    assert verdict.subtests["repository"][call] == {"passed": 2, "failed": 1}
    assert verdict.subtests["models"][unavailable] == {"passed": 1, "skipped": 1}
    assert len(verdict.selections["repository"]) == 3
    report = verdict.save(tmp_path / "result.json", {"attempt": "mixed"})
    assert json.loads(report.read_bytes())["subtests"] == verdict.subtests


@pytest.mark.parametrize(
    ("parents", "children", "failed", "gap"),
    [
        (["passed"], ["passed", "passed"], False, False),
        (["passed"], ["passed", "failed"], True, False),
        (["failed"], ["passed", "failed"], True, False),
        (["passed"], ["failed", "skipped"], True, True),
        (["passed"], ["inconclusive"], False, True),
        ([], ["passed"], False, True),
        ([], ["failed"], True, True),
        (["passed", "failed"], ["failed"], True, True),
    ],
)
def test_parent_phase_requires_its_own_completion(
    parents: list[str], children: list[str], failed: bool, gap: bool
) -> None:
    rows = [
        json.dumps(["review", "call", status, child])
        for child, statuses in ((False, parents), (True, children))
        for status in statuses
    ]
    for reports in (rows, reversed(rows)):
        verdict = ci.Verdict()
        verdict.select("suite", ["review call"])
        verdict.pytest_coverage("suite", ["review call"], reports)
        assert verdict.failures == ({"suite review call"} if failed else set())
        assert verdict.gaps == ({"suite review call"} if gap else set())
        assert ("review call" in verdict.outcomes["suite"]) == bool(parents)


def test_broken_pytest_rows_leave_other_observations_intact() -> None:
    verdict = ci.Verdict()
    verdict.select("suite", ["review call"])
    verdict.pytest_coverage(
        "suite",
        ["review call"],
        [
            '["review", "call", "failed", true]',
            '["review", "call", "passed"]',
            '["review", "call", "passed", false]',
            '["truncated',
        ],
    )
    assert verdict.gaps == {
        "suite invalid pytest report line 2",
        "suite invalid pytest report line 4",
    }
    assert verdict.failures == {"suite review call"}
    assert verdict.outcomes["suite"]["review call"] == ["failed"]


def test_pytest_reports(
    eng_assembly: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    monkeypatch.setenv("PYTEST_ADDOPTS", "-k example")
    (tmp_path / "test_sample.py").write_text(
        """import pytest

@pytest.mark.tlc
def test_example():
    print("Failures: simulated")

@pytest.mark.parametrize("number", [1, 2])
def test_value(number):
    if number == 2:
        pytest.skip()
""",
        encoding="utf-8",
    )
    verdict = ci.Verdict()
    ci.pytest_suites(
        tmp_path, tmp_path, verdict, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert not verdict.failures
    assert verdict.gaps == {"repository test_sample.py::test_value[2] call"}
    capture = capfd.readouterr()
    assert "Failures: simulated" not in capture.out + capture.err


def test_missing_test_root_with_two_passing_suites(
    eng_assembly: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "pytest.ini").write_text(
        "[pytest]\nmarkers = tlc\ntestpaths = present missing\n", encoding="utf-8"
    )
    (tmp_path / "present").mkdir()
    (tmp_path / "present/test_cases.py").write_text(
        "import pytest\ndef test_regular(): pass\n@pytest.mark.tlc\ndef test_model(): pass\n",
        encoding="utf-8",
    )
    verdict = ci.Verdict()
    ci.pytest_suites(
        tmp_path, tmp_path, verdict, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert not verdict.failures
    assert verdict.gaps == {"pytest selection testpaths missing"}


def test_python_suite_ownership(git_worktree: Path) -> None:
    root = git_worktree
    own = root / "Shop/Renderer/tests"
    sibling = root / "Shop/Reader/tests"
    for folder in (own, sibling):
        folder.mkdir(parents=True)
        (folder / "test_read.py").touch()
    (sibling / "pyproject.toml").write_text("[tool.ruff]\nline-length = 80\n")
    manifest = own / "pyproject.toml"
    manifest.write_text(
        '[project]\nname = "renderer-tests"\n[tool.pytest]\ntestpaths = ["."]\n'
    )
    ci.git(root, "add", ".")
    assert ci.pytest_plan(root) == {
        root: {sibling / "test_read.py"},
        own: {own / "test_read.py"},
    }
    # Removing the declaration cannot erase the suite from the expected work.
    manifest.unlink()
    assert ci.pytest_plan(root) == {
        root: {sibling / "test_read.py", own / "test_read.py"}
    }


def test_native_pytest_needs_its_own_lock(
    eng_assembly: Path,
    git_worktree: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = git_worktree
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (root / "pytest.ini").write_text("[pytest]\nmarkers = tlc\ntestpaths = tests\n")
    (root / "tests").mkdir()
    (root / "tests/test_shared.py").write_text(
        "import pytest\ndef test_basic(): pass\n@pytest.mark.tlc\ndef test_model(): pass\n"
    )
    native = root / "Renderer/tests"
    native.mkdir(parents=True)
    (native / "pyproject.toml").write_text(
        '[project]\nname = "renderer-tests"\n[tool.pytest]\ntestpaths = ["."]\n'
    )
    (native / "test_render.py").write_text("def test_render(): pass\n")
    verdict = ci.Verdict()
    ci.pytest_suites(
        root, tmp_path, verdict, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert not verdict.failures
    assert verdict.gaps == {"pytest selection Renderer/tests"}


def test_independent_selection_respects_phase_and_directory(
    eng_assembly: Path,
    git_worktree: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = git_worktree
    directory = root / "Renderer/tests"
    directory.mkdir(parents=True)
    # Use an actual locked project for both processes. This fixture
    # uses its parent environment's pytest through PYTHONPATH.
    (directory / "pyproject.toml").write_text(
        '[project]\nname = "renderer-tests"\nversion = "1"\nrequires-python = "==3.15.*"\n'
        '[tool.pytest]\ntestpaths = ["."]\n'
    )
    subprocess.run(["uv", "lock", "--offline"], cwd=directory, check=True)
    (directory / "test_render.py").write_text(
        """import json
import os
import sys
from pathlib import Path

import pytest

if Path.cwd().name == "tests":
    assert "CI_ENG_LOG" not in os.environ
    assert Path(sys.prefix) == Path(os.environ["UV_PROJECT_ENVIRONMENT"])
    with Path("observed").open("a") as output:
        print(json.dumps([sys.prefix, sys.executable, "--collect-only" in sys.argv]), file=output)

def test_ok(): pass
def test_skip(): pytest.skip("no result")
"""
    )
    (root / "pytest.ini").write_text(
        "[pytest]\nmarkers = tlc\ntestpaths = tests Renderer/tests\n"
    )
    (root / "tests").mkdir()
    (root / "tests/test_shared.py").write_text(
        "import pytest\ndef test_basic(): pass\n@pytest.mark.tlc\ndef test_model(): pass\n"
    )
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    run = subprocess.Popen
    calls = []

    def execute(command, **kwargs):
        if command[0] == "uv":
            assert command[:6] == ["uv", "run", "--locked", "--project", ".", "python"]
            assert kwargs["cwd"] == directory and "--collect-only" in command
        if kwargs.get("cwd") == directory:
            assert "VIRTUAL_ENV" not in kwargs["env"]
            calls.append(kwargs["env"]["UV_PROJECT_ENVIRONMENT"])
            kwargs["env"]["PYTHONPATH"] += os.pathsep + str(
                Path(pytest.__file__).parents[1]
            )
        return run(command, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", execute)
    verdict = ci.Verdict()
    ci.pytest_suites(
        root, tmp_path, verdict, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert len(calls) == 2 and calls[0] == calls[1]
    runtime = verdict.pytest_executions["Renderer/tests"]["order"]["runtime"]
    assert runtime["directory"] == str(directory)
    assert runtime["prefix"] == calls[0]
    assert [
        json.loads(line) for line in (directory / "observed").read_text().splitlines()
    ] == [[calls[0], runtime["executable"], mode] for mode in (True, False)]
    assert not verdict.failures
    assert verdict.gaps == {
        f"pytest selection unexpected module {directory / 'test_render.py'}",
        "repository Renderer/tests/test_render.py::test_skip call",
        "python Renderer/tests test_render.py::test_skip call",
    }


def test_uncollected_owner_tests(
    eng_assembly: Path,
    git_worktree: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    root = git_worktree
    (root / "tests").mkdir()
    (root / "tests/test_shared.py").write_text(
        "import pytest\ndef test_shared(): pass\n@pytest.mark.tlc\ndef test_model(): pass\n"
    )
    config = root / "pyproject.toml"
    config.write_text('[tool.pytest]\nmarkers = ["tlc"]\ntestpaths = ["tests"]\n')
    group = root / "Shop/tests/flows/test_order.py"
    member = root / "Shop/Reader/tests/reader_test.py"
    for path in (group, member):
        path.parent.mkdir(parents=True)
        path.write_text("def test_read(): pass\n")
    ci.git(root, "add", "--", group.relative_to(root).as_posix())
    (root / ".gitignore").write_text("generated/\n")
    (member.parent / "generated").mkdir()
    (member.parent / "generated/test_copy.py").touch()
    (member.parent / "helpers.py").touch()

    verdict = ci.Verdict()
    ci.pytest_suites(
        root, tmp_path, verdict, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert not verdict.failures
    assert verdict.gaps == {
        "pytest selection Shop/tests/flows/test_order.py",
        "pytest selection Shop/Reader/tests/reader_test.py",
    }

    config.write_text(
        '[tool.pytest]\nmarkers = ["tlc"]\n'
        'testpaths = ["tests", "Shop/tests", "Shop/Reader/tests"]\n'
        'norecursedirs = ["generated"]\n'
    )
    second = tmp_path / "second"
    second.mkdir()
    verdict = ci.Verdict()
    ci.pytest_suites(root, second, verdict, (eng_assembly, ci.build_info(eng_assembly)))
    assert verdict.finish() == 0


def test_failed_discovery_keeps_known_gaps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "pytest.ini").write_text(
        '[pytest]\naddopts = -k "not omitted"\n', encoding="utf-8"
    )
    (tmp_path / "test_sample.py").write_text("def test_omitted(): pass\n")
    verdict = ci.Verdict()
    with verdict.checking("pytest selection"):
        ci.pytest_suites(tmp_path, tmp_path, verdict, None)
    assert verdict.failures == {"pytest selection"}
    assert verdict.gaps == {
        "pytest selection",
        "pytest selection test_sample.py::test_omitted",
    }


def test_incomplete_discovery(
    eng_assembly: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    (tmp_path / "pytest.ini").write_text(
        '[pytest]\nmarkers = tlc\naddopts = -k "not omitted"\n', encoding="utf-8"
    )
    (tmp_path / "test_skipped.py").write_text(
        'import pytest\npytest.skip("unavailable", allow_module_level=True)\n',
        encoding="utf-8",
    )
    (tmp_path / "test_selected.py").write_text(
        """import pytest

def test_regular():
    pass

@pytest.mark.tlc
def test_model():
    pass

def test_omitted():
    pass
""",
        encoding="utf-8",
    )
    verdict = ci.Verdict()
    ci.pytest_suites(
        tmp_path, tmp_path, verdict, (eng_assembly, ci.build_info(eng_assembly))
    )
    assert not verdict.failures
    assert verdict.gaps == {
        "pytest selection test_skipped.py",
        "pytest selection test_selected.py::test_omitted",
    }
    assert verdict.finish() == 1


def test_hook_change_needs_review(git_worktree: Path) -> None:
    root = git_worktree
    hooks = root / "scopes/Delivery/src/example/.apm/hooks"
    hooks.mkdir(parents=True)
    first = hooks / "first.json"
    first.touch()
    ci.git(root, "add", ".")
    tree = ci.git(root, "write-tree").decode().strip()
    before = commit(root, tree, b"hook fixture")
    ci.git(root, "update-ref", "HEAD", before)
    first.rename(hooks / "next.json")
    (root / "apm.lock.yaml").touch()
    assert ci.review_scope(root, before)["automation"] == [
        "apm.lock.yaml",
        "scopes/Delivery/src/example/.apm/hooks/first.json",
        "scopes/Delivery/src/example/.apm/hooks/next.json",
    ]
