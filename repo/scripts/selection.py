"""PLATFORM-004: receive the full request and retain native discovery before dispatch."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .trace_input import unique

if TYPE_CHECKING:
    from .ci import Verdict

STEPS = {
    "files",
    "messages",
    "trace",
    "repository",
    "models",
    "isolated",
    "dotnet",
    "node",
    "review",
}


def canonical(value: object) -> str:
    # Keep JSON true distinct from a numeric 1.
    return json.dumps(value, sort_keys=True, allow_nan=False)


def check_projection(current: dict, trace: dict, changed: set[str]) -> None:
    """A projection must cite supplied observations. Do not discover additional edges."""
    observations = trace["observations"]
    for key, source in (
        ("scopes", observations["scopes"]),
        ("guides", trace["guides"]),
        ("decisions", trace["decisions"]),
    ):
        supplied = {canonical(row) for row in current[key]}
        if len(supplied) != len(current[key]) or not supplied <= {
            canonical(row) for row in source
        }:
            raise ValueError(f"Invalid {key} projection.")
    roots = {r["owner"]["root"] for r in current["scopes"]}
    guided = {r["owner"]["root"] for r in current["guides"]}
    if not changed <= roots <= guided:
        raise ValueError("Missing changed scope or guide.")
    seen = set()
    for edge in current["reasons"]:
        match edge:
            case {"root": str(root), "reason": str(reason)} if root in roots and reason:
                if "from" in edge and (
                    not isinstance(edge["from"], str) or edge["from"] not in roots
                ):
                    raise ValueError("Unknown relation endpoint.")
                seen.add(root)
            case _:
                raise ValueError("Malformed impact reason.")
    if seen != roots:
        raise ValueError("Unexplained scope.")
    keys = {
        (r["declaration"]["owner"], r["declaration"]["id"])
        for r in trace["requirements"]
    }
    expected = {k for k in keys if k[0] in roots}
    expected.update(
        (r["harnessOwner"], r["requirementId"]) for r in current["decisions"]
    )
    for item in current["requirements"]:
        match item:
            case {
                "owner": str(owner),
                "id": str(key),
                "reasons": list(reasons),
                "references": list(),
            } if reasons and (owner, key) in keys:
                keys.remove((owner, key))
            case _:
                raise ValueError("Unknown or duplicate obligation in impact.")
    if expected & keys:
        raise ValueError("Incomplete scope obligations.")


def admit(
    data: bytes,
    request: dict[str, str],
    trace: dict | None,
    paths: dict[str, str],
    inputs: dict,
) -> dict:
    """Validate the actual handoff, not a reconstruction from test reports."""
    try:
        reply = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except RecursionError as error:
        raise ValueError("Invalid nested plan.") from error
    match reply:
        case {
            "status": "ok",
            "diagnostics": [],
            "trace": observed,
            "impact": {
                "subject": subject,
                "changes": list(changes),
                "unknowns": list(unknowns),
                "current": {
                    "scopes": list(),
                    "reasons": list(),
                    "guides": list(),
                    "decisions": list(),
                    "requirements": list(),
                } as current,
            } as impact,
            "plan": {
                "coverage": "full",
                "steps": dict(steps),
                "inputs": dict(discovery),
            } as plan,
        } if (
            len(reply) == 5
            and len(impact) == 4
            and len(current) == 5
            and len(plan) == 3
        ):
            pass
        case _:
            raise ValueError("Expected one complete candidate plan.")
    if (
        subject
        != {
            "base": request["base"],
            "head": request["head"],
            "checkout": request["candidate"],
            "attempt": request["attempt"],
            "target": "commit",
        }
        or trace is None
        or canonical(observed) != canonical(trace)
    ):
        raise ValueError("Plan subject or trace changed.")
    if (
        steps.keys() != STEPS
        or not all(isinstance(v, str) and v.strip() for v in steps.values())
        or type(discovery.get("nodeWorkspace")) is not bool
        or discovery != inputs
    ):
        raise ValueError("Different discovery work in plan.")
    if not all(k in unknowns for k in ("native-dependencies", "prior-inventory")):
        raise ValueError("Missing impact limits.")
    remaining = paths.copy()
    changed = set()
    known = trace["observations"]["files"]
    for change in changes:
        match change:
            case {"status": str(status), "path": str(path)} if (
                remaining.pop(path, None) == status
            ):
                if status == "D" and len(change) == 2:
                    continue
                if status in {"A", "M", "T"} and len(change) == 3:
                    match change.get("after"):
                        case {
                            "role": "owned",
                            "owner": str(owner),
                            "guidance": list(g),
                        } if known.get(path, owner) == owner and all(
                            isinstance(p, str) for p in g
                        ):
                            changed.add(owner)
                            continue
                        case {
                            "role": "configuration" | "deployment",
                            "guidance": list(),
                        } as site if (
                            len(site) == 2
                            and path not in known
                            and "non-owner-input" in unknowns
                        ):
                            continue
        raise ValueError("Unexpected or repeated change in plan.")
    if remaining:
        raise ValueError("Incomplete change inventory.")
    check_projection(current, trace, changed)
    return {"impact": impact, "plan": plan}


@dataclass
class Expansion:
    """Only native discovery inputs and build observations, not new owners."""

    commits: list[str] = field(default_factory=list)
    python: dict[str, list[str]] = field(default_factory=dict)
    frameworks: dict[str, list[str]] = field(default_factory=dict)
    builds: dict[str, str] = field(default_factory=dict)
    members: dict[str, list[str]] = field(default_factory=dict)
    commands: dict[str, list[str]] = field(default_factory=dict)


def reconcile(verdict: Verdict) -> None:
    """Close each selection against the same attempt. Preserve independent failures."""
    matrix = verdict.expansion
    if verdict.plan is None:
        verdict.gaps.add("plan")
    else:
        inputs = verdict.plan["plan"]["inputs"]
        for project in inputs["dotnetProjects"]:
            if project not in matrix.frameworks:
                verdict.gaps.add(f"restore {project}")
        if set(inputs["pytestModules"]) != {
            path for paths in matrix.python.values() for path in paths
        }:
            verdict.gaps.add("pytest module inventory")
        for key, label in (
            ("configurations", "TLC configuration"),
            ("dotnetSources", "C# test input"),
        ):
            if inputs[key] != verdict.inputs.get(label) or inputs[
                key
            ] != verdict.inputs.get(label + " observed"):
                verdict.gaps.add(label + " plan")
        if inputs["nodeWorkspace"] or inputs["nodeTests"]:
            requested = verdict.tools.get("node", "").split(", ")
            if not verdict.node_versions or sorted(requested) != sorted(
                verdict.node_versions
            ):
                verdict.gaps.add("node runtime selection")

    exits = {"eng build", "files", "trace", "plan", "pytest selection"}
    exits.update("message " + commit for commit in matrix.commits)
    suites = {"repository", "models"}
    if "" not in matrix.python:
        verdict.gaps.add("pytest projects")
    for label in matrix.python:
        if label:
            exits.add("pytest selection " + label)
            suites.add("python " + label)
    for project, frameworks in matrix.frameworks.items():
        if not frameworks:
            verdict.gaps.add("restore " + project)
        for framework in frameworks:
            name = f"native {project} [{framework}]"
            kind = matrix.builds.get(name)
            if kind == "tests":
                suites.add(name)
            elif kind != "helper":
                verdict.gaps.add(name + " build")
    for version in verdict.node_versions:
        members = matrix.members.get(version)
        if not members:
            verdict.gaps.add("node " + version + " members")
        for member in members or []:
            prefix = f"node {version} {member}"
            if prefix not in matrix.commands:
                verdict.gaps.add(prefix + " commands")
            for step in matrix.commands.get(prefix, []):
                name = prefix + " " + step
                exits.add(name)
                if step == "test":
                    suites.add(name)
    for name in verdict.exits.keys() - (exits | suites):
        verdict.gaps.add(name + " unexpected exit")
    for name in (exits | suites) - verdict.exits.keys():
        verdict.gaps.add(name + " exit")
    for name in suites | verdict.selections.keys() | verdict.outcomes.keys():
        cases = verdict.selections.get(name)
        if (
            name not in suites
            or not cases
            or set(cases) != verdict.outcomes.get(name, {}).keys()
        ):
            verdict.gaps.add(name + " cases")
