"""PLATFORM-004: receive the full request and retain native discovery before dispatch."""

import json
from dataclasses import dataclass, field

from .trace_input import unique
from .trace_report import check_files

STEPS = {
    "files",
    "messages",
    "trace",
    "repository",
    "models",
    "isolated",
    "dotnet",
    "node",
    "ruby",
    "review",
}


def same_paths(values: object, expected: object) -> bool:
    # Set semantics: Python and the .NET producer can order the same
    # supplementary characters differently. Repeated names are not sets.
    return (
        isinstance(values, list)
        and isinstance(expected, list)
        and all(isinstance(v, str) for v in values)
        and len(values) == len(expected) == len(set(values))
        and set(values) == set(expected)
    )


def same_inputs(actual: dict, expected: dict) -> bool:
    return (
        actual.keys() == expected.keys()
        and actual["nodeWorkspace"] is expected["nodeWorkspace"]
        and all(
            same_paths(actual[name], value)
            for name, value in expected.items()
            if name != "nodeWorkspace"
        )
    )


def canonical(value: object) -> str:
    # Keep JSON true distinct from a numeric 1.
    return json.dumps(value, sort_keys=True, allow_nan=False)


def check_links(
    current: dict, trace: dict, roots: set[str], guided: set[str], files: set[str]
) -> None:
    """Check citations against the admitted trace, not by rereading Markdown."""
    targets = set()
    for link in trace["decisions"]:
        d = link["declaration"]
        direct = {d["record"], d["rule"].split("#")[0], d["harness"].split("#")[0]}
        if (link in current["decisions"]) != (
            d["owner"] in guided or bool(files & direct)
        ):
            raise ValueError(f"Inconsistent decision in impact: {d['id']}.")
        if link in current["decisions"]:
            targets.add((link["harnessOwner"], link["requirementId"]))

    supplied = {}
    for item in current["requirements"]:
        match item:
            case {
                "owner": str(owner),
                "id": str(key),
                "reasons": list(),
                "references": list(),
            } if len(item) == 4 and (owner, key) not in supplied:
                supplied[owner, key] = item
            case _:
                raise ValueError("Malformed or repeated impact obligation.")
    for row in trace["requirements"]:
        d = row["declaration"]
        pair = (d["owner"], d["id"])
        paths = set(row.get("references", []))
        paths.update(p.split("#")[0] for p in row["bases"])
        paths.update(d[k].split("#")[0] for k in ("requirement", "acceptance"))
        paths.update(
            d[k] for k in ("implementation", "test", "spec", "config") if k in d
        )
        refs = paths & files
        item = supplied.pop(pair, None)
        reasons = [
            reason
            for reason, present in (
                ("scope", pair[0] in roots),
                ("harness", pair in targets),
                ("reference", bool(refs)),
            )
            if present
        ]
        if not reasons and item is None:
            continue
        if (
            not item
            or not reasons
            or not same_paths(item["references"], list(refs))
            or not same_paths(item["reasons"], reasons)
        ):
            raise ValueError(f"Inconsistent references for {pair}.")
    if supplied:
        raise ValueError("Unknown impact obligation.")


def check_projection(
    current: dict, trace: dict, changed: set[str], paths: dict[str, str]
) -> None:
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
    parents = {g["parentRoot"] for g in current["guides"] if "parentRoot" in g}
    if guided != roots | parents:
        raise ValueError("Inconsistent guide chain.")
    # All endpoints come from this reply. Only check the supplied links;
    # never calculate a replacement impact closure.
    seen = set()
    for edge in current["reasons"]:
        match edge:
            case {"root": str(root), "reason": str(why)} if root in roots and why:
                source = edge.get("from")
                if "from" in edge and (
                    not isinstance(source, str) or source not in roots
                ):
                    raise ValueError("Unknown relation endpoint.")
                seen.add((root, why, source))
            case _:
                raise ValueError("Malformed impact reason.")
    required: set[tuple[str, str, str | None]] = {
        (root, "changed-file", None) for root in changed
    }
    if any(
        p.lower().endswith(".pkl") or p.startswith("repo/verification/catalog/")
        for p in paths
    ):
        required.update(
            (s["owner"]["root"], "catalog", None) for s in observations["scopes"]
        )
    ids = {
        s["owner"]["id"]: s["owner"]["root"]
        for s in observations["scopes"]
        if "id" in s["owner"]
    }
    for scope in observations["scopes"]:
        owner = scope["owner"]
        root = owner["root"]
        if (group := scope.get("directGroup")) and (root in roots or group in roots):
            required.update([(root, "member", group), (group, "direct-group", root)])
        for participant in owner.get("participants", []):
            peer = ids.get(participant)
            if peer is None:
                raise ValueError("Unknown participant in the verified view.")
            if root in roots or peer in roots:
                required.update(
                    [(root, "joint-contract", peer), (peer, "participant", root)]
                )
    if (
        len(seen) != len(current["reasons"])
        or seen != required
        or roots != {r for r, _, _ in seen}
    ):
        raise ValueError("Inconsistent scope explanations.")
    check_links(
        current, trace, roots, guided, {p for p, k in paths.items() if k != "D"}
    )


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
        or not same_inputs(discovery, inputs)
    ):
        raise ValueError("Different discovery work in plan.")
    remaining = paths.copy()
    changed: dict[str, str] = {}
    scopes = {row["owner"]["root"]: row for row in trace["observations"]["scopes"]}
    known = trace["observations"]["files"].copy()
    # A primary or helper is a direct claim even if no route names it.
    for root, scope in scopes.items():
        for project in scope["projects"]:
            path = root + "/" + project["path"]
            if known.setdefault(path, root) != root:
                raise ValueError(f"Conflicting project observation: {path}.")
    non_owner = False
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
                        } as site if (
                            len(site) == 3
                            and known.get(path, owner) == owner
                            and all(isinstance(p, str) and p for p in g)
                        ):
                            changed[path] = owner
                            continue
                        case {
                            "role": "configuration" | "deployment",
                            "guidance": list(g),
                        } as site if (
                            len(site) == 2
                            and path not in known
                            and all(isinstance(p, str) and p for p in g)
                        ):
                            non_owner = True
                            continue
        raise ValueError("Unexpected or repeated change in plan.")
    if remaining:
        raise ValueError("Incomplete change inventory.")
    limits = ["native-dependencies", "prior-inventory"]
    if non_owner:
        limits.append("non-owner-input")
    if not same_paths(unknowns, limits):
        raise ValueError("Inconsistent impact limits.")
    check_files(changed, scopes)
    check_projection(current, trace, set(changed.values()), paths)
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
