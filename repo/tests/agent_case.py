"""Small real Git, plan, assessment and publication with synthetic native observations."""

import json
import os
import shutil
import subprocess
from pathlib import Path

from repo.scripts import assessment, ci
from repo.tests.attempt import PROJECT, sample, seal
from repo.tests.worktrees import ROOT, copy_catalog_modules, copy_working_files
from scopes.eng.tests.test_impact import call, commit, git
from scopes.eng.tests.test_trace import decision, index, write


def prepare(root: Path, tool: Path):
    copy_catalog_modules(root)
    copy_working_files(ROOT, root, "repo/scripts")
    write(
        root / "repo/repoCatalog.pkl",
        """amends "verification/catalog/Catalog.pkl"
components {
    ["scopes/Price"] {
        primaryProject = "src/Price.csproj"
        additionalProjects { "tests/A.csproj"; "tests/Helper.csproj"; "tests/pyproject.toml" }
    }
}
""",
    )
    write(root / "scopes/Price/src/Price.csproj", "<Project />")
    for file in ("A.csproj", "Helper.csproj"):
        write(root / PROJECT / file, "<Project />")
    write(root / PROJECT / "Case.cs", "class Case {}\n")
    write(root / PROJECT / "pyproject.toml", '[project]\nname="price-tests"\n')
    write(root / PROJECT / "test_read.py", "def test_read(): pass\n")
    write(root / "repo/tests/test_example.py", "def test_one(): pass\n")
    write(root / "repo/verification/Example.cfg", "\\* Fixture only.\n")
    write(root / "pnpm-workspace.yaml", "packages: []\n")
    for owner in (".", "scopes/Price"):
        index(root, owner, None)
        home = root / ("repo" if owner == "." else owner)
        module = "scripts/price.py" if owner == "." else "price.py"
        write(home / module, "def price(): return 1\n")
        docs = home / "docs"
        write(docs / "02-architecture/rule.md", "## Prices\nQuote once.\n")
        write(
            docs / "03-requirements/items.md",
            "Basis: [Rule](../02-architecture/rule.md#prices)\n## PRICE-001\nQuote prices.\n",
        )
        write(
            docs / "06-acceptance/items.md",
            "## PRICE-001\nRefines [PRICE-001](../03-requirements/items.md#price-001) "
            f"via [price](../../{module}): quote the price.\n"
            "Predicate: compare one fixed quote.\n",
        )
    decision(root, ".", ".", "Review")
    base = commit(root)
    write(root / "scopes/Price/price.py", "def price(): return 2\n")
    head = commit(root)
    tree = git(root, "rev-parse", "HEAD^{tree}")
    candidate = git(root, "commit-tree", tree, "-p", base, "-p", head, "-m", "merge")
    request = dict(base=base, head=head, candidate=candidate, attempt="control")
    git(root, "switch", "-q", "--detach", candidate)
    plan = call(
        root,
        tool,
        "plan",
        "--base",
        base,
        "--head",
        head,
        "--candidate",
        candidate,
        "--attempt",
        "control",
    )
    return request, plan


def save(folder: Path, name: str, value: dict):
    (folder / (name + ".json")).write_bytes(assessment.encode(value) + b"\n")


def publish(root, tool, directory, request, planned, kind="pass"):
    # Use the real single assessment, not a manually filled "passed" field.
    slot = directory / "handoff"
    slot.mkdir(mode=0o700, parents=True)
    save(slot, "request", request)
    entry = directory / ci.ENG_ENTRY
    shutil.copytree(tool.parent, entry.parent)
    job = sample(
        entry,
        failure=kind in ("failure", "both"),
        root=root,
        request=request,
        verified=planned,
        conventional=False,
    )
    if kind in ("gap", "both"):
        job.gaps.add("missing observation")
    seal(job)
    report = slot / "report.json"
    code = assessment.publish(
        root, directory, job, ci.build_info(entry), request, report
    )
    assert code == int(kind in ("failure", "gap", "both"))
    assert json.loads(report.read_bytes())["assessment"]["admitted"] is True
    digest = assessment.digest(report.read_bytes())
    save(slot, "delivery", dict(exit=code, sha256=digest))
    # Synthetic review reference exercises transport; no reviewer is inferred.
    save(
        slot,
        "review",
        dict(
            base=request["base"],
            head=request["head"],
            reportSha256=digest,
            outcome="reviewed",
            reference="fixture-review",
        ),
    )
    return slot


def query(root, tool, base, folder=None, *, installed=False):
    command = [tool] if installed else ["dotnet", tool]
    env = os.environ.copy()
    env.pop("ENG_AGENT_HANDOFF", None)
    result = subprocess.run(
        [
            *command,
            "agent",
            "status",
            "--base",
            base,
            *(["--handoff", folder] if folder else []),
        ],
        env=env,
        cwd=root,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode in (0, 1) and not result.stderr, result
    answer = json.loads(result.stdout)
    assert (
        (answer["status"] == "ok")
        == (result.returncode == 0)
        == (not answer["diagnostics"])
    )
    return answer
