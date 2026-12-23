"""Offline SpotReservations traces with self-authored requests and receipts."""

import multiprocessing
import os
from dataclasses import replace
from hashlib import sha256
from unittest.mock import Mock

import pytest

from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.training.spot_reservations import (
    Attempt,
    Reservation,
    Settlement,
    SpotLedger,
    Status,
)


def _hash(label):
    return sha256(label.encode()).hexdigest()


_FIRST = Attempt(
    "a",
    "gpu_job",
    _hash("target"),
    _hash("input"),
    _hash("job"),
    60,
    900,
    "owner",
)
_STORAGE = replace(
    _FIRST, attempt_id="storage", operation="storage_only", queue_seconds=0
)
_RETRY = replace(_FIRST, attempt_id="b")
_BOUND = Reservation(_FIRST, 10_000_000, 1_000, _hash("estimate"))
_NEXT = replace(_BOUND, attempt=_RETRY, bound_sha256=_hash("second"))
_ENDED = Status(_FIRST, "ended", _hash("terminal"))
_PAID = Settlement(_FIRST, 1, 1, _hash("cost"), _hash("clean"))


@pytest.fixture
def ledger(tmp_path):
    """Authorize one new private ledger for this test only."""
    controller = SpotLedger(tmp_path / "controller", _FIRST.identity_sha256)
    return controller, controller.initialize(authorized_new=True)


def _refused(controller, head, bound, reason):
    effects = []
    with pytest.raises(StopConditionError, match=reason):
        controller.dispatch(head, bound.attempt, bound, effects.append)
    assert effects == []


def _close(controller, head, attempt):
    ended = controller.record(head, replace(_ENDED, attempt=attempt))
    return controller.record(ended, replace(_PAID, attempt=attempt))


def test_only_explicit_fresh_initialization(tmp_path):
    """Missing history, even inside an initialized directory, cannot reset."""
    controller = SpotLedger(tmp_path / "new", _FIRST.identity_sha256)
    with pytest.raises(StopConditionError, match="not authorized"):
        controller.initialize(authorized_new=False)
    effect = Mock()
    with pytest.raises(FileNotFoundError):
        controller.dispatch(_hash("missing"), _FIRST, _BOUND, effect)
    head = controller.initialize(authorized_new=True)
    with pytest.raises(FileExistsError):
        controller.initialize(authorized_new=True)
    (controller.directory / "history.log").unlink()
    with pytest.raises(FileNotFoundError):
        controller.dispatch(head, _FIRST, _BOUND, effect)
    with pytest.raises(FileExistsError):
        controller.initialize(authorized_new=True)
    effect.assert_not_called()


def test_no_history_created_under_an_unrelated_checkout(tmp_path):
    """Even a linked checkout outside the project is not private storage."""
    other = tmp_path / "other"
    other.mkdir()
    (other / ".git").write_text("gitdir: elsewhere\n")
    alias = tmp_path / "alias"
    alias.symlink_to(other, target_is_directory=True)
    controller = SpotLedger(alias / "new", _FIRST.identity_sha256)
    with pytest.raises(StopConditionError, match="Git checkout"):
        controller.initialize(authorized_new=True)
    assert not (other / "new").exists()


def test_recheck_worktree_boundary_before_dispatch(ledger):
    """The location can become a checkout after the initial check."""
    controller, initial = ledger
    path = controller.directory / "history.log"
    original = path.read_bytes()
    (controller.directory.parent / ".git").mkdir()
    _refused(controller, initial, _BOUND, "Git checkout")
    assert path.read_bytes() == original


def test_history_integrity_and_known_head(ledger):
    """Distinguish a stale writer, rollback, edit and torn final record."""
    controller, initial = ledger
    path = controller.directory / "history.log"
    old = path.read_bytes()
    head = controller.dispatch(initial, _FIRST, _BOUND, Mock())
    full = path.read_bytes()
    assert full.startswith(old)
    _refused(controller, initial, _NEXT, "Stale head")
    path.write_bytes(old)
    _refused(controller, head, _NEXT, "Missing known head")
    path.write_bytes(full.replace(b"10000000", b"10000001"))
    _refused(controller, head, _NEXT, "Corrupt")
    path.write_bytes(full[:-1])
    _refused(controller, head, _NEXT, "Corrupt")


