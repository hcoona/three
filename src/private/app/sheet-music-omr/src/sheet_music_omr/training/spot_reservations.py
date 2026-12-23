"""Offline W9c Spot admission, not a launcher or a source of live quotes.

The caller must establish sole controller ownership, keep a trusted head
outside this history and verify the private identity, job, lifecycle bounds
and receipts. Local flock and checksums cannot exclude another machine or
restore. Use a stable private local filesystem with durable fsync semantics.
"""

import fcntl
import json
import os
import re
import stat
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from hashlib import sha256
from typing import TYPE_CHECKING, Literal
from uuid import uuid4

from sheet_music_omr.harness.records import (
    check_outside_repository,
    repository_root,
)
from sheet_music_omr.harness.stops import StopConditionError

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from pathlib import Path
    from typing import BinaryIO

_MICRODOLLARS = 100_000_000
_GPU_SECONDS = 86_400
_ADVANCE = {
    "reserved": {"unknown", "running", "ended"},
    "unknown": {"running", "ended"},
    "running": {"canceling", "unknown", "ended"},
    "canceling": {"unknown", "ended"},
}


def _require(condition: bool, message: str) -> None:  # noqa: FBT001
    if not condition:
        raise StopConditionError(message)


def _digest(value: str) -> None:
    _require(
        type(value) is str and bool(re.fullmatch("[0-9a-f]{64}", value)),
        "Missing or invalid SHA-256 binding",
    )


def _units(*values: int) -> None:
    _require(
        all(type(v) is int and v >= 0 for v in values),
        "Expected nonnegative integer units",
    )


@dataclass(frozen=True)
class Attempt:
    """Bind identity, manifests and limits. Only storage has no queue."""

    attempt_id: str
    operation: Literal["gpu_job", "storage_only"]
    identity_sha256: str
    input_sha256: str
    job_sha256: str
    queue_seconds: int
    timeout_seconds: int
    cleanup_owner: str

    def __post_init__(self) -> None:
        """Reject incomplete identities, digests and deadlines."""
        for name in (self.attempt_id, self.cleanup_owner):
            _require(
                type(name) is str and bool(re.fullmatch(r"[\w.-]+", name)),
                "Invalid attempt ID or cleanup owner",
            )
        for digest in (
            self.identity_sha256,
            self.input_sha256,
            self.job_sha256,
        ):
            _digest(digest)
        _units(self.queue_seconds, self.timeout_seconds)
        _require(self.timeout_seconds > 0, "Missing operation timeout")
        _require(
            (self.operation == "gpu_job" and self.queue_seconds > 0)
            or (self.operation == "storage_only" and self.queue_seconds == 0),
            "Invalid operation or queue deadline",
        )


@dataclass(frozen=True)
class Reservation:
    """Independently verified, rounded-up all-in lifecycle upper bounds."""

    attempt: Attempt
    microdollars: int
    gpu_seconds: int
    bound_sha256: str

    def __post_init__(self) -> None:
        """Require an evidenced bound covering the job timeout."""
        _digest(self.bound_sha256)
        _units(self.microdollars, self.gpu_seconds)
        _require(self.microdollars > 0, "Missing cost bound")
        if self.attempt.operation == "gpu_job":
            _require(
                self.gpu_seconds >= self.attempt.timeout_seconds,
                "Insufficient GPU allocation bound",
            )
        else:
            _require(self.gpu_seconds == 0, "Storage cannot reserve GPU time")


@dataclass(frozen=True)
class Status:
    """An observed transition; ended alone does not permit another attempt."""

    attempt: Attempt
    phase: str
    evidence_sha256: str

    def __post_init__(self) -> None:
        """Require the observation receipt."""
        _require(type(self.phase) is str, "Missing phase")
        _digest(self.evidence_sha256)


@dataclass(frozen=True)
class Settlement:
    """Verified cumulative actuals and confirmed cleanup, never a credit."""

    attempt: Attempt
    microdollars: int
    gpu_seconds: int
    billing_sha256: str
    cleanup_sha256: str

    def __post_init__(self) -> None:
        """Reject missing charges or unverified cleanup."""
        _units(self.microdollars, self.gpu_seconds)
        _digest(self.billing_sha256)
        _digest(self.cleanup_sha256)


type Event = Reservation | Status | Settlement


@dataclass
class History:
    """Replayed view for reconciliation, never authority to write."""

    head: str = ""
    phase: str = "idle"
    events: list[Event] = field(default_factory=list)
    reservations: dict[str, Reservation] = field(default_factory=dict)
    blocked: bool = False

    def apply(self, event: Event, identity: str) -> None:
        """Validate and replay one entry without changing the file."""
        attempt = event.attempt
        _require(type(attempt) is Attempt, "Invalid attempt")
        _require(attempt.identity_sha256 == identity, "Identity mismatch")
        if isinstance(event, Reservation):
            self._reserve(event)
        else:
            bound = self.reservations.get(attempt.attempt_id)
            _require(
                bound is not None and bound.attempt == attempt,
                "Unrecognized attempt binding",
            )
            current = attempt.attempt_id == next(reversed(self.reservations))
            if isinstance(event, Status):
                _require(
                    current and event.phase in _ADVANCE.get(self.phase, ()),
                    "Invalid attempt transition",
                )
                self.phase = event.phase
            else:
                self._settle(event, current=current)
        self.events.append(event)

    def _reserve(self, bound: Reservation) -> None:
        _require(not self.blocked and self.phase == "idle", "Not reconciled")
        key = bound.attempt.attempt_id
        _require(key not in self.reservations, "Reused attempt ID")
        cost = sum(r.microdollars for r in self.reservations.values())
        gpu = sum(r.gpu_seconds for r in self.reservations.values())
        _require(
            cost < _MICRODOLLARS and cost + bound.microdollars <= _MICRODOLLARS,
            "Cost ceiling",
        )
        _require(
            gpu < _GPU_SECONDS and gpu + bound.gpu_seconds <= _GPU_SECONDS,
            "GPU ceiling",
        )
        self.reservations[key] = bound
        self.phase = "reserved"

    def _settle(self, actual: Settlement, *, current: bool) -> None:
        if not current or self.phase == "idle":
            # A correction contradicts a previously final receipt. Keep both.
            _require(actual not in self.events, "Duplicate settlement")
            self.blocked = True
            return
        _require(self.phase == "ended", "Terminal evidence required")
        bound = self.reservations[actual.attempt.attempt_id]
        if (
            actual.microdollars > bound.microdollars
            or actual.gpu_seconds > bound.gpu_seconds
        ):
            self.blocked = True
        self.phase = "idle"


