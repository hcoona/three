"""Check actual checkout observations with one direct build of the CLI."""

import json
import os
import shutil
import subprocess
from itertools import product
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import copy_catalog_modules

ROOT = Path(__file__).resolve().parents[3]
DOTNET = shutil.which("dotnet") or "dotnet"
CATALOG = """amends "verification/catalog/Catalog.pkl"
components {
    ["Orders"] {
        primaryProject = "Orders.csproj"
        additionalProjects { "generated/Helper.csproj" }
    }
}
"""
VERIFY = ("verify", "catalog")
SOURCE = ("context", "../Orders.csproj")


@pytest.fixture(scope="module")
def assembly(eng_assembly: Path) -> Path:
    return eng_assembly


@pytest.fixture
def checkout(git_worktree: Path) -> Path:
    root = git_worktree
    copy_catalog_modules(root)
    (root / "repo/repoCatalog.pkl").write_text(CATALOG)
    (root / ".gitignore").write_text("generated/\n")
    (root / "Orders/generated").mkdir(parents=True)
    (root / "Orders/generated/Helper.csproj").write_text("<Project />")
    (root / "Orders/Orders.csproj").write_text("<Project />")
    (root / "Orders/src").mkdir()
    (root / "Orders/src/data").touch()
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    return root


def run_eng(assembly: Path, caller: Path, *args: str, status: str = "ok"):
    result = subprocess.run([DOTNET, assembly, *args], cwd=caller, capture_output=True)
    assert result.returncode == (0 if status == "ok" else 1), (
        result.stderr or result.stdout
    ).decode("utf-8", errors="replace")
    assert not result.stderr
    body = json.loads(result.stdout.decode("utf-8"))
    assert body["status"] == status, body
    return body


@pytest.mark.tlc
def test_guidance_oracle(assembly: Path, git_worktree: Path, tmp_path: Path) -> None:
    """ENG-001: compare real JSON replies with every modeled successful lookup."""
    trace = tmp_path / "guidance.txt"
    result = run_tlc(
        ROOT / "scopes/eng", tmp_path, "GuidanceOracle", "GuidanceOracle", trace=trace
    )
    expect_states(result, 24)
    # Codes are the finite input vocabulary in GuidanceOracle, not a
    # second implementation of prefix choice, inheritance or suite lookup.
    group = Path("Checkout")
    parent = group / "Orders"
    child = parent / "Rules"
    directories = [
        Path(),
        group,
        parent,
        child,
        child / "tests",
        group / "tests",
        child / "docs",
    ]
    owners = {group: "Checkout", parent: "Orders", child: "Orders.Rules"}
    queries = [
        parent / "src/Order.cs",
        child / "src/Rule.cs",
        child / "docs/../src/Rule.cs",
        child / "tests/case",
        group / "tests/case",
        parent / "tests-old/note.md",
    ]
    root = git_worktree
    copy_catalog_modules(root)
    (root / "repo/repoCatalog.pkl").write_text(
        'amends "verification/catalog/Catalog.pkl"\n'
        'groups { ["Checkout"] { components {\n'
        '  ["Orders"] { primaryProject = "Orders.csproj" }\n'
        '  ["Orders/Rules"] { primaryProject = "Orders.Rules.csproj" }\n'
        "} } }\n"
    )
    for path in [*directories, *(owner / "tests" for owner in owners)]:
        (root / path).mkdir(parents=True, exist_ok=True)
    for path in queries:
        (root / path.parent).mkdir(parents=True, exist_ok=True)
        (root / path).touch()
    for owner in (parent, child):
        (root / owner / f"{owners[owner]}.csproj").write_text("<Project />")
    (root / "AGENTS.md").touch()

    remaining = set(product(range(1, len(queries) + 1), range(2), range(2)))
    for row in trace.read_text().splitlines():
        assert row.startswith("<<") and row.endswith(">>")
        number, local, readmes, selected, include, *order = map(
            int, row[2:-2].split(", ")
        )
        remaining.remove((number, local, readmes))
        assert include in (0, 1) and all(
            1 <= i <= len(directories) for i in [selected, *order]
        )
        for path in directories[1:]:
            file = root / path / "AGENTS.md"
            if local:
                file.touch()
            else:
                file.unlink(missing_ok=True)
        for owner in owners:
            file = root / owner / "tests/README.md"
            if readmes:
                file.touch()
            else:
                file.unlink(missing_ok=True)
        boundary = directories[selected - 1]
        expected = [(directories[i - 1] / "AGENTS.md").as_posix() for i in order]
        if include:
            expected.append((boundary / "tests/README.md").as_posix())
        actual = run_eng(assembly, root, "context", queries[number - 1].as_posix())[
            "context"
        ]
        assert actual["owner"]["root"] == boundary.as_posix(), row
        if boundary != group:
            assert actual["owner"]["id"] == owners[boundary], row
        assert actual["tests"] == (boundary / "tests").as_posix(), row
        assert actual["guidance"] == expected, row
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize("config", ["AllowContractMembers", "TrustParticipantNames"])
def test_joint_counterexamples(tmp_path: Path, config: str) -> None:
    result = run_tlc(ROOT / "repo", tmp_path, "JointContractOracle", config)
    expect_invariant(result, "ExactDecision", initial=True)


