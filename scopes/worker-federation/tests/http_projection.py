"""FED-002: project both inherited OpenAPI examples and observed deployments."""

import base64
import hashlib
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from openapi_spec_validator import validate

type JsonMap = dict[str, Any]
type Row = dict[str, str | int]


def _check_examples(container: JsonMap, components: JsonMap) -> set[str]:
    assert container["examples"]
    root = {"components": components, "allOf": [container["schema"]]}
    validator = Draft202012Validator(root)
    for example in container["examples"].values():
        validator.validate(example["value"])
    for name, value in container.get("x-invalid-examples", {}).items():
        if validator.is_valid(value):
            message = f"Malformed example {name!r} unexpectedly passed"
            raise ValueError(message)
    return set(container.get("x-invalid-examples", {}))


def operation(path: Path, route: str) -> JsonMap:
    spec = yaml.safe_load(path.read_text())
    assert spec["openapi"] == "3.1.1" and list(spec["paths"]) == [route]
    validate(spec)
    rejected = set()
    op = spec["paths"][route]["post"]
    assert set(op["responses"]) == {"200", "400", "401", "403", "503", "504"}
    for body in (op["requestBody"], *op["responses"].values()):
        rejected |= _check_examples(
            body["content"]["application/json"], spec["components"]
        )
        for header in body.get("headers", {}).values():
            rejected |= _check_examples(header, spec["components"])
    assert rejected == {"bareChallenge"} | (
        {"callerSelectsTarget", "newlineInRevision", "newlineInBundle", "invalidBase64"}
        if route == "/v1/deployments"
        else {"unsupportedAction", "zeroLifetime", "incompleteChild", "parentField"}
    )
    return op


def messages(op: JsonMap, case: JsonMap) -> tuple[JsonMap, JsonMap]:
    def value(body: JsonMap, name: str) -> JsonMap:
        return body["content"]["application/json"]["examples"][name]["value"]

    request = value(op["requestBody"], case["request"])
    response = value(op["responses"][str(case["status"])], case["response"])
    return request, response


def _classify(value: str | None, reference: str, label: str) -> str:
    return label if value == reference else "other"


def deploy_rows(op: JsonMap, fixture: JsonMap) -> list[Row]:
    rows = []
    for case in fixture["deploy"]:
        request, response = messages(op, case)
        bundle = base64.b64decode(request["bundle"], validate=True)
        bundle.decode("utf-8")
        if base64.b64encode(bundle).decode("ascii") != request["bundle"]:
            message = "Noncanonical base64 in the deployment example"
            raise ValueError(message)
        revision = fixture["reviewedRevision"]
        receipt = fixture["activation"]
        rows.append(
            {
                "role": case["principal"],
                "status": case["status"],
                "revision": _classify(request["sourceRevision"], revision, "r1"),
                "bundle": _classify(
                    hashlib.sha256(bundle).hexdigest(),
                    fixture["reviewedBundleSha256"],
                    "bundle-a",
                ),
                "returnedRevision": _classify(
                    response.get("sourceRevision"), revision, "r1"
                ),
                "returnedVersion": _classify(
                    response.get("workerVersionId"),
                    receipt["workerVersionId"],
                    "v1",
                ),
                "returnedDeployment": _classify(
                    response.get("deploymentId"), receipt["deploymentId"], "d1"
                ),
            }
        )
    return rows


def _ticks(seconds: int, seconds_per_tick: int) -> int:
    ticks, remainder = divmod(seconds, seconds_per_tick)
    if remainder:
        message = "The example lifetime must map to whole model ticks"
        raise ValueError(message)
    return ticks


def exchange_rows(op: JsonMap, fixture: JsonMap) -> list[Row]:
    rows = []
    bucket = fixture["designatedBucket"]
    tick = fixture["secondsPerTick"]
    for case in fixture["exchange"]:
        request, response = messages(op, case)
        matches = [
            order for order in fixture["issuerResults"] if order["child"] == response
        ]
        returned = matches[0] if len(matches) == 1 else {}
        rows.append(
            {
                "call": case["call"],
                "role": case["principal"],
                "policy": case["policy"],
                "status": case["status"],
                "bucket": _classify(request["bucket"], bucket, "publish-bucket"),
                "preset": request["permission"],
                "ticks": _ticks(request["ttlSeconds"], tick),
                "returnedCall": returned.get("call", 0),
                "returnedBucket": _classify(
                    returned.get("bucket"), bucket, "publish-bucket"
                ),
                "returnedPreset": returned.get("permission", "unavailable"),
                "returnedTicks": _ticks(returned.get("ttlSeconds", 0), tick),
            }
        )
    return rows