def test_binding_checked_before_effect_and_reconciliation(ledger):
    """The bound, controller and receipts must name the same exact request."""
    controller, head = ledger
    other = replace(controller, identity_sha256=_hash("other"))
    _refused(other, head, _BOUND, "Identity mismatch")
    _refused(
        controller,
        head,
        replace(
            _BOUND,
            attempt=replace(_FIRST, identity_sha256=other.identity_sha256),
        ),
        "Identity mismatch",
    )
    effect = Mock()
    mismatches = [
        replace(_FIRST, input_sha256=_hash("changed")),
        replace(_FIRST, job_sha256=_hash("changed")),
        replace(_FIRST, cleanup_owner="different"),
        replace(_FIRST, timeout_seconds=850),
    ]
    for changed in mismatches:
        with pytest.raises(StopConditionError, match="mismatched bound"):
            controller.dispatch(head, changed, _BOUND, effect)
    effect.assert_not_called()
    reserved = controller.dispatch(head, _FIRST, _BOUND, effect)
    with pytest.raises(StopConditionError, match="Invalid attempt transition"):
        controller.record(reserved, replace(_ENDED, phase="idle"))
    with pytest.raises(StopConditionError, match="SHA-256"):
        controller.record(reserved, replace(_ENDED, evidence_sha256=""))
    for changed in mismatches:
        with pytest.raises(StopConditionError, match="attempt binding"):
            controller.record(reserved, replace(_ENDED, attempt=changed))
    assert controller.inspect(head).events == [_BOUND]


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"microdollars": -1}, id="negative"),
        pytest.param({"gpu_seconds": True}, id="boolean"),
        pytest.param({"microdollars": 1.5}, id="fractional"),
        pytest.param({"bound_sha256": ""}, id="missing-evidence"),
        pytest.param({"gpu_seconds": 899}, id="short-window"),
        pytest.param({"gpu_seconds": 0}, id="job-with-no-allocation"),
    ],
)
def test_unknown_or_inadequate_bound_cannot_dispatch(ledger, change):
    """Missing evidence, non-integers or a short window are not quotes."""
    controller, head = ledger
    effect = Mock()
    with pytest.raises(StopConditionError, match=r"integer|SHA-256|allocation"):
        controller.dispatch(head, _FIRST, replace(_BOUND, **change), effect)
    effect.assert_not_called()
    assert controller.inspect(head).events == []


@pytest.mark.parametrize(
    ("cost", "seconds", "ceiling"),
    [(90_000_001, 900, "Cost"), (1, 85_401, "GPU")],
)
def test_either_ceiling_alone_refuses_after_smaller_actuals(
    ledger, cost, seconds, ceiling
):
    """Detect costOnly and timeOnly decisions at a one-unit excess."""
    controller, head = ledger
    reserved = controller.dispatch(head, _FIRST, _BOUND, Mock())
    settled = _close(controller, reserved, _FIRST)
    _refused(
        controller,
        settled,
        replace(_NEXT, microdollars=cost, gpu_seconds=seconds),
        ceiling,
    )
    assert controller.inspect(head).events == [_BOUND, _ENDED, _PAID]


def test_exact_fit_and_no_storage_after_gpu_exhaustion(ledger):
    """Accept equality, reject duplicate IDs and stop even zero-GPU work."""
    controller, head = ledger
    effects = []
    reserved = controller.dispatch(head, _FIRST, _BOUND, effects.append)
    settled = _close(controller, reserved, _FIRST)
    _refused(controller, settled, _BOUND, "Reused")
    exact = replace(_NEXT, gpu_seconds=85_400)
    second = controller.dispatch(settled, _RETRY, exact, effects.append)
    final = _close(controller, second, _RETRY)
    _refused(
        controller, final, Reservation(_STORAGE, 1, 0, _hash("store")), "GPU"
    )
    assert effects == [_FIRST, _RETRY]
    assert list(controller.inspect(head).reservations.values()) == [
        _BOUND,
        exact,
    ]


