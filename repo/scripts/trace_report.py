"""PLATFORM-003: check the evidence in one full eng reply, without discovery."""

import json
from pathlib import Path

from . import acceptance, trace_input


def require_rows(
    expected: list[dict[str, str]], rows: list[dict], label: str
) -> dict[tuple[str, str], dict]:
    wanted = {(r["owner"], r["id"]): r for r in expected}
    if len(wanted) != len(expected):
        raise ValueError(f"Ambiguous expected {label} declarations.")
    seen = {}
    for row in rows:
        match row:
            case {"declaration": {"owner": str(owner), "id": str(key)} as declaration}:
                pair = (owner, key)
            case _:
                raise ValueError(f"Malformed {label} observation.")
        if pair in seen or wanted.get(pair) != declaration:
            raise ValueError(f"Different or repeated {label}: {owner} {key}.")
        seen[pair] = row
    if missing := wanted.keys() - seen.keys():
        raise ValueError(f"Missing {label}: {sorted(missing)}.")
    return seen


def check_scope(scope: dict, kinds: set[str]) -> None:
    """Check the wire shape and joins, not a second catalog evaluation."""
    owner = scope["owner"]
    root, kind = owner["root"], owner["kind"]
    asset = acceptance.assets(Path(root)).as_posix()
    if (kind == "repository") != (root == ".") or scope["assetRoot"] != asset:
        raise ValueError(f"Malformed scope root: {root!r}.")
    owner_fields = {"root", "kind"}
    scope_fields = {
        "owner",
        "assetRoot",
        "projects",
        "eligibleTests",
        "tests",
        "parentRoot",
    }
    match kind:
        case "component":
            owner_fields.update(("id", "primaryProject"))
            scope_fields.update(("contracts", "directGroup"))
            contracts = scope.get("contracts")
            if (
                not isinstance(contracts, dict)
                or not all(isinstance(v, str) and v for v in contracts.values())
                or not all(
                    isinstance(owner.get(k), str) and owner[k].strip()
                    for k in ("id", "primaryProject")
                )
            ):
                raise ValueError(f"Incomplete component: {root!r}.")
        case "joint-contract":
            owner_fields.add("participants")
            participants = owner.get("participants")
            if (
                not isinstance(participants, list)
                or not all(isinstance(p, str) and p.strip() for p in participants)
                or len(participants) < 2
                or len(set(participants)) != len(participants)
            ):
                raise ValueError(f"Missing participants for {root!r}.")
        case "group" | "repository":
            pass
        case _:
            raise ValueError(f"Unknown scope kind: {kind}.")
    if owner.keys() != owner_fields or scope.keys() - scope_fields:
        raise ValueError(f"Unexpected scope fields for {root!r}.")
    if kinds != (set(scope.get("contracts", {})) or {kind}):
        raise ValueError(f"Different declaration kinds for {root!r}.")
    primary = []
    paths = set()
    for project in scope["projects"]:
        match project:
            case {"path": str(path), "primary": bool(flag)} if (
                len(project) == 2 and path not in paths and path != "."
            ):
                trace_input.path(path)
                paths.add(path)
                if flag:
                    primary.append(path)
            case _:
                raise ValueError(f"Invalid project evidence for {root!r}.")
    if (root == "." and paths) or primary != (
        [owner["primaryProject"]] if kind == "component" else []
    ):
        raise ValueError(f"Inconsistent project evidence for {root!r}.")


def trace_observations(
    observations: dict, routes: list[dict[str, str]], guides: list[dict]
) -> tuple[dict[str, str], dict[str, dict]]:
    """Compare the projection to the same request's raw eng observations."""
    match observations:
        case {"scopes": list(scopes), "files": dict(files)} if len(observations) == 2:
            pass
        case _:
            raise ValueError("Missing verified trace observations.")
    kinds: dict[str, set[str]] = {}
    for route in routes:
        kinds.setdefault(route["owner"], set()).add(route["kind"])
    by_root = {}
    for scope in scopes:
        match scope:
            case {
                "owner": {"root": str(root), "kind": str()},
                "assetRoot": str(),
                "eligibleTests": list(),
                "projects": list(),
            } if root in kinds and root not in by_root:
                check_scope(scope, kinds[root])
                by_root[root] = scope
            case _:
                raise ValueError("Invalid trace scope observation.")
    if by_root.keys() != kinds.keys():
        raise ValueError("Missing verified trace scopes.")

    # Reject a repeated wire identity. Native identity extraction and
    # case-insensitive collision checks remain with eng.
    ids = [
        s["owner"]["id"] for s in by_root.values() if s["owner"]["kind"] == "component"
    ]
    if len(set(ids)) != len(ids):
        raise ValueError("Repeated component ID in verified observations.")

    expected = {}
    for root, scope in by_root.items():
        base = scope["assetRoot"]
        guide = {"owner": scope["owner"], "index": f"{base}/docs/README.md"}
        if files.get(guide["index"]) != root:
            raise ValueError(f"Missing verified document index for {root!r}.")
        inherited = []
        if root != ".":
            parent = scope.get("parentRoot")
            if (
                not isinstance(parent, str)
                or parent not in by_root
                or Path(parent) not in Path(root).parents
            ):
                raise ValueError(f"Missing verified parent for {root!r}.")
            guide["parentRoot"] = parent
            inherited = by_root[parent]["eligibleTests"]
        elif "parentRoot" in scope:
            raise ValueError("Unexpected repository parent.")
        if "directGroup" in scope:
            group = scope["directGroup"]
            if (
                not isinstance(group, str)
                or group not in by_root
                or by_root[group]["owner"]["kind"] != "group"
                or Path(group) not in Path(root).parents
            ):
                raise ValueError(f"Inconsistent group reference for {root!r}.")
        expected[root] = guide
        direct = []
        if "tests" in scope:
            suite = trace_input.path(scope["tests"])
            if suite.parent.as_posix() != base or suite.name.lower() != "tests":
                raise ValueError(f"Invalid direct suite for {root!r}.")
            direct.append(scope["tests"])
        if scope["eligibleTests"] != direct + inherited:
            raise ValueError(f"Inconsistent eligible suites for {root!r}.")
    for guide in guides:
        match guide:
            case {"owner": {"root": str(root)}} if guide == expected.pop(root, None):
                continue
        raise ValueError("Different or repeated trace guide.")
    if expected:
        raise ValueError("Missing trace guides.")
    check_files(files, by_root)
    return files, by_root


