"""Check bounded Workflow Delivery models and their named negative controls."""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "src/private/app/workflow-delivery/docs/design/models"
TLC_INVARIANT_VIOLATED = 12
DEFAULT_TLC_TIMEOUT_SECONDS = 900.0
DEFAULT_MAX_JOBS = 4
CHECKS = (
    ("OfficialAnchorComposition", "OfficialAnchorProtocol", None),
    ("CiComponentComposition", "CiComponentComposition", None),
    ("CiAdoptedQualification", "CiAdoptedQualification", None),
    ("CiSelectionOracle", "CiAdoptedSelectionOracle", None),
    ("CiJoinOracle", "CiAdoptedJoinOracle", None),
    ("ReleaseComponentProtocol", "ReleaseComponentProtocol", None),
    ("ReleaseSystemRefinement", "ReleaseRefinementPython", None),
    ("ReleaseSystemRefinement", "ReleaseRefinementAssets", None),
    ("ReleasePreparationJoin", "ReleasePreparationJoin", None),
    ("PublicationWindow", "PortableAssetWindow", None),
    (
        "PublicationWindow",
        "PortableAssetChangedOriginal",
        "VisibleAssetsSuffice",
    ),
    (
        "PublicationWindow",
        "PortableAssetRecoveryWitness",
        "NoPortableSubsetRecovery",
    ),
    (
        "ReleasePreparationJoin",
        "ReleasePreparationJoinCounterexample",
        "ExactlyOnce",
    ),
    (
        "ReleasePreparationJoin",
        "ReleasePreparationJoinOverlapCounterexample",
        "OneOwnerPerFile",
    ),
    (
        "ReleasePreparationJoin",
        "ReleasePreparationJoinAttemptCounterexample",
        "NoMixedAttempts",
    ),
    (
        "ReleasePreparationJoin",
        "ReleasePreparationJoinBytesCounterexample",
        "ExactOriginals",
    ),
    (
        "ReleasePreparationJoin",
        "ReleasePreparationJoinLiveRerunCounterexample",
        "NoLiveRerun",
    ),
    (
        "ReleasePreparationJoin",
        "ReleasePreparationJoinRecoveryWitness",
        "NoFreshMultiFileSuccess",
    ),
    (
        "ReleasePreparationJoin",
        "ReleasePreparationJoinRetainedWitness",
        "NoRetainedRecoverySuccess",
    ),
    (
        "ReleasePreparationJoin",
        "ReleasePreparationJoinDryRerunWitness",
        "NoDryFullRerunSuccess",
    ),
    (
        "OfficialAnchorComposition",
        "AnchorAvailabilityWaitWitness",
        "NoAcknowledgedUploadWaitsForAvailability",
    ),
    (
        "OfficialAnchorComposition",
        "AnchorVersionOnlyRecoveryWitness",
        "NoVersionOnlyAnchorRecovery",
    ),
    (
        "OfficialAnchorComposition",
        "AnchorPostGateSatisfiedWitness",
        "NoPostGateObservedPrimaryPermitsAnchor",
    ),
    (
        "OfficialAnchorComposition",
        "AnchorIndependentLossWitness",
        "NoIndependentVerifyLossPreservesAnchorAttempt",
    ),
    (
        "OfficialAnchorComposition",
        "AnchorReadableRecoveryWitness",
        "NoReadablePrimarySkipAnchorRecovery",
    ),
    (
        "OfficialAnchorComposition",
        "AnchorBlindPostReceiptWitness",
        "NoBlindPostReceiptAnchorFailureBlocksRedispatch",
    ),
    (
        "ReleaseComponentProtocol",
        "ConflatedReadWriteTraitCounterexample",
        "GatedReadAloneImpliesUnobservedWriteSafe",
    ),
    (
        "ReleaseComponentProtocol",
        "DroppedSessionRefreshCounterexample",
        "PreGateObservationSufficesWithoutRefresh",
    ),
    (
        "ReleaseComponentProtocol",
        "GatedZeroWriteWitness",
        "NoGatedStoreZeroWriteSatisfaction",
    ),
    (
        "ReleaseComponentProtocol",
        "BlindOwnerCheckedRecoveryWitness",
        "NoBlindOwnerCheckedRecovery",
    ),
    (
        "ReleaseComponentProtocol",
        "ContainerRebuildConflictWitness",
        "NoContainerRebuildByteConflictBlocksRecovery",
    ),
    (
        "CiComponentComposition",
        "CiBridgeClosureCounterexample",
        "EndpointLocalRunnableClosureSuffices",
    ),
    (
        "CiComponentComposition",
        "CiFlatJoinCounterexample",
        "CheckOnlyJoinSuffices",
    ),
    (
        "CiAdoptedQualification",
        "CiAdoptedNativeInputCounterexample",
        "ModelInputsAloneSuffice",
    ),
    (
        "CiAdoptedQualification",
        "CiAdoptedModelInputCounterexample",
        "NativeInputsAloneSuffice",
    ),
    (
        "CiAdoptedQualification",
        "CiAdoptedMissingReceiptCounterexample",
        "DeliveredPassesSuffice",
    ),
    (
        "CiAdoptedQualification",
        "CiAdoptedAdvisoryGroupCounterexample",
        "OnlyRequiredGroupsSuffice",
    ),
    (
        "PublicationWindow",
        "OperationCountCounterexample",
        "CountBoundsAuthority",
    ),
)