def test_lost_reply_cancel_partial_output_and_late_billing(ledger, tmp_path):
    """The retryUnknown policy would admit an exact fit before closure."""
    controller, head = ledger
    effects = []

    output = tmp_path / "output"

    def lose_reply(attempt):
        effects.append(attempt)
        output.write_bytes(b"partial")
        raise TimeoutError

    with pytest.raises(TimeoutError):
        controller.dispatch(head, _FIRST, _BOUND, lose_reply)
    recovered = controller.inspect(head)
    assert recovered.events == [_BOUND]
    _refused(controller, recovered.head, _BOUND, "Not reconciled")
    exact = replace(_NEXT, microdollars=90_000_000, gpu_seconds=85_400)
    cursor = recovered.head
    for phase in ("unknown", "running", "canceling", "unknown", "ended"):
        cursor = controller.record(cursor, Status(_FIRST, phase, _hash(phase)))
        _refused(controller, cursor, exact, "Not reconciled")
        if phase != "ended":
            with pytest.raises(StopConditionError, match="Terminal"):
                controller.record(cursor, _PAID)
    with pytest.raises(StopConditionError, match="SHA-256"):
        controller.record(cursor, replace(_PAID, billing_sha256=""))
    with pytest.raises(StopConditionError, match="SHA-256"):
        controller.record(cursor, replace(_PAID, cleanup_sha256=""))
    _refused(controller, cursor, exact, "Not reconciled")
    quarantined = output.rename(tmp_path / "quarantine")
    paid = replace(
        _PAID, cleanup_sha256=sha256(quarantined.read_bytes()).hexdigest()
    )
    settled = controller.record(cursor, paid)
    final = controller.dispatch(settled, _RETRY, exact, effects.append)
    assert effects == [_FIRST, _RETRY]
    assert controller.inspect(final).events[-2:] == [paid, exact]
    assert quarantined.read_bytes() == b"partial"


@pytest.mark.parametrize(
    ("cost", "seconds", "late"),
    [
        pytest.param(10_000_001, 1, False, id="cost-only"),
        pytest.param(1, 1_001, False, id="gpu-only"),
        pytest.param(10_000_001, 1, True, id="late-cost"),
    ],
)
def test_excess_actuals_permanently_stop_admission(
    ledger, cost, seconds, *, late
):
    """Retain the overrun even if a prior receipt claimed final billing."""
    controller, head = ledger
    reserved = controller.dispatch(head, _FIRST, _BOUND, Mock())
    ended = controller.record(reserved, _ENDED)
    cursor = controller.record(ended, _PAID) if late else ended
    excess = replace(
        _PAID,
        microdollars=cost,
        gpu_seconds=seconds,
        billing_sha256=_hash("overrun"),
    )
    last = controller.record(cursor, excess)
    _refused(controller, last, _NEXT, "Not reconciled")
    view = controller.inspect(head)
    assert view.blocked
    assert view.events[-1] == excess


def test_correction_for_earlier_attempt_survives_current_settlement(ledger):
    """Even an in-bound correction to A blocks C after B is settled."""
    controller, head = ledger
    first = controller.dispatch(head, _FIRST, _BOUND, Mock())
    settled = _close(controller, first, _FIRST)
    second = controller.dispatch(settled, _RETRY, _NEXT, Mock())
    correction = replace(
        _PAID, microdollars=2, billing_sha256=_hash("corrected")
    )
    corrected = controller.record(second, correction)
    final = _close(controller, corrected, _RETRY)
    third = replace(
        _BOUND,
        attempt=replace(_FIRST, attempt_id="c"),
        bound_sha256=_hash("third"),
    )
    _refused(controller, final, third, "Not reconciled")
    view = controller.inspect(head)
    assert view.blocked
    assert view.phase == "idle"
    assert view.events == [
        _BOUND,
        _ENDED,
        _PAID,
        _NEXT,
        correction,
        replace(_ENDED, attempt=_RETRY),
        replace(_PAID, attempt=_RETRY),
    ]