def check_files(files: dict[str, str], by_root: dict[str, dict]) -> None:
    children: dict[str, list[str]] = {root: [] for root in by_root}
    for root, scope in by_root.items():
        if root != ".":
            children[scope["parentRoot"]].append(root + "/")
    # A reported file cannot be outside its scope or inside a reported
    # child. Do not look up an alternative owner or fill in absent rows.
    for path, root in files.items():
        if (
            not isinstance(root, str)
            or root not in by_root
            or Path(root) not in trace_input.path(path).parents
            or path.startswith(tuple(children[root]))
        ):
            raise ValueError(f"Invalid file observation: {path}.")


def trace_evidence(
    code: int,
    data: bytes,
    routes: list[dict[str, str]],
    decisions: list[dict[str, str]] | None,
    bases: dict[str, list[str]],
) -> dict:
    """TraceEvidence.Admit compares identities, not policy or test results."""
    if code or not routes or decisions is None:
        raise ValueError("Trace process failed or declarations unavailable.")
    try:
        result = json.loads(data.decode("utf-8"), object_pairs_hook=trace_input.unique)
    except RecursionError as error:
        raise ValueError("Invalid nested trace document.") from error
    match result:
        case {
            "status": "ok",
            "diagnostics": [],
            "trace": {
                "guides": list(guides),
                "requirements": list(requirements),
                "decisions": list(links),
                "observations": dict(observations),
            } as trace,
        } if result.keys() == {"status", "diagnostics", "trace"} and trace.keys() == {
            "guides",
            "decisions",
            "observations",
            "requirements",
        }:
            pass
        case _:
            raise ValueError("Expected one complete checkout trace.")
    files, scopes = trace_observations(observations, routes, guides)
    promises = require_rows(routes, requirements, "requirement")
    constraints = require_rows(decisions, links, "decision")
    for row in promises.values():
        actual = row["declaration"]
        fields = {"declaration", "implementationOwner", "bases"}
        if not row.get("bases") or row["bases"] != bases.get(actual["requirement"]):
            raise ValueError(f"Different basis for {actual['requirement']}.")
        if related := acceptance.refinement_files(actual):
            fields.add("references")
            if row.get("references") != related:
                raise ValueError(f"Different refinement links for {actual['id']}.")
        if "test" in actual:
            fields.add("testOwner")
            path = actual["test"]
            witness = files.get(path)
            if witness is None or row.get("testOwner") != witness:
                raise ValueError(
                    f"Invalid evidence owner for {actual['owner']} {actual['id']}."
                )
            suite = scopes[witness].get("tests")
            if (
                suite is None
                or suite not in scopes[actual["owner"]]["eligibleTests"]
                or not path.startswith(suite + "/")
            ):
                raise ValueError(
                    f"Missing matching suite for {actual['owner']} {actual['id']}."
                )
        if (
            row.keys() != fields
            or any(
                files.get(actual[key].partition("#")[0]) != actual["owner"]
                for key in ("requirement", "acceptance", "spec", "config")
                if key in actual
            )
            or row["implementationOwner"] != files.get(actual["implementation"])
            or row["implementationOwner"] is None
        ):
            raise ValueError(
                f"Invalid evidence owner for {actual['owner']} {actual['id']}."
            )
    for row in constraints.values():
        match row:
            case {
                "ruleOwner": str(rule),
                "harnessOwner": str(owner),
                "requirementId": str(key),
            }:
                target = promises.get((owner, key))
                if (
                    row.keys()
                    == {"declaration", "ruleOwner", "harnessOwner", "requirementId"}
                    and files.get(row["declaration"]["record"])
                    == row["declaration"]["owner"]
                    and rule == files.get(row["declaration"]["rule"].partition("#")[0])
                    and owner
                    == files.get(row["declaration"]["harness"].partition("#")[0])
                    and target
                    and (row["declaration"]["mode"] != "Test" or "testOwner" in target)
                    and target["declaration"]["acceptance"]
                    == row["declaration"]["harness"]
                ):
                    continue
        raise ValueError("Missing or inconsistent qualified decision target.")
    return trace
