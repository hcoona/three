"""DEP-001/004/005: admission, activation, recovery and operator transport."""

import json
from pathlib import Path

import pytest

from repo.tests.tlc import expect_invariant, run_tlc
from repo.tests.worker_models import (
    Action,
    Search,
    check_preset,
    check_search,
    check_sources,
)

OWNER = Path(__file__).resolve().parents[1]
IMPORTS = (OWNER.parent / "r2-oidc-broker",)
PRESETS: dict[str, tuple[str, Search | Action | str]] = {
    "Admission": ("AdmissionChecks", Search(1152)),
    "Composition": ("WorkerUpdateComposition", Search(1906)),
    "Deployer": ("DeployerPortChecks", Search(169)),
    "DeployerMixed": ("DeployerPortChecks", Search(13)),
    "FairCompletion": ("WorkerUpdateComposition", Search(1022, 2)),
    "ForwardOnly": ("WorkerUpdateComposition", Search(46)),
    "ForwardUnknown": ("WorkerUpdateComposition", Action("NoApplyAfterLostReply")),
    "InitialCompletion": ("WorkerUpdateComposition", Search(383, 2)),
    "InitialDeployment": ("WorkerUpdateComposition", Search(713)),
    "InitialWitness": ("WorkerUpdateComposition", "NoInitialReport"),
    "IssuerOnly": ("UpdateControlChecks", "AuthorizedUploads"),
    "KnownGoodWitness": ("UpdateControlChecks", Action("OnlyBootstrapCanBeRestored")),
    "MisdirectedCommand": (
        "UpdateControlChecks",
        Action("RefinesDeployer", "DeployerInterface"),
    ),
    "MixedJobs": ("WorkerUpdateComposition", Search(66, 1)),
    "Protocol": ("UpdateProtocol", Search(760)),
    "RejectedInputs": ("WorkerUpdateComposition", Search(16)),
    "RepeatedRevision": ("WorkerUpdateComposition", Search(1906)),
    "RestoreRaceWitness": ("RestoreRace", "RestoreFencesLostCalls"),
    "RevisionOnlyReceipt": ("UpdateControlChecks", "ReportsMatchHistory"),
    "SameBytesProtocol": (
        "UpdateControlChecks",
        Action("RefinesProtocol", "UpdateProtocol"),
    ),
    "SameBytesSystem": ("UpdateControlChecks", Search(6166)),
    "SelectOnUpload": ("UpdateControlChecks", Action("RefinesSystem", "BrokerUpdate")),
    "SupersededReceiptWitness": (
        "UpdateControlChecks",
        Action("OnlyCurrentVersionReported"),
    ),
    "SwappedRestoreTarget": ("UpdateControlChecks", "SwappedRestoreExact"),
    "System": ("BrokerUpdate", Search(418)),
    "UncheckedReplyVersion": ("DeployerPortChecks", "ExactOffers"),
    "UncheckedRequest": ("UpdateControlChecks", "AuthorizedUploads"),
    "UncorrelatedUpload": (
        "UpdateControlChecks",
        Action("RefinesSystem", "BrokerUpdate"),
    ),
}


def test_deployment_inputs(tmp_path: Path) -> None:
    assert len(PRESETS) == 28
    assert PRESETS.keys() | {
        "MutationGuard",
        "OperatorHandoff",
        "PrematureInput",
        "IgnoreOperatorStop",
        "OneMoreWrite",
        "ReopenGuard",
        "GuardOracle",
    } == {path.stem for path in (OWNER / "verification").glob("*.cfg")}
    check_sources(OWNER, tmp_path / "sources", IMPORTS)


@pytest.mark.tlc
@pytest.mark.parametrize("config", PRESETS)
def test_worker_deployment(config: str, tmp_path: Path) -> None:
    model, expected = PRESETS[config]
    log = check_preset(OWNER, tmp_path, IMPORTS, model, config, expected)
    states = log.split("\nState ")
    if config == "SameBytesProtocol":
        assert "UncorrelatedUpload" in log
    elif config == "ForwardUnknown":
        before, after = states[-2:]
        assert "lost |-> {1}" in before and "ledger |-> {}" in before
        assert "<Activate " in after and 'selected |-> "v1"' in after
        assert "lost |-> {1}" in after and "reports |-> {}" in after
    elif config == "RestoreRaceWitness":
        for row, version in zip(states[-3:], ("v1", "v0", "v2"), strict=True):
            assert f'selected |-> "{version}"' in row
            assert "lost |-> {2}" in row and "reports |-> {}" in row
    elif config == "SupersededReceiptWitness":
        last = states[-1]
        assert "<Confirm " in last and 'selected |-> "v2"' in last
        assert 'version |-> "v1"' in last.split("reports |->")[1].split("}")[0]


@pytest.mark.tlc
@pytest.mark.parametrize(
    "config,expected",
    [
        ("OperatorHandoff", Search(9)),
        ("PrematureInput", "Authorized"),
        ("IgnoreOperatorStop", "Confirmed"),
    ],
    ids=["OperatorHandoff", "PrematureInput", "IgnoreOperatorStop"],
)
def test_operator_handoff(config: str, expected: Search | str, tmp_path: Path) -> None:
    check_preset(OWNER, tmp_path, (), "OperatorHandoff", config, expected)


@pytest.mark.tlc
def test_mutation_limits(tmp_path: Path) -> None:
    check_preset(OWNER, tmp_path, (), "MutationGuard", "MutationGuard", Search(314))


@pytest.mark.tlc
@pytest.mark.parametrize(
    "config, expected", [("OneMoreWrite", "Bounded"), ("ReopenGuard", Action("Sticky"))]
)
def test_guard_fault(tmp_path: Path, config: str, expected: str | Action) -> None:
    result = run_tlc(OWNER, tmp_path, "GuardOracle", config, fingerprint=0)
    if isinstance(expected, Action):
        assert (
            result.returncode == 13
            and f"Error: Action property {expected.property} is violated."
            in result.stdout
        ), result.stdout
    else:
        expect_invariant(result, expected)


@pytest.mark.tlc
def test_guard_rows(tmp_path: Path) -> None:
    trace = tmp_path / "guards"
    result = run_tlc(
        OWNER, tmp_path, "GuardOracle", "GuardOracle", trace=trace, fingerprint=0
    )
    check_search(result, Search(100, 1))
    rows: dict[tuple[str, ...], dict[int, int]] = {}
    for line in trace.read_text().splitlines():
        assert line.startswith("<<<<") and line.endswith(">>")
        plan, step, allow = json.loads(line.replace("<<", "[").replace(">>", "]"))
        observations = rows.setdefault(tuple(plan), {})
        assert step not in observations
        observations[step] = allow
    assert len(rows) == 8
    expected = []
    for actions, table in sorted(rows.items()):
        assert set(table) == set(range(1, len(actions) + 1))
        expected.append([list(actions), [table[i] for i in sorted(table)]])
    assert expected == json.loads((OWNER / "verification/guard.json").read_bytes())