def test_failed_durability_barrier_never_invokes_effect(ledger, monkeypatch):
    """An uncertain append must not grant dispatch authority."""
    controller, head = ledger
    effect = Mock()
    monkeypatch.setattr(os, "fsync", Mock(side_effect=PermissionError))
    with pytest.raises(PermissionError):
        controller.dispatch(head, _FIRST, _BOUND, effect)
    effect.assert_not_called()
    assert controller.inspect(head).events == [_BOUND]


@pytest.mark.parametrize(
    ("operation", "queue", "gpu"),
    [
        pytest.param("gpu_job", None, 0, id="missing-queue"),
        pytest.param("gpu_job", 0, 0, id="job-as-storage"),
        pytest.param("gpu_job", 0, 1_000, id="job-without-queue"),
        pytest.param("storage_only", 60, 1_000, id="storage-as-job"),
        pytest.param("storage_only", 60, 0, id="storage-with-queue"),
        pytest.param("storage_only", 0, 1, id="storage-with-allocation"),
        pytest.param("unknown", 0, 0, id="unknown-operation"),
    ],
)
def test_operation_must_match_queue_and_allocation(
    ledger, operation, queue, gpu
):
    """Never infer storage from zero bounds or accept a GPU storage charge."""
    controller, head = ledger
    effect = Mock()

    def dispatch():
        attempt = replace(_FIRST, operation=operation, queue_seconds=queue)
        bound = replace(_BOUND, attempt=attempt, gpu_seconds=gpu)
        controller.dispatch(head, attempt, bound, effect)

    with pytest.raises(StopConditionError, match=r"integer|operation|Storage"):
        dispatch()
    effect.assert_not_called()
    assert controller.inspect(head).events == []


def test_storage_can_fill_cost_ceiling(ledger):
    """A storage-only reservation still uses the permanent cost allowance."""
    controller, head = ledger
    effects = []
    bound = Reservation(_STORAGE, 100_000_000, 0, _hash("storage"))
    reserved = controller.dispatch(head, _STORAGE, bound, effects.append)
    ended = controller.record(reserved, replace(_ENDED, attempt=_STORAGE))
    paid = replace(_PAID, attempt=_STORAGE, gpu_seconds=0)
    settled = controller.record(ended, paid)
    _refused(controller, settled, _NEXT, "Cost")
    assert effects == [_STORAGE]
    assert controller.inspect(head).reservations == {"storage": bound}


def _race(controller, head, bound, ready, wire):
    def effect(attempt):
        with wire.open("a") as stream:
            stream.write(attempt.attempt_id + "\n")

    ready.wait(timeout=10)
    try:
        controller.dispatch(head, bound.attempt, bound, effect)
    except StopConditionError as exc:
        if str(exc) != "Stale head":
            raise


def _crash_at_entry(controller, head):
    controller.dispatch(head, _FIRST, _BOUND, lambda _: os._exit(17))


def _join(children):
    for child in children:
        child.start()
    try:
        for child in children:
            child.join(timeout=15)
            assert not child.is_alive()
    finally:
        for child in children:
            if child.is_alive():
                child.kill()
                child.join()


def test_crash_at_effect_entry_is_already_charged(ledger):
    """A hard exit before doing work leaves a recoverable, unrepeatable ID."""
    controller, head = ledger
    child = multiprocessing.get_context("spawn").Process(
        target=_crash_at_entry, args=(controller, head)
    )
    _join([child])
    assert child.exitcode == 17  # noqa: PLR2004
    view = controller.inspect(head)
    assert view.events == [_BOUND]
    _refused(controller, view.head, _NEXT, "Not reconciled")


def test_competing_processes_emit_one_bound_effect(ledger, tmp_path):
    """Both requests fit, but only one can claim the same head."""
    controller, head = ledger
    wire = tmp_path / "effects"
    context = multiprocessing.get_context("spawn")
    ready = context.Barrier(2)
    children = [
        context.Process(
            target=_race, args=(controller, head, bound, ready, wire)
        )
        for bound in (_BOUND, _NEXT)
    ]
    _join(children)
    assert [child.exitcode for child in children] == [0, 0]
    (winner,) = wire.read_text().splitlines()
    assert controller.inspect(head).events == [
        {"a": _BOUND, "b": _NEXT}[winner]
    ]