@pytest.mark.tlc
def test_joint_contract_oracle(
    assembly: Path, git_worktree: Path, tmp_path: Path
) -> None:
    """JOINT-001: exercise the same cases through typed Pkl and both commands."""
    trace = tmp_path / "decisions.txt"
    result = run_tlc(
        ROOT / "repo",
        tmp_path,
        "JointContractOracle",
        "JointContractOracle",
        trace=trace,
    )
    expect_states(result, 12)

    pair = ("Orders", "Billing")
    fields = {
        "none": "",
        "member": 'components { ["App"] { primaryProject = "App.csproj" } }',
        "primary": 'primaryProject = "Service.csproj"',
        "product": 'projects { "src/Service.csproj" }',
        "test": 'projects { "tests/Verify.csproj" }',
        "child": "",
        "emptyGroup": "",
    }
    remaining = {(field, pair) for field in fields} | {
        ("none", refs)
        for refs in (
            ("Orders",),
            ("Orders", "Orders"),
            ("Orders", "Unknown"),
            ("Orders", "Store"),
            ("Billing", "Orders"),
        )
    }
    for index, line in enumerate(trace.read_text().splitlines()):
        role, ids, answer = json.loads(line.replace("<<", "[").replace(">>", "]"))
        remaining.remove((role, tuple(ids)))
        root = git_worktree / str(index)
        root.mkdir()
        subprocess.run(["git", "init", "-q", root], check=True)
        copy_catalog_modules(root)
        members = 'components { ["App"] { primaryProject = "Orders.csproj" } }'
        child = '["Paid/Hidden"] { primaryProject = "Hidden.csproj" }'
        (root / "repo/repoCatalog.pkl").write_text(
            'amends "verification/catalog/Catalog.pkl"\n'
            "components {\n"
            '  ["Client"] { primaryProject = "Billing.csproj" }\n'
            + (child if role == "child" else "")
            + "\n}\n"
            'groups { ["Store"] { '
            + ("" if role == "emptyGroup" else members)
            + " } }\n"
            'jointContracts { ["Paid"] {\n'
            "  participants { "
            + "; ".join(map(json.dumps, ids))
            + " }\n"
            + fields[role]
            + "\n} }\n"
        )
        projects = ["Store/App/Orders.csproj", "Client/Billing.csproj"]
        if role == "test":
            projects.append("Paid/tests/Verify.csproj")
        if role == "child":
            projects.append("Paid/Hidden/Hidden.csproj")
        for name in projects:
            (root / name).parent.mkdir(parents=True)
            (root / name).write_text("<Project />")
        (root / "Paid").mkdir(exist_ok=True)
        (root / "Paid/contract.md").touch()
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        status = (
            "incomplete"
            if answer == "catalog-evaluation"
            else ("ok" if answer == "ok" else "failed")
        )
        for query in (VERIFY, ("context", "Paid/contract.md")):
            reply = run_eng(assembly, root, *query, status=status)
            if status != "ok":
                assert answer in {item["code"] for item in reply["diagnostics"]}, line
                assert "context" not in reply
            elif query != VERIFY:
                assert reply["context"]["owner"] == {
                    "kind": "joint-contract",
                    "root": "Paid",
                    "participants": ids,
                }, line
        if role == "test":
            owned = run_eng(assembly, root, "context", projects[-1])["context"]
            assert owned["owner"]["kind"] == "joint-contract"
            assert owned["project"] == {"path": "tests/Verify.csproj", "primary": False}
            assert owned["tests"] == "Paid/tests"
            for project, component in zip(projects[:2], pair, strict=True):
                owner = run_eng(assembly, root, "context", project)["context"]["owner"]
                assert (owner["kind"], owner["id"]) == ("component", component)
    assert not remaining