class Oracle(NamedTuple):
    """Run one projection configuration and compare its output with a caller."""

    config: str
    prefix: str
    minimum_cases: int
    module: str | None = None


ORACLES = (
    Oracle("PublicationWindowOracle", "WD-WINDOW", 10),
    Oracle("VerifierReadGateOracle", "WD-GATE", 6),
    Oracle("AnchorAvailabilityOracle", "WD-AVAIL", 35),
    Oracle("OfficialAnchorCompletionOracle", "WD-ANCHOR-COMPLETE", 42),
    Oracle("CiJoinOracle", "WD-CI", 16),
    Oracle("CiSelectionOracle", "WD-SELECT", 16),
    Oracle(
        "CiAdoptedSelectionOracle", "WD-UNIT-SELECT", 88, "CiSelectionOracle"
    ),
    Oracle("CiAdoptedJoinOracle", "WD-UNIT-JOIN", 36, "CiJoinOracle"),
)

# Stable case identities consumed by the planner and collector handoffs.
HANDOFF_PROJECTIONS = {
    "CiAdoptedSelectionOracle": (
        "WD-UNIT-SELECT",
        5,
        {"selective", "full", "unresolved"},
        {
            f"{mode}:{adoption}:{path}"
            for mode in ("selective", "full")
            for adoption in ("adopted", "advisory-replay", "none", "invalid")
            for path in (
                "config",
                "module",
                "former-module",
                "checker",
                "source",
                "build-props",
                "oracle-test",
                "driver",
                "preset",
                "inert",
                "unknown",
            )
        },
    ),
    "CiAdoptedJoinOracle": (
        "WD-UNIT-JOIN",
        2,
        {"pass", "reject"},
        {
            f"{plan}:{fault}"
            for plan in ("required", "advisory")
            for fault in (
                "passed",
                "other-tree",
                "other-basis",
                "other-plan",
                "duplicate",
                "conflicting",
                "missing",
                "failed",
                "skipped",
                "cancelled",
                "timed-out",
                "unknown",
                "missing-group",
                "duplicate-group",
                "extra-group",
                "misplaced-group",
                "foreign-group-plan",
                "foreign-contract",
            )
        },
    ),
}


def _oracle_rows(output: str, prefix: str) -> list[str]:
    return sorted(
        json.loads(line).removeprefix(prefix + "|")
        for line in output.splitlines()
        if line.startswith(f'"{prefix}|')
    )


def _read_projection(
    config: str, output: str
) -> tuple[bool, str, list[str], str]:
    prefix, field_count, observations, expected = HANDOFF_PROJECTIONS[config]
    try:
        rows = _oracle_rows(output, prefix)
    except json.JSONDecodeError as exc:
        return False, config, [], f"{prefix}: invalid TLC output: {exc}"
    cases = {row.partition("|")[0] for row in rows}
    if cases != expected or len(rows) != len(cases):
        return (
            False,
            config,
            [],
            (
                f"{prefix}: {len(expected - cases)} missing, "
                f"{len(cases - expected)} unexpected, "
                f"{len(rows) - len(cases)} repeated cases"
            ),
        )
    for row in rows:
        fields = row.split("|")
        if len(fields) != field_count:
            return (
                False,
                config,
                [],
                f"{prefix}: expected {field_count} fields in {row!r}",
            )
        if fields[1] not in observations:
            return (
                False,
                config,
                [],
                f"{prefix}: invalid observation in {row!r}",
            )
    return True, config, rows, ""


def default_jobs() -> int:
    """Return bounded default parallel TLC worker count."""
    return min(DEFAULT_MAX_JOBS, max(1, os.cpu_count() or 1))


def _terminate_process_tree(proc: subprocess.Popen[str]) -> None:
    if os.name == "posix":
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
    else:
        proc.kill()


