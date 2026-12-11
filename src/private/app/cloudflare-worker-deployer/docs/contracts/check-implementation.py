# /// script
# requires-python = ">=3.14"
# dependencies = [
#   "jsonschema==4.26.0",
#   "openapi-spec-validator==0.7.2",
#   "PyYAML==6.0.3",
# ]
# ///
"""Check deployment responses against the TLA+ oracle."""

import copy
import json
import os
import runpy
import subprocess
import sys
from http import HTTPStatus
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

CONTRACTS = Path(__file__).resolve().parent
ROOT = CONTRACTS.parents[5]
HERE = ROOT / "tests/private/app/cloudflare-worker-deployer"


def _observe(
    checker: dict[str, Any],
    deploy: dict[str, Any],
    fixture: dict[str, Any],
    worker_source: Path | None = None,
) -> list[dict[str, Any]]:
    examples = [
        {
            "principal": case["principal"],
            "request": checker["_messages"](deploy, case)[0],
        }
        for case in fixture["deploy"]
    ]
    input_data = {**fixture, "examples": examples}
    env = os.environ.copy()
    env.pop("WORKER_SOURCE_MODULE", None)
    if worker_source:
        env["WORKER_SOURCE_MODULE"] = str(worker_source)
    result = subprocess.run(  # noqa: S603 - fixed local Node runner
        ["node", str(HERE / "observe-model.mjs")],  # noqa: S607
        input=json.dumps(input_data),
        stdout=subprocess.PIPE,
        check=True,
        text=True,
        cwd=ROOT,
        env=env,
    )
    observed = json.loads(result.stdout)
    if len(observed) != len(examples):
        message = "Missing deployment observations"
        raise ValueError(message)

    actual_operation = copy.deepcopy(deploy)
    actual_fixture = copy.deepcopy(fixture)
    for index, (case, response) in enumerate(
        zip(actual_fixture["deploy"], observed, strict=True)
    ):
        name = f"actual-{index}"
        status = str(response["status"])
        media = (
            actual_operation["responses"]
            .setdefault(status, {})
            .setdefault("content", {})
            .setdefault("application/json", {})
        )
        media.setdefault("examples", {})[name] = {"value": response["body"]}
        case["status"] = response["status"]
        case["response"] = name

    return checker["_deploy_rows"](actual_operation, actual_fixture)


def _expect_model_rejection(
    checker: dict[str, Any],
    rows: list[dict[str, Any]],
    exchange_rows: list[dict[str, Any]],
) -> None:
    original_run = subprocess.run

    def capture_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess:  # noqa: ANN401
        kwargs["stdout"] = subprocess.PIPE
        kwargs["stderr"] = subprocess.STDOUT
        kwargs["text"] = True
        return original_run(*args, **kwargs)

    try:
        subprocess.run = capture_run
        try:
            checker["_check_model"](rows, exchange_rows)
        except subprocess.CalledProcessError as error:
            invariant_error = "The invariant of ExamplesAgree is equal to FALSE"
            if invariant_error not in error.stdout:
                raise
        else:
            message = "The model accepted the negative control"
            raise AssertionError(message)
    finally:
        subprocess.run = original_run


def _main() -> None:
    checker = runpy.run_path(str(CONTRACTS / "check_examples.py"))
    fixture = json.loads((CONTRACTS / "examples.json").read_text())
    deploy = checker["_operation"](
        CONTRACTS / "openapi.yaml", "/v1/deployments"
    )
    broker = ROOT / "src/private/app/r2-oidc-broker/docs/contracts/openapi.yaml"
    exchange = checker["_operation"](broker, "/v1/credentials")
    exchange_rows = checker["_exchange_rows"](exchange, fixture)
    rows = _observe(checker, deploy, fixture)
    checker["_check_model"](rows, exchange_rows)
    sys.stdout.write(
        f"Model accepted {len(rows)} actual deployment responses.\n"
    )

    bad_rows = copy.deepcopy(rows)
    success = next(row for row in bad_rows if row["status"] == HTTPStatus.OK)
    success["returnedDeployment"] = "other"
    _expect_model_rejection(checker, bad_rows, exchange_rows)
    sys.stdout.write("Negative control rejected a substituted deployment ID.\n")

    source = CONTRACTS.parents[1] / "src/index.js"
    text = source.read_text()
    condition = "artifact.digest === expected &&"
    if text.count(condition) != 1:
        message = "Expected artifact digest check was not found exactly once"
        raise ValueError(message)
    with TemporaryDirectory(prefix="worker-model-mutation-") as tmp:
        work = Path(tmp)
        mutant = work / "mutant.mjs"
        mutant.write_text(text.replace(condition, "true &&", 1))
        (work / "node_modules").symlink_to(
            CONTRACTS.parents[1] / "node_modules", target_is_directory=True
        )
        (work / "profile.js").symlink_to(
            CONTRACTS.parents[1] / "src/profile.js"
        )
        (work / "github-oidc.js").symlink_to(
            CONTRACTS.parents[1] / "src/github-oidc.js"
        )
        mutated_rows = _observe(checker, deploy, fixture, mutant)
        _expect_model_rejection(checker, mutated_rows, exchange_rows)
    sys.stdout.write("Model rejected a real artifact-digest code mutation.\n")


if __name__ == "__main__":
    _main()