def _line(head: str, payload: object) -> bytes:
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    checksum = sha256(head.encode() + body).hexdigest()
    return checksum.encode() + b" " + body + b"\n"


def _append(stream: BinaryIO, head: str, payload: object) -> str:
    line = _line(head, payload)
    _require(stream.write(line) == len(line), "Short reservation write")
    stream.flush()
    os.fsync(stream.fileno())
    return line.split(b" ", 1)[0].decode()


def _replay(stream: BinaryIO, identity: str, known_head: str) -> History:
    _digest(known_head)
    state = History()
    found = False
    kinds = {t.__name__: t for t in (Reservation, Status, Settlement)}
    try:
        for line in stream:
            head, body = line.split(b" ", 1)
            payload = json.loads(body)
            _require(line == _line(state.head, payload), "Corrupt history")
            if not state.head:
                _require(
                    payload == {"identity": identity, "id": payload["id"]},
                    "Identity mismatch",
                )
            else:
                kind = kinds[payload.pop("kind")]
                attempt = Attempt(**payload.pop("attempt"))
                state.apply(kind(attempt=attempt, **payload), identity)
            state.head = head.decode()
            found |= state.head == known_head
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        message = "Corrupt history"
        raise StopConditionError(message) from exc
    _require(found, "Missing known head")
    return state


@dataclass(frozen=True)
class SpotLedger:
    """Single local append-only controller. Never create on recovery."""

    directory: Path
    identity_sha256: str

    def __post_init__(self) -> None:
        """Keep the private ledger outside worktrees."""
        _digest(self.identity_sha256)
        _require(self.directory.is_absolute(), "Absolute ledger path required")
        check_outside_repository(self.directory)

    def _check_location(self) -> None:
        # An unrelated checkout is not in this repository's worktree list.
        _require(
            repository_root(self.directory.resolve()) is None,
            "Ledger inside a Git checkout",
        )

    @contextmanager
    def _locked(self, *, create: bool = False) -> Generator[BinaryIO]:
        self._check_location()
        mode = self.directory.lstat().st_mode
        _require(
            stat.S_ISDIR(mode) and not mode & 0o077, "Not a private directory"
        )
        flags = os.O_RDWR | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
        if create:
            flags |= os.O_CREAT | os.O_EXCL
        fd = os.open(self.directory / "history.log", flags, 0o600)
        with os.fdopen(fd, "r+b") as stream:
            info = os.fstat(fd)
            _require(
                stat.S_ISREG(info.st_mode)
                and info.st_nlink == 1
                and not info.st_mode & 0o077,
                "Not a private ledger",
            )
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield stream

    def initialize(self, *, authorized_new: bool) -> str:
        """Create only in a fresh directory after external continuity checks."""
        _require(authorized_new is True, "New history not authorized")
        self._check_location()
        self.directory.mkdir(mode=0o700)
        with self._locked(create=True) as stream:
            head = _append(
                stream,
                "",
                {"identity": self.identity_sha256, "id": uuid4().hex},
            )
            for path in (self.directory, self.directory.parent):
                fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            return head

    def inspect(self, known_head: str) -> History:
        """Recover descendants for review, not automatic retry."""
        with self._locked() as stream:
            return _replay(stream, self.identity_sha256, known_head)

    def _commit(self, stream: BinaryIO, head: str, event: Event) -> str:
        state = _replay(stream, self.identity_sha256, head)
        _require(state.head == head, "Stale head")
        state.apply(event, self.identity_sha256)
        return _append(
            stream, head, {"kind": type(event).__name__, **asdict(event)}
        )

    def dispatch(
        self,
        head: str,
        attempt: Attempt,
        bound: Reservation,
        effect: Callable[[Attempt], None],
    ) -> str:
        """Invoke one fake effect. A lost reply leaves a full reservation."""
        _require(
            type(attempt) is Attempt
            and type(bound) is Reservation
            and bound.attempt == attempt,
            "Missing or mismatched bound",
        )
        with self._locked() as stream:
            reserved = self._commit(stream, head, bound)
            effect(attempt)
            return reserved

    def record(self, head: str, evidence: Status | Settlement) -> str:
        """Append a verified observation, never dispatch or release money."""
        _require(type(evidence) in (Status, Settlement), "Invalid evidence")
        with self._locked() as stream:
            return self._commit(stream, head, evidence)
