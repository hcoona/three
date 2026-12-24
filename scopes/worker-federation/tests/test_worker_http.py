"""FED-002/003: replay synthetic application calls, separately from schema examples."""

import copy
import json
import re
from pathlib import Path

import pytest
from http_projection import JsonMap, deploy_rows, exchange_rows, messages, operation
from worker_fixture import (
    BROKER,
    DEPLOYER,
    OWNER,
    PARTICIPANTS,
    mutation,
    observe,
    stage,
)

from repo.tests.tlc import expect_invariant, expect_states, run_tlc


@pytest.fixture(scope="module")
def source(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return stage(tmp_path_factory.mktemp("local-workers"))


def documents() -> tuple[JsonMap, JsonMap, JsonMap]:
    cases = json.loads((OWNER / "verification/examples.json").read_bytes())
    deploy = operation(DEPLOYER / "docs/04-contracts/openapi.yaml", "/v1/deployments")
    exchange = operation(BROKER / "docs/04-contracts/openapi.yaml", "/v1/credentials")
    assert [(c["request"], c["principal"]) for c in cases["deploy"]] == [
        ("reviewed", "deployment"),
        ("changedBytes", "deployment"),
        ("reviewed", "publisher"),
    ]
    assert [
        (c["call"], c["request"], c["policy"], c["principal"])
        for c in cases["exchange"]
    ] == [
        (2, "write", "r1", "publisher"),
        (3, "write", "base", "publisher"),
        (4, "otherBucket", "r1", "publisher"),
        (5, "longLifetime", "r1", "publisher"),
        (6, "write", "base", "deployment"),
        (7, "write", "base", "unprotected-publisher"),
    ]
    return cases, deploy, exchange


def responses(
    source: Path, cases: JsonMap, deploy: JsonMap, changed: bool
) -> list[dict]:
    examples = [
        {"principal": case["principal"], "request": messages(deploy, case)[0]}
        for case in cases["deploy"]
    ]
    actual = observe(source, {**cases, "examples": examples, "scenarios": []})
    assert [r["status"] for r in actual] == [200, 200 if changed else 403, 401]
    for index, (case, response) in enumerate(zip(cases["deploy"], actual, strict=True)):
        status = response["status"]
        expected = (
            ["review", "upload", "send", "apply"]
            if status == 200
            else ["review"]
            if status == 403
            else []
        )
        assert response["calls"] == expected
        if changed and index == 1:
            assert response["body"] == actual[0]["body"]
        else:
            assert response["body"] == messages(deploy, case)[1]
        op = deploy["responses"][str(status)]
        if status in (401, 403):
            assert (
                response["challenge"]
                == op["headers"]["WWW-Authenticate"]["examples"][case["response"]][
                    "value"
                ]
            )
        else:
            assert response["challenge"] is None
        name = f"observed-{index}"
        op["content"]["application/json"]["examples"][name] = {
            "value": response["body"]
        }
        case.update(status=status, response=name)
    return deploy_rows(deploy, cases)


@pytest.mark.tlc
@pytest.mark.parametrize("case", ["documents", "foreign", "missing", "duplicate"])
def test_openapi(tmp_path: Path, case: str) -> None:
    cases, deploy, exchange = documents()
    check_examples(
        tmp_path, case, deploy_rows(deploy, cases), exchange_rows(exchange, cases)
    )


@pytest.mark.tlc
@pytest.mark.parametrize("case", ["deployer", "substitution", "digest"])
def test_http_examples(source: Path, tmp_path: Path, case: str) -> None:
    cases, deploy, exchange = documents()
    expected = deploy_rows(deploy, cases)
    issued = exchange_rows(exchange, cases)
    if case == "digest":
        source = mutation(
            source, tmp_path, DEPLOYER, "artifact.digest === expected &&", "true &&"
        )
    rows = responses(source, cases, deploy, case == "digest")
    if case != "digest":
        assert rows == expected
    check_examples(tmp_path, case, rows, issued)


def check_examples(
    tmp_path: Path, case: str, rows: list[dict], issued: list[dict]
) -> None:
    if case == "substitution":
        rows[0]["returnedDeployment"] = "other"
    if case == "foreign":
        issued[0]["returnedCall"] = 3
    if case == "missing":
        rows.pop()
    if case == "duplicate":
        issued[-1] = issued[-2]
    result = run_tlc(
        OWNER,
        tmp_path,
        "ObservedRows",
        "ObservedRows",
        participants=PARTICIPANTS,
        fingerprint=0,
        replay=[{"deploy": rows, "exchange": issued}],
        timeout=90,
    )
    if case in ("documents", "deployer"):
        expect_states(result, 1)
    else:
        fault = "AllInputs" if case in ("missing", "duplicate") else "ResponsesAgree"
        expect_invariant(result, fault, initial=True)
    for owner, module in (
        (OWNER, "UpdateHttpExamples"),
        (DEPLOYER, "DeploymentAdmission"),
        (BROKER, "ExchangePolicy"),
    ):
        assert f"Parsing file {owner}/specs/{module}.tla\n" in result.stdout


# The initial ledger and controlled platform use one call, v0 (bootstrap),
# v1 (the fixed reviewed input), d1. No real traffic or provider observation.
CASES = ("inflight", "lateRoute", "uncertain", "stale", "expired")


def project(name: str, record: JsonMap) -> list[JsonMap]:
    # Validate completeness apart from trace membership. Missing calls,
    # clock reads or replies must not be accepted as a legal shorter prefix.
    before = ["bootstrap", "base", "review", "upload", "send"]
    before += ["unknown", "apply"] if name == "uncertain" else ["apply", "confirm"]
    if name == "lateRoute":
        before.append("restore")
    before += ["route", "dispatch", "verifyKey"]
    if name == "inflight":
        before += ["restore", "base"]
    status = {"expired": 504, "stale": 401}.get(name, 200)
    times = {504: ["time1", "time3"], 401: ["time2"], 200: ["time1", "time2"]}[status]
    assert record["events"] == before + times
    assert record["status"] == status
    samples = record["events"][len(before) :]
    assert set(record) == (
        {"events", "status", "child"} if status == 200 else {"events", "status"}
    )
    steps: list[JsonMap] = []
    for event in record["events"]:
        if event == "verifyKey":
            continue  # Trusted key lookup is not an authorization.
        if event.startswith("time"):
            break
        if event == "upload":
            steps.append({"kind": "authorize"})
        if event == "send":
            steps.append({"kind": "bind"})
        step: JsonMap = {"kind": event}
        if event in {"upload", "send", "apply", "confirm", "route", "dispatch"}:
            step["version"] = "v1"
        if event == "base":
            step.update(kind="route", version="v0")
        if event in {"apply", "confirm"}:
            step["id"] = "d1"
        if event == "confirm":
            step["revision"] = "r1"
        steps.append(step)
    steps.extend([{"kind": "verify"}, {"kind": "prepare"}])
    capture = int(samples[0][-1])
    steps.extend({"kind": "tick"} for _ in range(capture))
    steps.append({"kind": "capture", "at": capture, "denied": status == 401})
    if status != 401:
        steps.extend([{"kind": "freeze"}, {"kind": "finish"}])
        committed = int(samples[1][-1])
        steps.extend({"kind": "tick"} for _ in range(committed - capture))
        if status == 200:
            child = record["child"]
            assert set(child) == {"bucket", "actions", "born", "ends"}
            steps.append({"kind": "deliver", "at": committed, **child})
        else:
            steps.append({"kind": "timeout", "at": committed})
    return steps


@pytest.fixture(scope="module")
def observed(source: Path) -> dict[str, JsonMap]:
    return dict(
        zip(CASES, observe(source, {"scenarios": CASES, "examples": []}), strict=True)
    )


def replay(tmp_path: Path, steps: list[JsonMap], blocked_at: int | None = None) -> None:
    result = run_tlc(
        OWNER,
        tmp_path,
        "HandoffReplay",
        "HandoffReplay",
        participants=PARTICIPANTS,
        replay=steps,
        fingerprint=0,
        timeout=90,
    )
    if blocked_at is None:
        expect_invariant(result, "NoCompleteMatch")
        cursors = re.findall(r"^/\\ cursor = (\d+)$", result.stdout, re.MULTILINE)
        assert list(map(int, cursors)) == list(range(len(steps) + 1))
    else:
        # Each consumed event has one reachable successor in this fixture.
        expect_states(result, blocked_at + 1)


@pytest.mark.tlc
@pytest.mark.parametrize("name", CASES)
def test_handoff(tmp_path: Path, observed: dict[str, JsonMap], name: str) -> None:
    replay(tmp_path, project(name, observed[name]))


@pytest.mark.tlc
@pytest.mark.parametrize("field,value", [("dispatch", "v0"), ("confirm", "d2")])
def test_misdirected(
    tmp_path: Path, observed: dict[str, JsonMap], field: str, value: str
) -> None:
    steps = project("lateRoute", observed["lateRoute"])
    (index,) = (i for i, e in enumerate(steps) if e["kind"] == field)
    steps[index]["version" if field == "dispatch" else "id"] = value
    replay(tmp_path, steps, index)


@pytest.mark.tlc
def test_extended_grant(source: Path, tmp_path: Path) -> None:
    altered = mutation(
        source,
        tmp_path,
        BROKER,
        "exp: issuedAt + scope.ttlSeconds,",
        "exp: issuedAt + scope.ttlSeconds + 60,",
    )
    (record,) = observe(altered, {"scenarios": ["inflight"], "examples": []})
    assert record["child"]["ends"] == 4
    steps = project("inflight", record)
    replay(tmp_path, steps, len(steps) - 1)


def test_incomplete_handoff(observed: dict[str, JsonMap]) -> None:
    for i in range(len(observed["inflight"]["events"])):
        broken = copy.deepcopy(observed["inflight"])
        broken["events"].pop(i)
        with pytest.raises(AssertionError):
            project("inflight", broken)
