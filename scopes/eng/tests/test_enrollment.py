"""ENG-014: only the current checkout can extend the independent model lane."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from repo.tests.attempt import DIGEST, assess
from repo.tests.attempt import sample as attempt
from repo.tests.tlc import expect_invariant, expect_states, run_tlc
from repo.tests.worktrees import ROOT
from scopes.eng.tests.test_assessment import coherent
from scopes.eng.tests.test_execution import (
    ASSIGNED,
    ENG,
    MODEL,
    PLAIN,
    collect,
    execute,
    workspace,
)

MODULE = "scopes/Example/tests/test_checks.py"
FAMILY = MODULE + "::test_extra"
EXTRA = FAMILY + "[label[1]::other]"
SIBLING = FAMILY + "_other[1]"
CONFIG = "repo/verification/Example.cfg"


def sample(root: Path) -> None:
    workspace(root)
    path = root / MODULE
    path.parent.mkdir(parents=True)
    path.write_text(
        """import json, os
from pathlib import Path
import pytest

@pytest.mark.tlc
@pytest.mark.parametrize("value",[1],ids=["label[1]::other"])
def test_extra(tmp_path, value):
    ticket=os.environ["CI_PYTEST_TICKET"]
    Path("issued").write_text(ticket)
    assert tmp_path.is_dir()
    config=str(Path("repo/verification/Example.cfg").absolute())
    case= os.environ["PYTEST_CURRENT_TEST"].removesuffix(" (call)")
    with Path(os.environ["CI_TLC_REPORT"]).open("a") as stream:
        for _ in range(2):
            print(json.dumps([ticket,config,case]),file=stream)
    assert not Path("fail").exists()

@pytest.mark.tlc
@pytest.mark.parametrize("value",[1])
def test_extra_other(tmp_path, value):
    assert os.environ["CI_PYTEST_TICKET"].endswith(":models")