@pytest.mark.tlc
@pytest.mark.parametrize("config", ["PublishPartial", "TrustDirectory"])
def test_scope_counterexamples(tmp_path: Path, config: str) -> None:
    result = run_tlc(ROOT / "scopes/eng", tmp_path, "ScopeViewOracle", config)
    expect_invariant(result, "ExactView", initial=True)


@pytest.mark.tlc
def test_scope_view(assembly: Path, git_worktree: Path, tmp_path: Path) -> None:
    """ENG-005: do not confuse directory ancestry with verified scopes."""
    trace = tmp_path / "scopes.txt"
    result = run_tlc(
        ROOT / "scopes/eng", tmp_path, "ScopeViewOracle", "ScopeViewOracle", trace=trace
    )
    expect_states(result, 48)

    root = git_worktree
    copy_catalog_modules(root)
    catalog = root / "repo/repoCatalog.pkl"
    declaration = (
        'amends "verification/catalog/Catalog.pkl"\n'
        'groups { ["Area/Store"] { components { ["App"] { primaryProject = "Shop.csproj" } } } }\n'
        'components { ["Peer"] { primaryProject = "Peer.csproj" } }\n'
    )
    member = "Area/Store/App"
    for path in ("Area/tests", "Peer/tests", member):
        (root / path).mkdir(parents=True)
    (root / member / "Shop.csproj").write_text("<Project />")
    (root / "Peer/Peer.csproj").write_text("<Project />")
    roots = [".", "Area/Store", member]
    suites = ["repo/tests", "Area/Store/tests", "Area/Store/App/tests"]
    remaining = set(
        product(range(2), ("ok", "failed", "incomplete"), range(2), range(2), range(2))
    )
    for line in trace.read_text().splitlines():
        assert line.startswith("<<") and line.endswith(">>")
        ask, status, repo, group, app, *flags = json.loads("[" + line[2:-2] + "]")
        remaining.remove((ask, status, repo, group, app))
        catalog.write_text("invalid catalog" if status == "incomplete" else declaration)
        unknown = root / "Unregistered.csproj"
        if status == "failed":
            unknown.write_text("<Project />")
        else:
            unknown.unlink(missing_ok=True)
        for name, exists in zip(suites, (repo, group, app), strict=True):
            if exists:
                (root / name).mkdir(exist_ok=True)
            elif (root / name).exists():
                (root / name).rmdir()
        args = (*VERIFY, "--include-scopes") if ask else VERIFY
        reply = run_eng(assembly, root, *args, status=status)
        if not flags:
            assert "scopes" not in reply, line
            continue
        rows = {row["owner"]["root"]: row for row in reply["scopes"]}
        assert set(rows) == {*roots, "Peer"} and len(reply["scopes"]) == 4
        assert rows["."]["owner"] == {"kind": "repository", "root": "."}
        assert rows[member]["owner"]["id"] == "Shop"
        local = run_eng(assembly, root, "context", member)["context"]
        assert local["owner"] == rows[member]["owner"]
        assert local.get("tests") == rows[member].get("tests")
        for name, suite, exists in zip(roots, suites, (repo, group, app), strict=True):
            if exists:
                assert rows[name]["tests"] == suite
            else:
                assert "tests" not in rows[name]
        eligible = [
            path for path, allowed in zip(suites, flags, strict=True) if allowed
        ]
        assert rows[member]["eligibleTests"] == eligible[::-1], line
        assert rows["."]["eligibleTests"] == (["repo/tests"] if repo else [])
        assert rows["Area/Store"]["eligibleTests"] == (
            (["Area/Store/tests"] if group else []) + (["repo/tests"] if repo else [])
        )
        assert rows["Peer"]["eligibleTests"] == ["Peer/tests"] + (
            ["repo/tests"] if repo else []
        )
    assert not remaining


