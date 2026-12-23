"""Small normalized job for exercising eng assessment, never a CI report source."""

import json
import os
import subprocess
import uuid
from pathlib import Path

from repo.scripts import (
    assessment,
    bootstrap,
    ci,
    dotnet_execution,
    dotnet_setup,
    selection,
)

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "b" * 40
REQUEST = {"base": "a" * 40, "head": SOURCE, "candidate": "c" * 40, "attempt": "one"}
PROJECT = "scopes/Price/tests"
CASE = "repo/tests/test_example.py::test_one"
OTHER = "repo/tests/test_example.py::test_two"
CONFIG = "repo/verification/Example.cfg"
MODEL = "repo/tests/test_example.py::test_model"
STAGES = ("scope", "python", "dotnet", "node", "ruby", "links")
DIGEST = "d" * 64


def sample(
    entry: Path,
    *,
    failure=False,
    children=False,
    references=False,
    root: Path = ROOT,
    request: dict = REQUEST,
    verified: dict | None = None,
    node_member: str = "Store",
    conventional: bool = True,
) -> ci.Verdict:
    """Two inner builds, a helper, an isolated suite, two Node versions and a review."""
    payload = ci.eng_payload(ci.build_info(entry))
    source = request["head"]
    # The status fixture uses a real checkout and qualified plan, so its
    # native declarations must live below a registered test directory.
    owner = "scopes/Price/" if verified is not None else ""
    folder = owner + "tests/" if owner else ""
    target_project = folder + "A.csproj"
    helper = folder + "Helper.csproj"
    case_file = owner + "tests/Case.cs"
    # A dynamic Vitest selection may include files outside the conventional
    # suffixes. The status fixture has no conventional Node files in Git.
    node_file = "read.test.ts" if conventional else "read.case.ts"
    node_case = node_file + "::read"
    tests = ["tests/" + node_file] if conventional else []
    steps = (["typecheck"] if conventional else []) + ["test", "test:delivery"]
    matrix = selection.Expansion(
        commits=[source],
        python={
            "": ["repo/tests/test_example.py"],
            PROJECT: [PROJECT + "/test_read.py"],
        },
        frameworks={target_project: ["net10.0", "net11.0"], helper: ["net11.0"]},
        builds={
            f"native {target_project} [net10.0]": "tests",
            f"native {target_project} [net11.0]": "tests",
            f"native {helper} [net11.0]": "helper",
        },
        members={version: [node_member] for version in ("24", "26")},
        commands={
            f"node {version} {node_member}": steps.copy() for version in ("24", "26")
        },
    )
    observations = [[CONFIG, MODEL]]
    if references:
        module = "scopes/eng/tests/test_assessment.py"
        matrix.python[""].append(module)
        for mutant in ("AssumeScope", "ForgetPartial"):
            observations.append(
                [
                    f"scopes/eng/verification/{mutant}.cfg",
                    f"{module}::test_assessment_fault[{mutant}]",
                ]
            )
        observations.append(observations[1].copy())
    values: dict = {
        "dotnetProjects": list(matrix.frameworks),
        "dotnetSources": [case_file],
        "pytestModules": [f for files in matrix.python.values() for f in files],
        "configurations": list(dict.fromkeys(path for path, _ in observations)),
        "pytestManifests": [PROJECT + "/pyproject.toml"],
        "nodeTests": [node_member + "/" + path for path in tests],
        "nodeWorkspace": True,
        "rubyProjects": [],
        "rubyTests": [],
    }
    tools = dict.fromkeys(
        ["python", "uv", "hk", "apm", "shfmt", "pkl", "github:tlaplus/tlaplus", "java"],
        "selected",
    )
    tools.update(
        {
            "node": "24, 26",
            "pnpm": "12",
            "dotnet": "11",
            "dotnet --version": "11",
            "dotnet --list-runtimes": "11",
        }
    )
    job = ci.Verdict(
        expansion=matrix,
        tools=tools,
        node_versions=["24", "26"],
        plan={
            "plan": {
                "coverage": "full",
                "inputs": values,
                "steps": dict.fromkeys(selection.STEPS, "required"),
            },
            "impact": {
                "subject": {
                    "target": "commit",
                    "checkout": request["candidate"],
                    "attempt": request["attempt"],
                    "head": source,
                    "base": request["base"],
                }
            },
        },
    )
    job.ledger.history(matrix.commits, True)
    for field in ("criteria", "automation", "deleted"):
        job.inputs[field] = []
    for suffix in ("", " trace", " plan", " models", " repository", " assessment"):
        job.inputs["eng build" + suffix] = payload.copy()
    for name, field in (
        ("C# test input", "dotnetSources"),
        ("TLC configuration", "configurations"),
    ):
        job.inputs[name] = values[field].copy()
        job.inputs[name + " observed"] = values[field].copy()
    for label in ("files", "trace", "plan", "eng build", "message " + source):
        job.exit(label, int(failure and label == "files"))
    command = {"tool": str(entry), "assemblyHash": bootstrap.digest(entry)}
    subject = {"candidate": request["candidate"], "attempt": request["attempt"]}

    def suite(label, items):
        job.select(label, items)
        job.exit(label, 0)
        if children and label == "repository":
            rows = [
                json.dumps([*item.rsplit(" ", 1), "passed", False]) for item in items
            ]
            rows.extend([json.dumps([OTHER, "call", "passed", True])] * 2)
            job.pytest_coverage(label, items, rows)
        else:
            job.coverage(label, items, [(item, "passed") for item in items])

    for project, assignments in [
        (
            ".",
            {
                "repository": [CASE, OTHER],
                "models": list(dict.fromkeys(case for _, case in observations)),
            },
        ),
        (PROJECT, {"isolated": ["test_read.py::test_read"]}),
    ]:
        suffix = "" if project == "." else " " + project
        label = "pytest execution" + suffix
        job.exit(label, 0)
        job.exit("pytest selection" + suffix, 0)
        job.inputs["eng build " + label] = payload.copy()
        job.tools["pytest selection" + suffix] = "3.15"
        prefix = root / project / ".venv"
        runtime = {
            "directory": str(root / project),
            "python": "3.15",
            "pytest": "9.2",
            "prefix": str(prefix),
            "executable": str(prefix / "bin/python"),
            "plugin": str(root / "repo/tests/ci_pytest.py"),
        }

        # Independent fixture observations from the native files in these
        # case IDs. Do not derive them from the requested module partition.
        def modules(nodes, directory=root / project):
            return sorted({str(directory / n.partition("::")[0]) for n in nodes})

        job.inputs["pytest selection" + suffix] = modules(
            node for group in assignments.values() for node in group
        )
        token = uuid.uuid4().hex
        order = dict(
            **subject,
            **command,
            checkout=str(root),
            project=project,
            invocation=token,
            assignments=assignments,
            runtime=runtime,
        )
        workers = []
        closed = {}
        for slot, nodes in assignments.items():
            logical = "python " + project if slot == "isolated" else slot
            suite(
                logical,
                [
                    node + " " + p
                    for node in nodes
                    for p in ("setup", "call", "teardown")
                ],
            )
            seal = {"phaseHash": DIGEST, "configurationHash": DIGEST}
            closed[slot] = seal.copy()
            session = dict(
                ticket=token + ":" + slot,
                phaseHash=DIGEST,
                runtime=runtime,
                cases=nodes,
                modules=modules(nodes),
                finish=0,
                returned=0,
            )
            workers.append(
                dict(
                    **seal,
                    slot=slot,
                    ticket=session["ticket"],
                    startedMs=2 * len(workers),
                    endedMs=2 * len(workers) + 1,
                    failed=False,
                    exit=0,
                    gaps=[],
                    drained=True,
                    session=session,
                )
            )
        job.ledger.admit(label, workers)
        job.pytest_executions[project] = dict(
            order=order,
            admitted=True,
            status="ok",
            exit=0,
            closed=closed,
            workers=workers,
            configurations={"models": observations} if project == "." else {},
        )
        job.ledger.refer(label, job.pytest_executions[project]["configurations"])

    for path, frameworks in matrix.frameworks.items():
        host = {"version": "11", "path": "/bin/dotnet", "digest": DIGEST}
        identity = dict(
            **subject,
            checkout=str(root),
            project=path,
            projectHash=DIGEST,
            host=host,
            invocation=uuid.uuid4().hex,
        )
        targets = {}
        msbuild = [host["path"], "msbuild", str(root / path)]
        job.dotnet_setup[path] = dict(
            **identity,
            restore={
                "exit": 0,
                "hash": DIGEST,
                "command": [*msbuild, "-target:Restore"],
            },
            targets=targets,
            frameworks=frameworks.copy(),
        )
        job.ledger.setups["native " + path] = dotnet_setup.fingerprint(
            job.dotnet_setup[path]
        )
        for tfm in frameworks:
            label = f"native {path} [{tfm}]"
            kind = matrix.builds[label]
            target: dict = dict(
                framework=tfm,
                kind=kind,
                directory="/build/" + tfm,
                build={
                    "exit": 0,
                    "hash": DIGEST,
                    "command": [*msbuild, "-target:Build", "-p:TargetFramework=" + tfm],
                },
                inputs=[],
            )
            targets[tfm] = target
            if kind == "helper":
                job.ledger.setups[label] = dotnet_setup.fingerprint(target)
                continue
            launch = dict(
                directory="/build/" + tfm,
                assembly="/build/" + tfm + "/Price.dll",
                targetHash=DIGEST,
                payloadHash=DIGEST,
                runner="mtp",
            )
            listing = [
                host["path"],
                launch["assembly"],
                "--list-tests",
                "json",
            ]
            target.update(
                launch,
                listing={"exit": 0, "hash": DIGEST, "command": listing},
                inputs=[case_file],
            )
            job.ledger.setups[label] = dotnet_setup.fingerprint(target)
            job.inputs[label] = target["inputs"].copy()
            job.inputs["eng " + label] = payload.copy()
            ids = ["read", "write"] if references else ["read"]
            if references:
                job.native_locations[label] = {
                    item: {"file": case_file, "method": item} for item in ids
                }
                job.ledger.refer(label, job.native_locations[label])
            suite(label, ids)
            job.exit("eng " + label, 0)
            record = dict(
                **identity,
                **command,
                **launch,
                framework=tfm,
                cases=ids.copy(),
                restoreHash=DIGEST,
                buildHash=DIGEST,
                listingHash=DIGEST,
                listCommand=listing.copy(),
                methodsHash="",
                methodsCommand=[],
            )
            job.dotnet_executions[label] = dict(
                admitted=True,
                order=record,
                exit=0,
                status="ok",
                observedHash=DIGEST,
                receipt=dict(
                    drained=True,
                    nativeExit=0,
                    outputHash=DIGEST,
                    command=dotnet_execution.command(record),
                ),
            )
            job.ledger.admit(label, job.dotnet_executions[label])

    for version in job.node_versions:
        prefix = f"node {version} {node_member}"
        token = uuid.uuid4().hex
        runtime = dict(
            **subject,
            node={"version": version, "path": "/bin/node", "digest": DIGEST},
            pnpm={"version": "12", "path": "/bin/pnpm", "digest": DIGEST},
            invocation=token,
            checkout="/build/checkout-" + token,
        )
        job.ledger.node_runtimes[version] = assessment.digest(
            assessment.encode(runtime)
        )
        member = dict(
            path=node_member,
            manifestHash=DIGEST,
            steps=matrix.commands[prefix].copy(),
            tests=tests.copy(),
        )
        job.node_setup[version] = dict(
            runtime=runtime,
            members=[member],
            discovery={node_member: 0},
            installExit=0,
            membersExit=0,
        )
        for step in matrix.commands[prefix]:
            label = prefix + " " + step
            job.inputs["eng " + label] = payload.copy()
            job.exit("eng " + label, 0)
            receipt: dict = dict(nativeExit=0, drained=True)
            if step == "test":
                job.ledger.node_listings[label] = DIGEST
                job.node_titles[label] = {node_case: "read"}
                job.ledger.refer(label, job.node_titles[label])
                suite(label, [node_case])
                receipt["outputHash"] = DIGEST
            elif step == "typecheck":
                job.exit(label, 0)
                job.inputs[label] = tests.copy()
                receipt["outputHash"] = DIGEST
            else:
                job.exit(label, 0)
                job.inputs[label] = [node_member + "/tests/delivery.mjs"]
            job.node_executions[label] = dict(
                admitted=True,
                order=dict(
                    **command,
                    runtime=runtime,
                    member=node_member,
                    manifestHash=DIGEST,
                    step=step,
                    cases=[node_case] if step == "test" else [],
                    files=tests.copy() if step == "typecheck" else [],
                    listingHash=DIGEST if step == "test" else "",
                ),
                status="ok",
                exit=0,
                receipt=receipt,
            )
            if step == "test:delivery":
                job.node_executions[label]["order"]["deliveryFile"] = (
                    "tests/delivery.mjs"
                )
            job.ledger.admit(label, job.node_executions[label])
    job.routes = [
        dict(
            owner=".",
            id="TEST-001",
            test="repo/tests/test_example.py",
            witness="test_one",
            config=CONFIG,
            requirement="test.md",
        ),
        dict(
            owner=".",
            id="TEST-002",
            manual="inspect the consumer",
            requirement="review.md",
        ),
    ]
    if references:
        job.routes.append(
            dict(
                owner=".",
                id="TEST-003",
                test=case_file,
                witness="read",
                requirement="cases.md",
            )
        )
    job.bases = {r["requirement"]: ["requirement.md"] for r in job.routes}
    job.decisions = [{"owner": ".", "id": "ADR-0001", "mode": "Test"}]
    job.trace = dict(
        guides=[{"owner": {"root": "."}}],
        observations={"files": {}, "scopes": []},
        requirements=[
            {"declaration": r.copy(), "bases": job.bases[r["requirement"]]}
            for r in job.routes
        ],
        decisions=[{"declaration": d.copy()} for d in job.decisions],
    )
    job.model_cases = {CONFIG: [("models", MODEL + " call")]}
    if verified is not None:
        job.plan = {k: verified[k] for k in ("plan", "impact")}
        trace = verified["trace"]
        job.trace = trace
        job.bases = {
            r["declaration"]["requirement"]: r["bases"] for r in trace["requirements"]
        }
        job.routes = [r["declaration"] for r in trace["requirements"]]
        job.decisions = [r["declaration"] for r in trace["decisions"]]
    job.bind()
    return job