"""
    )
    (root / CONFIG).parent.mkdir(parents=True)
    (root / CONFIG).touch()
    (root / "pyproject.toml").write_text(
        "[tool.eng]\nindependent-tlc = " + json.dumps([FAMILY]) + "\n"
    )


def override(root: Path) -> None:
    with (root / MODULE).open("a") as stream:
        stream.write(
            "\n@pytest.fixture\ndef tmp_path(tmp_path_factory): return tmp_path_factory.mktemp('other')\n"
        )


def proposal(base: Path, tool: Path, kind: str):
    root = base / "project"
    root.mkdir(parents=True)
    sample(root)
    work = base / "batch"
    config = root / "pyproject.toml"
    expected = {k: v.copy() for k, v in ASSIGNED.items()}
    if kind == "original":
        config.unlink()
    if kind == "fixture":
        override(root)
    slot = "models" if kind in ("original", "fixture") else "independent"
    expected[slot].append(EXTRA)
    expected["models"].append(SIBLING)
    order, env = collect(root, work, tool, expected=expected)
    if kind != "original":
        assert (
            order["runtime"]["enrollmentHash"]
            == hashlib.sha256(config.read_bytes()).hexdigest()
        )
    selection = work / "selection.json"
    inventory = json.loads(selection.read_bytes())
    claimed = order["assignments"]
    if kind in ("other", "mixed", "swapped"):
        if kind != "mixed":
            claimed["independent"].remove(EXTRA)
            claimed["models"].append(EXTRA)
        if kind != "swapped":
            claimed["models"].remove(SIBLING)
            claimed["independent"].append(SIBLING)
            inventory["cases"] = [[c, s] for s, nodes in claimed.items() for c in nodes]
    if kind == "unbound":
        for record in (order, inventory):
            del record["runtime"]["enrollmentHash"]
    if kind == "changed":
        config.write_text(config.read_text() + "# same families, not the same input\n")
    if kind == "linked":
        config.symlink_to(config.rename(root / "target.toml"))
    if kind in ("duplicate", "malformed", "duplicateKey"):
        if kind == "duplicateKey":
            config.write_text(
                config.read_text() + "independent-tlc = " + json.dumps([FAMILY]) + "\n"
            )
        else:
            config.write_text(
                "[tool.eng]\nindependent-tlc = "
                + json.dumps([FAMILY, FAMILY if kind == "duplicate" else 42])
                + "\n"
            )
        for record in (order, inventory):
            record["runtime"]["enrollmentHash"] = hashlib.sha256(
                config.read_bytes()
            ).hexdigest()
    if kind == "drift":
        override(root)
    if kind == "failure":
        (root / "fail").touch()
    selection.write_text(json.dumps(inventory))
    return root, work, order, env


@pytest.mark.tlc
def test_enrollment_oracle(tmp_path: Path, eng_assembly: Path):
    trace = tmp_path / "orders"
    result = run_tlc(
        ENG,
        tmp_path,
        "EnrollmentOracle",
        "EnrollmentOracle",
        participants=(ROOT / "repo",),
        trace=trace,
    )
    expect_states(result, 381, branches=1)
    remaining = set(
        "original enrolled fixture failure drift other mixed unbound changed linked duplicate malformed swapped".split()
    )
    for line in trace.read_text().splitlines():
        kind, status = json.loads("[" + line[2:-2] + "]")
        remaining.remove(kind)
        root, work, order, env = proposal(tmp_path / kind, eng_assembly, kind)
        result = execute(root, order, env)
        response = json.loads(result.stdout)
        assert result.returncode == int(status != "ok"), (kind, response)
        if status == "refused":
            assert (
                "execution" not in response
                and response["diagnostics"][0]["code"] == "invalid-execution"
            )
            assert not (root / "ran").exists() and not (root / "issued").exists()
            assert not any((work / s).exists() for s in ASSIGNED)
            continue
        assert response["status"] == status and response["execution"]["order"] == order
        workers = {w["slot"]: w for w in response["execution"]["workers"]}
        regular, independent, models = (
            workers[k] for k in ("repository", "independent", "models")
        )
        assert models["startedMs"] >= max(regular["endedMs"], independent["endedMs"])
        assert regular["exit"] == 0 and not regular["gaps"]
        if kind == "drift":
            assert not (root / "issued").exists()
            assert all(
                row["exit"] == 4 and row["gaps"] for row in (independent, models)
            )
            continue
        slot = "models" if kind in ("original", "fixture") else "independent"
        assert (root / "issued").read_text() == order["invocation"] + ":" + slot
        assert independent["exit"] == int(kind == "failure") and models["exit"] == 0
        assert (
            PLAIN in independent["session"]["cases"]
            and MODEL in models["session"]["cases"]
        )
        for name, row in workers.items():
            assert not row["gaps"] and row["drained"]
            assert row["session"]["runtime"] == order["runtime"]
            assert sorted(row["session"]["cases"]) == sorted(order["assignments"][name])
    assert not remaining


def test_duplicate_enrollment_key(tmp_path: Path, eng_assembly: Path):
    root, work, order, env = proposal(tmp_path, eng_assembly, "duplicateKey")
    result = execute(root, order, env)
    assert result.returncode == 1 and "execution" not in json.loads(result.stdout)
    assert not any((work / s).exists() for s in ASSIGNED)


@pytest.mark.tlc
@pytest.mark.parametrize(
    "config", ["TrustNewFamily", "AnyApproved", "StaleEnrollment", "ChangePartition"]
)
def test_enrollment_fault(config: str, tmp_path: Path):
    expect_invariant(
        run_tlc(
            ENG, tmp_path, "EnrollmentOracle", config, participants=(ROOT / "repo",)
        ),
        "NoEarlyLaunch",
    )


@pytest.mark.parametrize("profile", ["bound", "absent", "truncated", "isolated"])
def test_enrollment_evidence(profile: str, eng_assembly: Path, tmp_path: Path):
    """The assessor verifies runtime references without a second discovery."""
    job = attempt(eng_assembly, references=True)
    batch = job.pytest_executions["."]
    order = batch["order"]
    slots = order["assignments"]
    slots["independent"] = slots["models"][1:]
    slots["models"] = slots["models"][:1]
    if profile != "absent":
        order["runtime"]["enrollmentHash"] = (
            DIGEST if profile != "truncated" else "short"
        )
    if profile == "isolated":
        isolated = next(
            record
            for project, record in job.pytest_executions.items()
            if project != "."
        )
        isolated["order"]["runtime"]["enrollmentHash"] = DIGEST
    batch["workers"][1]["session"]["cases"] = slots["models"]
    worker = deepcopy(batch["workers"][0])
    ticket = order["invocation"] + ":independent"
    worker.update(slot="independent", ticket=ticket)
    worker["session"].update(ticket=ticket, cases=slots["independent"])
    batch["workers"].append(worker)
    batch["closed"]["independent"] = batch["closed"]["repository"].copy()
    configs = batch["configurations"]
    configs["independent"] = configs["models"][1:]
    configs["models"] = configs["models"][:1]
    job.exit("independent", 0)
    coherent(job)
    result = assess(job, eng_assembly, tmp_path)
    assert not result["failures"]
    assert result["passed"] == (profile == "bound")
    if profile != "bound":
        assert len(result["gaps"]) == 1 and result["gaps"][0].startswith(
            "pytest execution"
        )


def test_rebound_tmp_fixture(tmp_path: Path, eng_assembly: Path):
    """Re-registering the original function may change its lifetime."""
    root = tmp_path / "project"
    root.mkdir()
    sample(root)
    expected = {k: v.copy() for k, v in ASSIGNED.items()}
    expected["models"].extend([EXTRA, SIBLING])
    with (root / MODULE).open("a") as stream:
        stream.write(
            "\nfrom _pytest import tmpdir\ntmp_path=pytest.fixture(scope='module')(tmpdir.tmp_path.__wrapped__)\n"
        )
    collect(root, tmp_path / "selection", eng_assembly, expected=expected)