@pytest.mark.parametrize("name", ["repo", "Repo"])
def test_asset_root_cannot_claim_repository_suite(
    checkout: Path, assembly: Path, name: str
) -> None:
    (checkout / "repo/tests").mkdir()
    (checkout / "repo/tests/README.md").touch()
    query = ("context", "repo/tests")
    suite = run_eng(assembly, checkout, *query)["context"]
    assert suite["owner"]["kind"] == "repository" and suite["tests"] == "repo/tests"

    (checkout / name).mkdir(exist_ok=True)
    (checkout / name / "App.csproj").write_text("<Project />")
    (checkout / "repo/repoCatalog.pkl").write_text(
        CATALOG.replace(
            "components {",
            f'components {{ ["{name}"] {{ primaryProject = "App.csproj" }}',
        )
    )
    for args in (
        (*VERIFY, "--include-scopes"),
        VERIFY,
        ("context", name + "/App.csproj"),
    ):
        result = run_eng(assembly, checkout, *args, status="failed")
        assert "scopes" not in result and "context" not in result
        if (
            args[0] == "context"
            and name == "Repo"
            and (checkout / "repo/App.csproj").exists()
        ):
            assert result["diagnostics"][0]["code"] == "prohibited-path"
            continue
        assert any(
            d["code"] == "root-conflict" and d["path"] == name
            for d in result["diagnostics"]
        )
    if name == "repo":
        assert "context" not in run_eng(assembly, checkout, *query, status="failed")
    assert invoke(assembly, checkout, *SOURCE)["context"]["owner"]["id"] == "Orders"


def test_gemspec_is_never_evaluated(assembly: Path, checkout: Path) -> None:
    root = checkout
    folder = root / "Author"
    folder.mkdir()
    manifest = folder / "client.gemspec"
    declaration = (
        '# frozen_string_literal: true\n\nrequire_relative "build/package"\n'
        'Gem::Specification.new("Clock.Tools-3", &Package.method(:configure))\n'
    )
    manifest.write_text(declaration)
    marker = folder / "build/package.rb"
    marker.parent.mkdir()
    marker.write_text('File.write("executed", "wrong")\n')
    missing = run_eng(assembly, root, *VERIFY, status="failed")
    assert [(d["code"], d["path"]) for d in missing["diagnostics"]] == [
        ("unregistered-project", "Author/client.gemspec")
    ]
    catalog = root / "repo/repoCatalog.pkl"
    catalog.write_text(
        CATALOG.replace(
            "components {",
            'components {\n    ["Author"] { primaryProject = "client.gemspec" }',
        )
    )
    result = run_eng(assembly, root, "context", str(manifest))["context"]
    assert result["owner"]["id"] == "Clock.Tools-3"
    assert result["project"] == {"path": "client.gemspec", "primary": True}
    run_eng(assembly, root, *VERIFY)
    assert not (root / "executed").exists() and not (folder / "executed").exists()

    manifest.write_text('Gem::Specification.new("orders")\n')
    duplicates = run_eng(assembly, root, *VERIFY, status="failed")
    assert any(f["code"] == "identity-conflict" for f in duplicates["diagnostics"])
    for body in (
        'Gem::Specification.new("clock") if enabled\n',
        'Gem::Specification.new("clock")\nGem::Specification.new("other")',
        'Gem::Specification.new("#{name}")',
        'Gem::Specification.new("02-2")',
        'Gem::Specification.new("-unusable")',
        "# " + declaration.splitlines()[-1],
        "x = <<~END\n" + declaration + "END\n",
    ):
        manifest.write_text(body)
        unresolved = run_eng(assembly, root, *VERIFY, status="incomplete")
        assert any(
            d.get("path") == "Author/client.gemspec" for d in unresolved["diagnostics"]
        )
    # A primary of unknown name may hide a conflict with an unrelated owner.
    reply = run_eng(assembly, root, "context", "Orders/src/data", status="incomplete")
    assert not reply.get("context", {}).get("owner")


def test_repository_catalog(assembly: Path) -> None:
    assert run_eng(assembly, ROOT, *VERIFY) == {"status": "ok", "diagnostics": []}
    for test in Path(__file__).parent.glob("test_*.py"):
        context = run_eng(assembly, ROOT, "context", str(test))["context"]
        assert context["owner"]["id"] == "eng"
        assert context["tests"] == "scopes/eng/tests"