def run_tlc(
    module: str,
    config: str,
    timeout_seconds: float = DEFAULT_TLC_TIMEOUT_SECONDS,
) -> subprocess.CompletedProcess[str]:
    """Run one isolated single-worker TLC invocation."""
    cmd = [
        sys.executable,
        str(ROOT / "eng/scripts/tla.py"),
        "tlc",
        "-workers",
        "1",
        "-config",
        f"{config}.cfg",
        f"{module}.tla",
    ]
    with subprocess.Popen(
        cmd,
        cwd=MODELS,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=(os.name == "posix"),
    ) as proc:
        try:
            stdout, _ = proc.communicate(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            _terminate_process_tree(proc)
            proc.communicate()
            raise
        return subprocess.CompletedProcess(cmd, proc.returncode, stdout=stdout)


def _evaluate_check(
    item: tuple[str, str, str | None],
    timeout_seconds: float,
) -> tuple[bool, str, str]:
    module, config, rejected = item
    try:
        run = run_tlc(module, config, timeout_seconds=timeout_seconds)
    except subprocess.TimeoutExpired as exc:
        return (
            False,
            f"Checking {config} ({module})",
            f"TLC timed out after {timeout_seconds}s for {config}: {exc}",
        )
    if rejected is None:
        if run.returncode == 0:
            if config in HANDOFF_PROJECTIONS:
                passed, _, rows, error = _read_projection(config, run.stdout)
                prefix = HANDOFF_PROJECTIONS[config][0]
                return (
                    passed,
                    f"Checking {config} ({len(rows)} {prefix})",
                    error,
                )
            return True, f"Checking {config} ({module})\nVerified.", ""
    elif (
        run.returncode == TLC_INVARIANT_VIOLATED
        and f"Invariant {rejected} is violated" in run.stdout
    ):
        return (
            True,
            (f"Checking {config} ({module})\nRejected {rejected} as expected."),
            "",
        )
    return (
        False,
        f"Checking {config} ({module})",
        f"{run.stdout}\nUnexpected TLC result for {config}: {run.returncode}",
    )


def check_models(
    timeout_seconds: float = DEFAULT_TLC_TIMEOUT_SECONDS,
    jobs: int | None = None,
) -> bool:
    """Verify positive models and reject named negative controls."""
    max_workers = max(1, default_jobs() if jobs is None else jobs)
    ok = True
    with concurrent.futures.ThreadPoolExecutor(
        max_workers=max_workers
    ) as executor:
        results = executor.map(
            lambda item: _evaluate_check(item, timeout_seconds), CHECKS
        )
        for passed, out_msg, err_msg in results:
            print(out_msg, flush=True)
            if not passed:
                print(err_msg, file=sys.stderr)
                ok = False
    return ok


def _evaluate_oracle(
    oracle: Oracle,
    timeout_seconds: float,
) -> tuple[bool, str, list[str], str]:
    config = oracle.config
    try:
        run = run_tlc(oracle.module or config, config, timeout_seconds)
    except subprocess.TimeoutExpired as exc:
        return (
            False,
            config,
            [],
            f"TLC timed out after {timeout_seconds}s for {config}: {exc}",
        )
    if run.returncode:
        return False, config, [], run.stdout
    if config in HANDOFF_PROJECTIONS:
        return _read_projection(config, run.stdout)
    rows = _oracle_rows(run.stdout, oracle.prefix)
    cases = {row.partition("|")[0] for row in rows}
    if len(cases) < oracle.minimum_cases or len(cases) != len(rows):
        return False, config, [], f"{config}: missing or repeated TLC cases"
    return True, config, rows, ""


def compare_callers(
    root: Path,
    timeout_seconds: float = DEFAULT_TLC_TIMEOUT_SECONDS,
    jobs: int | None = None,
) -> int:
    """Compare controlled production calls against fresh TLC observations."""
    max_workers = max(1, default_jobs() if jobs is None else jobs)
    with concurrent.futures.ThreadPoolExecutor(
        max_workers=max_workers
    ) as executor:
        results = list(
            executor.map(
                lambda item: _evaluate_oracle(item, timeout_seconds), ORACLES
            )
        )
    for passed, config, rows, err_msg in results:
        if not passed:
            print(err_msg, file=sys.stderr)
            return 1
        (root / f"{config}.txt").write_text(
            "\n".join(rows) + "\n", encoding="utf-8"
        )
        print(f"{config}: {len(rows)} specification rows", flush=True)
    return subprocess.run(
        [
            "dotnet",
            "test",
            "--project",
            "tests/private/app/workflow-delivery/WorkflowDelivery.Tests.csproj",
            "-p:RestoreLockedMode=true",
            "--filter",
            "TestCategory=DeliveryTlcConformance",
            "--minimum-expected-tests",
            str(len(ORACLES)),
        ],
        cwd=ROOT,
        env={**os.environ, "WORKFLOW_DELIVERY_TLC_ORACLES": str(root)},
        check=False,
    ).returncode


def main() -> int:
    """Run the locked checker, accepting only the intended counterexamples."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conformance-only", action="store_true")
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=DEFAULT_TLC_TIMEOUT_SECONDS,
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=default_jobs(),
    )
    options = parser.parse_args()
    if options.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive.")
    if options.jobs <= 0:
        parser.error("--jobs must be positive.")
    if not options.conformance_only and not check_models(
        timeout_seconds=options.timeout_seconds, jobs=options.jobs
    ):
        return 1
    with tempfile.TemporaryDirectory(prefix="delivery-oracles-") as directory:
        return compare_callers(
            Path(directory),
            timeout_seconds=options.timeout_seconds,
            jobs=options.jobs,
        )


if __name__ == "__main__":
    sys.exit(main())