def seal(job):
    for stage in STAGES:
        job.ledger.checkpoint(job, stage)


def packet(job, root, entry, request=REQUEST):
    seal(job)
    body = assessment.snapshot(job, request)
    return job.ledger.order(root, request, entry), body


def invoke(root, directory, entry, order, body, *, installed=None, raw=None):
    directory.mkdir(exist_ok=True)
    (directory / "order.json").write_bytes(assessment.encode(order))
    return subprocess.run(
        [*([installed] if installed else ["dotnet", entry]), "assess"],
        cwd=root,
        env={**os.environ, "CI_ASSESS_WORK": str(directory)},
        input=assessment.encode(body) if raw is None else raw,
        capture_output=True,
        timeout=40,
    )


def assess(
    job: ci.Verdict,
    entry: Path,
    work: Path,
    *,
    root: Path = ROOT,
    request: dict = REQUEST,
):
    order, body = packet(job, root, entry, request)
    directory = work / ("assessment-" + order["invocation"])
    result = invoke(root, directory, entry, order, body)
    response = json.loads(result.stdout)
    assert "assessment" in response, response
    assert result.stdout == (directory / "decision.json").read_bytes() + b"\n"
    decision = response["assessment"]
    assert decision["orderHash"] == bootstrap.digest(directory / "order.json")
    assert decision["evidenceHash"] == assessment.digest(assessment.encode(body))
    assert decision["request"] == request
    assert decision["invocation"] == order["invocation"]
    assert result.returncode == int(not decision["passed"])
    assert response["status"] == (
        "incomplete" if decision["gaps"] else "failed" if decision["failures"] else "ok"
    )
    return decision