def test_documented_context(assembly: Path) -> None:
    contract = ROOT / "scopes/eng/docs/04-contracts/command-results.md"
    text = contract.read_text(encoding="utf-8")
    section = text.partition("\n## Context\n")[2].partition("\n## ")[0]
    _, marker, example = section.partition("\n```json\n")
    assert marker, f"Missing JSON example in {contract} under Context"
    expected = json.loads(example.partition("\n```")[0])
    path = expected["context"]["path"]
    assert f"`eng context {path}`" in section
    assert run_eng(assembly, ROOT, "context", path) == expected


def check_workspace_roles(assembly: Path, root: Path) -> None:
    for source, name, primary in (
        ("scopes/review-adr/src/review-adr/apm.yml", "review-adr", True),
        ("scopes/review-docs/src/review-docs/apm.yml", "review-docs", True),
        (
            "scopes/review-verification/src/review-verification/apm.yml",
            "review-verification",
            True,
        ),
        (
            "scopes/agent-completion/src/agent-completion/apm.yml",
            "agent-completion",
            True,
        ),
        ("scopes/protect-inputs/src/protect-inputs/apm.yml", "protect-inputs", True),
        (
            "scopes/develop-behavior/src/develop-behavior/apm.yml",
            "develop-behavior",
            True,
        ),
        ("scopes/eng/src/eng.csproj", "eng", True),
        ("scopes/eng/tests/Eng.Tests/Eng.Tests.csproj", "eng", False),
    ):
        context = run_eng(assembly, root, "context", source)["context"]
        assert context["owner"]["id"] == name
        assert context["project"]["primary"] is primary
    hook = "scopes/protect-inputs/src/protect-inputs/.apm/hooks/originals.json"
    authored = run_eng(assembly, root, "context", hook)["context"]
    assert authored["role"] == "owned"
    assert authored["owner"]["id"] == "protect-inputs"

    # Control optional guidance independently of the checkout's local
    # instructions. Never change the contents of an installed bundle.
    for directory in (".", ".agents", ".agents/skills", ".github", ".github/hooks"):
        (root / directory / "AGENTS.md").unlink(missing_ok=True)
    for path, role in (
        ("apm.yml", "configuration"),
        ("pyproject.toml", "configuration"),
        (".agents/skills/review-adr/apm.yml", "deployment"),
        (".agents/skills/review-adr/SKILL.md", "deployment"),
        (".agents/skills/review-docs/apm.yml", "deployment"),
        (".agents/skills/review-docs/SKILL.md", "deployment"),
        (".agents/skills/develop-behavior/SKILL.md", "deployment"),
        (".agents/skills/review-verification/SKILL.md", "deployment"),
        (".github/hooks/protect-inputs-originals.json", "deployment"),
        (".github/hooks/agent-completion-feedback.json", "deployment"),
    ):
        context = run_eng(assembly, root, "context", path)["context"]
        assert context == {"path": path, "role": role, "guidance": []}

    (root / "AGENTS.md").touch()
    (root / ".github/AGENTS.md").touch()
    for path, role, guides in (
        ("apm.yml", "configuration", ["AGENTS.md"]),
        (
            ".github/hooks/protect-inputs-originals.json",
            "deployment",
            ["AGENTS.md", ".github/AGENTS.md"],
        ),
    ):
        context = run_eng(assembly, root, "context", path)["context"]
        assert context == {"path": path, "role": role, "guidance": guides}


