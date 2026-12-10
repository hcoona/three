# /// script
# requires-python = ">=3.14"
# dependencies = [
#   "jsonschema==4.26.0",
#   "openapi-spec-validator==0.7.2",
#   "PyYAML==6.0.3",
# ]
# ///
"""Check Worker HTTP examples against OpenAPI schemas and the TLA+ model."""

import base64
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from openapi_spec_validator import validate

type JsonMap = dict[str, Any]
type Row = dict[str, str | int]

HERE = Path(__file__).resolve().parent
MODELS = HERE.parent / "models"
TLA = HERE.parents[5] / "eng/scripts/tla.py"


def _check_examples(container: JsonMap, components: JsonMap) -> None:
    root = {"components": components, "allOf": [container["schema"]]}
    validator = Draft202012Validator(root)
    for example in container["examples"].values():
        validator.validate(example["value"])
    for name, value in container.get("x-invalid-examples", {}).items():
        if validator.is_valid(value):
            message = f"Malformed example {name!r} unexpectedly passed"
            raise ValueError(message)


def _operation(path: Path, route: str) -> JsonMap:
    spec = yaml.safe_load(path.read_text())
    validate(spec)
    op = spec["paths"][route]["post"]
    for body in (op["requestBody"], *op["responses"].values()):
        _check_examples(body["content"]["application/json"], spec["components"])
        for header in body.get("headers", {}).values():
            _check_examples(header, spec["components"])
    return op


def _messages(op: JsonMap, case: JsonMap) -> tuple[JsonMap, JsonMap]:
    def value(body: JsonMap, name: str) -> JsonMap:
        return body["content"]["application/json"]["examples"][name]["value"]

    request = value(op["requestBody"], case["request"])
    response = value(op["responses"][str(case["status"])], case["response"])
    return request, response


def _classify(value: str | None, reference: str, label: str) -> str:
    return label if value == reference else "other"


def _deploy_rows(op: JsonMap, fixture: JsonMap) -> list[Row]:
    rows = []
    for case in fixture["deploy"]:
        request, response = _messages(op, case)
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
                "revision": _classify(
                    request["sourceRevision"], revision, "r1"
                ),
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


def _exchange_rows(op: JsonMap, fixture: JsonMap) -> list[Row]:
    rows = []
    bucket = fixture["designatedBucket"]
    tick = fixture["secondsPerTick"]
    for case in fixture["exchange"]:
        request, response = _messages(op, case)
        matches = [
            order
            for order in fixture["issuerResults"]
            if order["child"] == response
        ]
        returned = matches[0] if len(matches) == 1 else {}
        rows.append(
            {
                "call": case["call"],
                "role": case["principal"],
                "policy": case["policy"],
                "status": case["status"],
                "bucket": _classify(
                    request["bucket"], bucket, "publish-bucket"
                ),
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


def _tla_set(rows: list[Row]) -> str:
    if not rows:
        message = "Missing contract examples"
        raise ValueError(message)
    records = [
        ", ".join(
            f"{key} |-> {json.dumps(value)}" for key, value in row.items()
        )
        for row in rows
    ]
    return "{\n" + ",\n".join(f"  [{fields}]" for fields in records) + "\n}"


def _check_model(deploy: list[Row], exchange: list[Row]) -> None:
    with TemporaryDirectory(prefix="worker-contract-examples-") as tmp:
        work = Path(tmp)
        for source in MODELS.glob("*.tla"):
            shutil.copyfile(source, work / source.name)
        model = work / "HttpFixture.tla"
        model.write_text(
            "---- MODULE HttpFixture ----\nEXTENDS UpdateHttpExamples\n"
            f"DeployData == {_tla_set(deploy)}\n"
            f"ExchangeData == {_tla_set(exchange)}\n====\n"
        )
        config = work / "HttpFixture.cfg"
        config.write_text(
            "SPECIFICATION Spec\nCONSTANTS Requests <- Single\n"
            "Calls <- ReadCall\n"
            "ParentOps <- ObjectOps\nDeployRows <- DeployData\n"
            "ExchangeRows <- ExchangeData\n"
            "INVARIANT ExamplesAgree\nCHECK_DEADLOCK FALSE\n"
        )
        subprocess.run(  # noqa: S603 - fixed repository TLC entry point
            [
                sys.executable,
                str(TLA),
                "tlc",
                "--timeout-seconds",
                "90",
                "--",
                "-workers",
                "1",
                "-fp",
                "0",
                "-config",
                str(config),
                str(model),
            ],
            cwd=work,
            check=True,
        )


if __name__ == "__main__":
    fixture = json.loads((HERE / "examples.json").read_text())
    deploy = _operation(HERE / "openapi.yaml", "/v1/deployments")
    broker = HERE.parents[2] / "r2-oidc-broker/docs/contracts/openapi.yaml"
    exchange = _operation(broker, "/v1/credentials")
    _check_model(
        _deploy_rows(deploy, fixture), _exchange_rows(exchange, fixture)
    )
    count = len(fixture["deploy"]) + len(fixture["exchange"])
    sys.stdout.write(f"Checked both OpenAPI documents and {count} cases.\n")