@pytest.mark.apm
def test_deployment_records(
    assembly: Path, apm_workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = apm_workspace
    # Preserve the normal Git and Pkl installations. Only isolate a command
    # if it shares a directory with APM. Launch dotnet by its original path.
    search = os.environ["PATH"].split(os.pathsep)
    clean = [p for p in search if not shutil.which("apm", path=p)]
    tools = root.parent / "cli tools"
    for name in ("git", "pkl"):
        executable = shutil.which(name)
        assert executable is not None
        if shutil.which(name, path=os.pathsep.join(clean)) != executable:
            tools.mkdir(exist_ok=True)
            target = tools / Path(executable).name
            if os.name == "nt":
                shutil.copy2(executable, target)
            else:
                target.symlink_to(executable)
    monkeypatch.setenv("PATH", os.pathsep.join([str(tools), *clean]))
    assert shutil.which("apm") is None
    run_eng(assembly, root, *VERIFY)
    check_workspace_roles(assembly, root)

    def check_mismatch(path: str, *args: str) -> None:
        result = run_eng(assembly, root, *args, status="incomplete")
        assert "context" not in result
        assert [(d["code"], d["path"]) for d in result["diagnostics"]] == [
            ("unresolved-evidence", path)
        ]

    bundle = ".agents/skills/review-adr"
    manifest = f"{bundle}/apm.yml"
    for path in (f"{bundle}/SKILL.md", manifest):
        file = root / path
        original = file.read_bytes()
        file.write_bytes(original + b"\n")
        check_mismatch(path, "context", path)
        run_eng(assembly, root, *VERIFY)
        if path == manifest:
            subprocess.run(["git", "add", "-f", "--", path], cwd=root, check=True)
            check_mismatch(path, *VERIFY)
        file.write_bytes(original)
    run_eng(assembly, root, *VERIFY)

    # Even identical contents at a different path need their own evidence.
    extra = f"{bundle}/extra"
    shutil.copytree(root / "scopes/review-adr/src/review-adr", root / extra)
    subprocess.run(["git", "add", "-f", "--", extra], cwd=root, check=True)
    unknown = f"{extra}/apm.yml"
    for args, codes in (
        (("context", unknown), {"unregistered-project", "no-owner"}),
        (VERIFY, {"unregistered-project"}),
    ):
        result = run_eng(assembly, root, *args, status="failed")
        assert "context" not in result
        assert {(d["code"], d["path"]) for d in result["diagnostics"]} == {
            (code, unknown) for code in codes
        }


def invoke(assembly: Path, checkout: Path, *args: str, status: str = "ok"):
    return run_eng(assembly, checkout / "Orders/src", *args, status=status)


@pytest.fixture
def committed_checkout(checkout: Path) -> Path:
    shutil.copyfile(ROOT / "hk.pkl", checkout / "hk.pkl")
    for args in (
        ["config", "user.name", "Catalog test"],
        ["config", "user.email", "test@example.invalid"],
        ["add", "hk.pkl"],
        ["commit", "-qm", "test: Register a Local Helper"],
    ):
        subprocess.run(["git", *args], cwd=checkout, check=True)
    return checkout


@pytest.mark.parametrize("valid_staged", [True, False])
def test_partial_catalog_change(
    committed_checkout: Path, assembly: Path, valid_staged: bool
) -> None:
    root = committed_checkout
    path = root / "repo/repoCatalog.pkl"
    good = CATALOG.replace(
        "additionalProjects",
        'contracts { ["app"] = "private" }\n        additionalProjects',
    )
    bad = good.replace("private", "unknown")
    staged, local = (good, bad) if valid_staged else (bad, good)
    path.write_text(staged)
    subprocess.run(["git", "add", "repo/repoCatalog.pkl"], cwd=root, check=True)
    path.write_text(local)

    hook = subprocess.run(
        ["hk", "run", "pre-commit", "--step", "catalog-schema", "--quiet"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    assert (hook.returncode == 0) == valid_staged, hook
    if not valid_staged:
        assert "unknown" in hook.stderr + hook.stdout
    assert path.read_text() == local
    index = subprocess.check_output(
        ["git", "show", ":repo/repoCatalog.pkl"], cwd=root, text=True
    )
    assert index == staged
    assert not subprocess.check_output(["git", "stash", "list"], cwd=root)
    result = invoke(
        assembly, root, *VERIFY, status="incomplete" if valid_staged else "ok"
    )
    if valid_staged:
        assert result["diagnostics"][0]["code"] == "catalog-evaluation"


def test_ignored_helper_is_local_to_one_checkout(
    committed_checkout: Path, assembly: Path, tmp_path: Path
) -> None:
    # The registration is committed, but the ignored helper isn't.
    checkout = committed_checkout
    fresh = tmp_path / "fresh checkout"
    subprocess.run(
        ["git", "clone", "--quiet", "--no-hardlinks", checkout, fresh], check=True
    )
    for root in (checkout, fresh):
        assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=root)
    invoke(assembly, checkout, *VERIFY)
    result = invoke(assembly, fresh, *VERIFY, status="failed")
    assert [(d["code"], d["path"]) for d in result["diagnostics"]] == [
        ("missing-path", "Orders/generated/Helper.csproj")
    ]
    for root in (checkout, fresh):
        assert invoke(assembly, root, *SOURCE)["context"]["owner"]["id"] == "Orders"


def register_peer(checkout: Path, manifest: str) -> Path:
    sibling = checkout / "Client"
    sibling.mkdir()
    catalog = CATALOG.replace(
        "components {",
        'components {\n    ["Client"] { primaryProject = "' + manifest + '" }',
    )
    (checkout / "repo/repoCatalog.pkl").write_text(catalog)
    return sibling / manifest


@pytest.mark.parametrize(
    ("manifest", "source"),
    [
        ("package.json", '{"name":"Orders"}'),
        ("apm.yml", "name: Orders\nversion: 0.1.0\n"),
    ],
)
def test_bom_preserves_competing_claim(
    checkout: Path, assembly: Path, manifest: str, source: str
) -> None:
    peer = register_peer(checkout, manifest)
    peer.write_text(source, encoding="utf-8-sig")
    if manifest == "apm.yml":
        (peer.parent / "SKILL.md").touch()
    for args in (SOURCE, VERIFY):
        result = invoke(assembly, checkout, *args, status="failed")
        assert "context" not in result
        assert {d["code"] for d in result["diagnostics"]} == {"identity-conflict"}


def test_invalid_name_does_not_abort_the_command(
    checkout: Path, assembly: Path
) -> None:
    peer = register_peer(checkout, "package.json")
    peer.write_text(r'{"name":"\ud800"}')
    for args in (("context", "../../Client/package.json"), VERIFY):
        result = invoke(assembly, checkout, *args, status="incomplete")
        assert "context" not in result
        assert [(d["code"], d["path"]) for d in result["diagnostics"]] == [
            ("invalid-declaration", "Client/package.json")
        ]
    assert invoke(assembly, checkout, *SOURCE)["context"]["owner"]["id"] == "Orders"


def test_nested_boundary_uses_the_host_filesystem(
    checkout: Path, assembly: Path
) -> None:
    orders = checkout / "Orders"
    rules = orders / "Rules"
    rules.mkdir()
    (rules / "data").touch()
    declaration = orders / "rules"
    (checkout / "repo/repoCatalog.pkl").write_text(
        CATALOG.replace(
            "components {",
            'components {\n    ["Orders/rules"] { primaryProject = "Rules.csproj" }',
        )
    )
    query = ("context", "../Rules/data")
    if declaration.exists():
        # The host accepted both spellings for the same directory.
        (rules / "Rules.csproj").write_text("<Project />")
        result = invoke(assembly, checkout, *query, status="failed")
        assert "context" not in result
        assert result["diagnostics"][0]["path"] == "Orders/Rules"
        invoke(assembly, checkout, *VERIFY, status="failed")
    else:
        declaration.mkdir()
        (declaration / "Rules.csproj").write_text("<Project />")
        assert invoke(assembly, checkout, *query)["context"]["owner"]["id"] == "Orders"
        invoke(assembly, checkout, *VERIFY)
    invoke(assembly, checkout, *SOURCE)


def test_working_files_and_index(checkout: Path, assembly: Path) -> None:
    package = checkout / "other directory/package.json"
    package.parent.mkdir()
    project = '{"name":"client","private":true}'
    config = '{"type":"module"}'
    package.write_text(project)
    # A catalog with custom output cannot conceal the registered helper.
    with (checkout / "repo/repoCatalog.pkl").open("a") as catalog:
        catalog.write('output { text = "{}" }\n')
    for stage in (False, True):
        if stage:
            package.write_text(config)
            subprocess.run(["git", "add", "."], cwd=checkout, check=True)
            package.write_text(project)
        index = checkout / ".git/index"
        before = index.read_bytes()
        omitted = invoke(assembly, checkout, *VERIFY, status="failed")
        assert omitted["diagnostics"][0]["path"] == "other directory/package.json"
        assert invoke(assembly, checkout, *SOURCE)["context"]["owner"]["id"] == "Orders"
        assert index.read_bytes() == before
        assert package.read_text() == project
    package.write_text(config)
    invoke(assembly, checkout, *VERIFY)
    other = checkout / "Orders/generated/Other.csproj"
    other.write_text("<Project />")
    invoke(assembly, checkout, *VERIFY)
    subprocess.run(["git", "add", "-f", other], cwd=checkout, check=True)
    (other.parent / "Helper.csproj").unlink()
    result = invoke(assembly, checkout, *VERIFY, status="failed")
    assert {(d["code"], d["path"]) for d in result["diagnostics"]} == {
        ("unregistered-project", "Orders/generated/Other.csproj"),
        ("missing-path", "Orders/generated/Helper.csproj"),
    }


@pytest.mark.skipif(os.name == "nt", reason="Requires POSIX symlinks")
def test_links_and_traversal(checkout: Path, assembly: Path) -> None:
    alias = checkout / "Orders/alias"
    alias.symlink_to(checkout.parent, target_is_directory=True)
    for path in ("../alias/../Orders.csproj", "../alias"):
        failed = invoke(assembly, checkout, "context", path, status="failed")
        assert "context" not in failed
        assert failed["diagnostics"][0]["path"] == "Orders/alias"
    invoke(assembly, checkout, *VERIFY)
    suite = checkout / "Orders/tests"
    suite.symlink_to(checkout / "Orders/src", target_is_directory=True)
    source = invoke(assembly, checkout, *SOURCE, status="incomplete")
    assert source["context"]["owner"]["id"] == "Orders"
    assert "tests" not in source["context"]
    rejected = invoke(assembly, checkout, *VERIFY, status="failed")
    assert rejected["diagnostics"][0]["code"] == "prohibited-path"
    assert rejected["diagnostics"][0]["path"] == "Orders/tests"


@pytest.mark.skipif(
    os.name == "nt" or os.geteuid() == 0, reason="Requires POSIX permissions"
)
def test_partial_inventory(checkout: Path, assembly: Path) -> None:
    restricted = checkout / "restricted"
    restricted.mkdir()
    (restricted / "package.json").write_text('{"name":"hidden"}')
    (checkout / "client.csproj").write_text("<Project />")
    (checkout / "Orders/generated/Helper.csproj").unlink()
    restricted.chmod(0)
    try:
        assert invoke(assembly, checkout, *SOURCE)["context"]["owner"]["id"] == "Orders"
        result = invoke(assembly, checkout, *VERIFY, status="incomplete")
        assert {d["code"] for d in result["diagnostics"]} == {
            "unregistered-project",
            "incomplete-scan",
        }
        assert any("restricted" in d["message"] for d in result["diagnostics"])
        layout = invoke(assembly, checkout, "verify", "layout", status="incomplete")
        assert "scopes" not in layout
        assert {"unregistered-project", "incomplete-scan", "invalid-layout"} <= {
            d["code"] for d in layout["diagnostics"]
        }
    finally:
        restricted.chmod(0o700)


@pytest.mark.skipif(
    os.name == "nt" or os.geteuid() == 0, reason="Requires POSIX permissions"
)
def test_ignored_registration_still_affects_coverage(
    checkout: Path, assembly: Path
) -> None:
    # Git intentionally skips generated/. Only the direct check of the
    # registered helper can establish whether its path is observable.
    (checkout / "repo/repoCatalog.pkl").write_text(
        CATALOG.replace(
            '"generated/Helper.csproj"', '"generated/Helper.csproj"; "Gone.csproj"'
        )
    )
    helper = checkout / "Orders/generated/Helper.csproj"
    for blocked in (helper.parent, helper):
        mode = blocked.stat().st_mode
        blocked.chmod(0)
        try:
            result = invoke(assembly, checkout, *VERIFY, status="incomplete")
            issues = {(d["code"], d["path"]) for d in result["diagnostics"]}
            assert ("read-failed", blocked.relative_to(checkout).as_posix()) in issues
            assert (("missing-path", "Orders/Gone.csproj") in issues) == (
                blocked == helper
            )
            assert any(code == "incomplete-scan" for code, _ in issues) == (
                blocked == helper.parent
            )
            invoke(assembly, checkout, *SOURCE)
        finally:
            blocked.chmod(mode)
