"""W7 TRAIN_DEV ledger, hard write budget, and OMR-REQ-032 lease recovery."""

from __future__ import annotations

import datetime as dt
import fcntl
import hashlib
import json
import os
import stat as stat_mod
import threading
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Literal, NoReturn

from sheet_music_omr.evaluation import copista
from sheet_music_omr.evaluation.alignment import (
    atomic_write_text,
    check_no_symlink_under,
)
from sheet_music_omr.harness.records import check_outside_repository
from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.training.ledgers import (
    ALL_PRESERVED_CAMPAIGN_LEDGER_SHA256S,
    check_w6_runs_root,
    verify_all_preserved_campaign_ledgers,
)
from sheet_music_omr.training.slice_b_ledgers import (
    W6_SLICE_B_DOWNLOAD_LEDGER_NAME,
    W6_SLICE_B_RUN_LEDGER_NAME,
    verify_w6_slice_b_gpu_assets,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

W7_TRAINDEV_RUN_LEDGER_NAME: Final = "w7-traindev-run-ledger.jsonl"
W7_TRAINDEV_RUN_LOCK_NAME: Final = ".w7-traindev-run-ledger.lock"
W7_TRAINDEV_DISK_LOCK_NAME: Final = ".w7-traindev-disk.lock"
OMR_ACTIVE_WORKER_LOCK_NAME: Final = ".omr-active-worker.lock"

W7_TRAINDEV_START_CAP: Final = 15
W7_DISK_CAP_BYTES: Final = 20_000_000_000
W7_RUN_WRITE_ALLOWANCE_BYTES: Final = 1_000_000_000

PRESERVED_W2_TOUCH_LOG_7LINE_SHA256: Final = (
    "f62dbb305e66598fc38bd01568af28d7e164703e227c0dc5c386bd3216bfacbf"
)
PRESERVED_W6_SLICE_B_DOWNLOAD_LEDGER_SHA256: Final = (
    "2e5d03f6fe08a62f201a8f2c5d67f9791ea07186f2d7b1c912c636d485b6931d"
)
PRESERVED_W6_SLICE_B_RUN_LEDGER_SHA256: Final = (
    "c63692c184cb6b2286b991ade9caab12ab0294162a978e9c9d2619e463274945"
)

PINNED_ARMA_50K_CHECKPOINT_SHAS: Final[dict[str, str]] = {
    "adapter_config.json": (
        "af983320d5f0425dbe938dff464b2a071ba2887e4ee092359431ebde9eb3cdb9"
    ),
    "adapter_model.safetensors": (
        "44a2b28acfc6f8a3fbb8c24a60a643a65a68fe471e2d53e9d00cbe6f2fa8917f"
    ),
}
PINNED_ARMB_50K_CHECKPOINT_SHAS: Final[dict[str, str]] = {
    "arm_b_config.json": (
        "820185f724091e91e1b7a31505ffc5cfdc6552f8a4b36f1f2dd2cbead1d90d4f"
    ),
    "model.safetensors": (
        "176c872b3b84ba4831a3ed55223b5932511ea01ad10d136911adde5caf1ceed1"
    ),
}

_DIR_FLAGS: Final = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)


def _stop(message: str) -> NoReturn:
    raise StopConditionError(message)


def _utc_now() -> str:
    return dt.datetime.now(dt.UTC).isoformat()


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _sync_parent(path: Path) -> None:
    fd = os.open(path.parent, _DIR_FLAGS)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def _exclusive_lock(lock_path: Path) -> Iterator[None]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    check_no_symlink_under(lock_path, lock_path.parent)
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def _run_ledger_lock_path(run_ledger_path: Path) -> Path:
    if run_ledger_path.name == W7_TRAINDEV_RUN_LEDGER_NAME:
        return run_ledger_path.parent / W7_TRAINDEV_RUN_LOCK_NAME
    return run_ledger_path.parent / f".{run_ledger_path.name}.lock"


@contextmanager
def active_worker_lease_lock(downloads_dir: Path) -> Iterator[int]:
    """Hold ``.omr-active-worker.lock`` until all inherited FDs close."""
    lock_path = downloads_dir.absolute() / OMR_ACTIVE_WORKER_LOCK_NAME
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    check_no_symlink_under(lock_path, lock_path.parent)
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield fd
    finally:
        # Close without LOCK_UN so any unreaped child holding an inherited dup
        # keeps the shared open-file-description lock held until exit!
        os.close(fd)


@contextmanager
def _hold_verified_stopped_worker_lock(downloads_dir: Path) -> Iterator[None]:
    """Acquire non-blocking worker lock and hold it through reconciliation."""
    lock_path = downloads_dir.absolute() / OMR_ACTIVE_WORKER_LOCK_NAME
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    check_no_symlink_under(lock_path, lock_path.parent)
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            msg = (
                "cannot reconcile run ledger while an active worker holds lock"
            )
            raise StopConditionError(msg) from exc
        try:
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


@dataclass
class W7WriteBudget:
    """Per-run hard write allowance bounded by 1 GB."""

    allowance_bytes: int = W7_RUN_WRITE_ALLOWANCE_BYTES
    used_bytes: int = field(default=0)
    _lock: threading.Lock = field(
        default_factory=threading.Lock, init=False, repr=False, compare=False
    )

    @property
    def remaining_bytes(self) -> int:
        """Return remaining write bytes available in this run's 1 GB budget."""
        with self._lock:
            return max(0, self.allowance_bytes - self.used_bytes)

    def charge(self, num_bytes: int) -> None:
        """Reserve ``num_bytes`` before writing to scratch or report files."""
        if num_bytes < 0:
            _stop("negative write byte charge")
        with self._lock:
            if self.used_bytes + num_bytes > self.allowance_bytes:
                _stop("W7 1 GB per-run write allowance exceeded")
            self.used_bytes += num_bytes

    def release_unused_reservation(
        self, reserved_bytes: int, actual_bytes: int
    ) -> None:
        """Settle a pre-reserved shard quota against actual bytes written."""
        if reserved_bytes < 0 or actual_bytes < 0:
            _stop("negative reservation settlement")
        if actual_bytes > reserved_bytes:
            _stop("W7 worker exceeded its pre-reserved write quota")
        with self._lock:
            refund = reserved_bytes - actual_bytes
            self.used_bytes = max(0, self.used_bytes - refund)

    def write_bytes(self, path: Path, payload: bytes, root: Path) -> None:
        """Verify confinement/no-symlink, charge budget, and write bytes."""
        check_no_symlink_under(path, root)
        self.charge(len(payload))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)

    def write_text_atomic(self, path: Path, text: str, root: Path) -> None:
        """Verify confinement, charge write budget, and write atomically."""
        check_no_symlink_under(path, root)
        self.charge(len(text.encode("utf-8")))
        atomic_write_text(path, text)


def w7_disk_bytes(runs_root: Path) -> int:  # noqa: C901
    """Sum physical unique-inode bytes across ``runs_root/w7-*``."""
    if not runs_root.exists():
        return 0
    seen_inodes: set[tuple[int, int]] = set()
    total = 0
    for run_dir in sorted(runs_root.iterdir()):
        if not run_dir.name.startswith("w7-"):
            continue
        if run_dir.is_symlink() or not run_dir.is_dir():
            _stop("invalid W7 run directory")
        for cur, dirs, files in os.walk(run_dir, followlinks=False):
            cur_p = Path(cur)
            for d in dirs:
                if (cur_p / d).is_symlink():
                    _stop("symlink detected inside W7 run directory")
            for f in files:
                fp = cur_p / f
                if fp.is_symlink():
                    _stop("symlink detected inside W7 run directory")
                st = fp.stat()
                key = (st.st_dev, st.st_ino)
                if key not in seen_inodes:
                    seen_inodes.add(key)
                    total += st.st_size
    return total


def verify_all_nine_w1_to_w6_ledgers(downloads_dir: Path) -> dict[str, str]:
    """Verify read-only all 9 settled W1 through W6 campaign ledgers."""
    downloads = downloads_dir.absolute()
    check_outside_repository(downloads)
    preserved = verify_all_preserved_campaign_ledgers(downloads)
    touch_path = downloads / "w2-touch-log.jsonl"
    touch_raw = touch_path.read_bytes()
    lines = touch_raw.splitlines(keepends=True)
    if len(lines) < 7:  # noqa: PLR2004
        _stop("w2-touch-log.jsonl missing settled W6-pilot-final line 7")
    prefix7_sha = hashlib.sha256(b"".join(lines[:7])).hexdigest()
    if prefix7_sha != PRESERVED_W2_TOUCH_LOG_7LINE_SHA256:
        _stop("w2-touch-log.jsonl 7-line settled SHA-256 mismatch")
    _ = copista.verify_w2_touch_log_bytes(
        touch_raw,
        slice_b_run_ledger_path=downloads / W6_SLICE_B_RUN_LEDGER_NAME,
    )
    sb_dl = downloads / W6_SLICE_B_DOWNLOAD_LEDGER_NAME
    sb_rl = downloads / W6_SLICE_B_RUN_LEDGER_NAME
    for p, exp in (
        (sb_dl, PRESERVED_W6_SLICE_B_DOWNLOAD_LEDGER_SHA256),
        (sb_rl, PRESERVED_W6_SLICE_B_RUN_LEDGER_SHA256),
    ):
        check_no_symlink_under(p, downloads)
        if not p.is_file() or _sha256_file(p) != exp:
            _stop(f"settled Slice B ledger drift or missing: {p.name}")
    return {
        **preserved,
        "w2-touch-log.jsonl:lines1..7": PRESERVED_W2_TOUCH_LOG_7LINE_SHA256,
        W6_SLICE_B_DOWNLOAD_LEDGER_NAME: (
            PRESERVED_W6_SLICE_B_DOWNLOAD_LEDGER_SHA256
        ),
        W6_SLICE_B_RUN_LEDGER_NAME: PRESERVED_W6_SLICE_B_RUN_LEDGER_SHA256,
    }


def verify_pinned_w6_50k_checkpoints(
    arma_ckpt_dir: Path | None,
    armb_ckpt_dir: Path | None,
) -> dict[str, dict[str, str]]:
    """Verify exact 64-character SHA-256s of pinned W6 50k checkpoints."""
    verified: dict[str, dict[str, str]] = {}
    for label, ckpt_dir, expected_map in (
        ("arm_a_50k", arma_ckpt_dir, PINNED_ARMA_50K_CHECKPOINT_SHAS),
        ("arm_b_50k", armb_ckpt_dir, PINNED_ARMB_50K_CHECKPOINT_SHAS),
    ):
        if ckpt_dir is None:
            continue
        c_abs = ckpt_dir.absolute()
        check_outside_repository(c_abs)
        check_no_symlink_under(c_abs, Path(c_abs.anchor))
        got: dict[str, str] = {}
        for fname, exp_sha in expected_map.items():
            fp = c_abs / fname
            if not fp.is_file() or fp.is_symlink():
                _stop(f"missing pinned {label} checkpoint file: {fname}")
            actual_sha = _sha256_file(fp)
            if actual_sha != exp_sha:
                _stop(f"pinned {label} checkpoint SHA-256 mismatch on {fname}")
            got[fname] = actual_sha
        verified[label] = got
    return verified


def _parse_run_ledger_state(  # noqa: C901
    raw: bytes,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    starts: dict[str, dict[str, Any]] = {}
    settlements: dict[str, dict[str, Any]] = {}
    for line in raw.splitlines(keepends=True):
        if not line.endswith(b"\n"):
            _stop("truncated JSONL line in run ledger")
        try:
            rec = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            msg = "malformed JSON in run ledger"
            raise StopConditionError(msg) from exc
        if not isinstance(rec, dict):
            _stop("non-object JSON record in run ledger")
        ev = rec.get("event")
        rid = rec.get("reservation_id")
        if ev == "preregistered":
            continue
        if not isinstance(rid, str) or not rid:
            _stop("missing reservation_id in run ledger")
        if ev == "started":
            if rid in starts:
                _stop("duplicate reservation_id in run ledger")
            starts[rid] = rec
        elif ev == "settled":
            if rid not in starts or rid in settlements:
                _stop("invalid settlement lifecycle in run ledger")
            settlements[rid] = rec
        else:
            _stop(f"unknown run ledger event: {ev!r}")
    return starts, settlements


def _open_verified_single_link_append_fd(path: Path) -> int:
    check_no_symlink_under(path, path.parent)
    flags = (
        os.O_CREAT | os.O_APPEND | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
    )
    fd = os.open(path, flags, 0o600)
    try:
        fst = os.fstat(fd)
        if not stat_mod.S_ISREG(fst.st_mode) or fst.st_nlink != 1:
            _stop(f"multiply-linked or non-regular ledger target: {path.name}")
    except BaseException:
        os.close(fd)
        raise
    return fd


def _append_jsonl_fsync(path: Path, record: Mapping[str, object]) -> None:
    payload = _json_bytes({"utc": _utc_now(), **record}) + b"\n"
    fd = _open_verified_single_link_append_fd(path)
    try:
        os.write(fd, payload)
        os.fsync(fd)
    finally:
        os.close(fd)
    _sync_parent(path)


def reserve_w7_traindev_run(  # noqa: PLR0913
    downloads_dir: Path,
    *,
    run_id: str,
    git_commit: str,
    clean_tree: bool,
    command: str,
    arma_checkpoint: Path | None = None,
    armb_checkpoint: Path | None = None,
    tiny_fixture: bool = False,
    runs_parent: Path | None = None,
) -> tuple[str, W7WriteBudget, dict[str, object]]:
    """Reserve EVERY private TRAIN_DEV W7 start and its 1 GB write allowance."""
    if not run_id.strip():
        _stop("W7 run_id must be non-empty")
    downloads = downloads_dir.absolute()
    runs = check_w6_runs_root(downloads, runs_parent)
    if tiny_fixture:
        env_info: dict[str, object] = {"tiny_fixture": True}
    else:
        verify_all_nine_w1_to_w6_ledgers(downloads)
        ckpt_digests = verify_pinned_w6_50k_checkpoints(
            arma_checkpoint, armb_checkpoint
        )
        repos = ["Qwen/Qwen3.5-2B"] if arma_checkpoint is not None else []
        if armb_checkpoint is not None:
            repos.append("zenosai/MonkeyOCRv2-S")
        env_info = verify_w6_slice_b_gpu_assets(
            downloads,
            model_repos=repos or None,
            require_cuda=True,
            require_rtx4090_wsl2=True,
        ) | {"pinned_checkpoints": ckpt_digests}

    ledger_path = downloads / W7_TRAINDEV_RUN_LEDGER_NAME
    with (
        _exclusive_lock(downloads / W7_TRAINDEV_DISK_LOCK_NAME),
        _exclusive_lock(downloads / W7_TRAINDEV_RUN_LOCK_NAME),
    ):
        disk_before = w7_disk_bytes(runs)
        if disk_before + W7_RUN_WRITE_ALLOWANCE_BYTES > W7_DISK_CAP_BYTES:
            _stop(
                "W7 20 GB hard disk cap would be exceeded by 1 GB run allowance"
            )
        raw = ledger_path.read_bytes() if ledger_path.is_file() else b""
        starts, settlements = _parse_run_ledger_state(raw)
        if any(rid not in settlements for rid in starts):
            _stop(
                "unsettled W7 run reservation; reconcile after worker stoppage"
            )
        if len(starts) >= W7_TRAINDEV_START_CAP:
            _stop("W7 15-run TRAIN_DEV evaluation start cap exhausted")
        token = uuid.uuid4().hex
        _append_jsonl_fsync(
            ledger_path,
            {
                "event": "started",
                "status": "started",
                "reservation_id": token,
                "kind": "eval_traindev_w7",
                "run_id": run_id,
                "git_commit": git_commit,
                "clean_tree": clean_tree,
                "command": command,
                "disk_bytes_before": disk_before,
                "reserved_write_allowance_bytes": W7_RUN_WRITE_ALLOWANCE_BYTES,
            },
        )
    return token, W7WriteBudget(), env_info


def settle_w7_traindev_run(  # noqa: PLR0913
    downloads_dir: Path,
    reservation_id: str,
    *,
    status: Literal["completed", "failed", "aborted"],
    actual_pages: int,
    write_budget: W7WriteBudget,
    runs_parent: Path | None = None,
) -> None:
    """Settle a reserved W7 TRAIN_DEV start without refunding start counts."""
    downloads = downloads_dir.absolute()
    runs = check_w6_runs_root(downloads, runs_parent)
    ledger_path = downloads / W7_TRAINDEV_RUN_LEDGER_NAME
    with (
        _exclusive_lock(downloads / W7_TRAINDEV_DISK_LOCK_NAME),
        _exclusive_lock(downloads / W7_TRAINDEV_RUN_LOCK_NAME),
    ):
        raw = ledger_path.read_bytes() if ledger_path.is_file() else b""
        starts, settlements = _parse_run_ledger_state(raw)
        if reservation_id not in starts or reservation_id in settlements:
            _stop("unknown or already settled W7 reservation_id")
        disk_after = w7_disk_bytes(runs)
        _append_jsonl_fsync(
            ledger_path,
            {
                "event": "settled",
                "reservation_id": reservation_id,
                "status": status,
                "actual_pages": max(0, actual_pages),
                "charged_pages": max(1, actual_pages),
                "run_written_bytes": write_budget.used_bytes,
                "disk_bytes_after": disk_after,
            },
        )


_IMMUTABLE_PRESERVED_LEDGER_NAMES: Final[frozenset[str]] = frozenset(
    {
        *ALL_PRESERVED_CAMPAIGN_LEDGER_SHA256S,
        W6_SLICE_B_DOWNLOAD_LEDGER_NAME,
        W6_SLICE_B_RUN_LEDGER_NAME,
    }
)


def _validate_mutable_run_ledger_target(
    downloads: Path,
    run_ledger_path: Path,
    *,
    allow_traindev_ledger: bool = True,
) -> Path:
    rl_abs = run_ledger_path.absolute()
    check_outside_repository(downloads, rl_abs)
    if rl_abs.parent != downloads:
        _stop("target run ledger must reside directly in downloads_dir")
    check_no_symlink_under(rl_abs, downloads)
    forbidden = (
        _IMMUTABLE_PRESERVED_LEDGER_NAMES
        if allow_traindev_ledger
        else (_IMMUTABLE_PRESERVED_LEDGER_NAMES | {W7_TRAINDEV_RUN_LEDGER_NAME})
    )
    if (
        rl_abs.name in forbidden
        or rl_abs.name.startswith(".")
        or not rl_abs.name.endswith(".jsonl")
    ):
        _stop(f"immutable or reserved run ledger target: {rl_abs.name}")
    if rl_abs.exists():
        lst = rl_abs.lstat()
        if not stat_mod.S_ISREG(lst.st_mode) or lst.st_nlink > 1:
            _stop(f"non-regular or hard-linked ledger target: {rl_abs.name}")
    return rl_abs


def _verify_prior_pilot_leases_settled(
    downloads: Path,
    rl_abs: Path,
    lines: Sequence[bytes],
    purpose: str,
    *,
    max_target_pilot_starts: int | None = None,
) -> None:
    raw_rl = rl_abs.read_bytes() if rl_abs.is_file() else b""
    starts, settlements = _parse_run_ledger_state(raw_rl)
    if any(rid not in settlements for rid in starts):
        _stop("unsettled run-ledger fence; reconcile before issuing TEST")
    if max_target_pilot_starts is not None:
        prior_pilot_starts = sum(
            1 for s in starts.values() if s.get("kind") == "pilot_test"
        )
        if prior_pilot_starts >= max_target_pilot_starts:
            _stop("target run ledger pilot_test start cap exhausted")
    for prev_ln in lines[7:]:
        prev_rec = json.loads(prev_ln.decode("utf-8"))
        prev_target = downloads / str(prev_rec["target_run_ledger"])
        check_no_symlink_under(prev_target, downloads)
        p_raw = prev_target.read_bytes() if prev_target.is_file() else b""
        p_starts, p_settle = _parse_run_ledger_state(p_raw)
        p_rid = str(prev_rec["reservation_id"])
        if p_rid not in p_starts or p_rid not in p_settle:
            _stop("unreconciled prior pilot TEST lease; run recovery first")
    for prev_ln in lines[6:]:
        prev_rec = json.loads(prev_ln.decode("utf-8"))
        if prev_rec.get("purpose") == purpose:
            _stop(f"stage purpose {purpose!r} already consumed a TEST slot")
    if any(s.get("purpose") == purpose for s in starts.values()):
        _stop(f"stage purpose {purpose!r} already recorded in run ledger")


def issue_authoritative_pilot_test_lease(  # noqa: PLR0913
    downloads_dir: Path,
    *,
    run_ledger_path: Path,
    run_id: str,
    git_commit: str,
    code_tree_sha256: str,
    reader_id: str,
    reader_sha256: str,
    weights_sha256: str,
    command: Sequence[str],
    purpose: str,
    preregistration_sha256: str,
    piece_count: int = 7,
    expected_spent_pilot: int | None = None,
    max_target_pilot_starts: int | None = None,
    simulate_crash_before_run_fence: bool = False,
) -> str:
    """Write sole authoritative TEST lease to ``w2-touch-log.jsonl`` first."""
    downloads = downloads_dir.absolute()
    touch_path = downloads / "w2-touch-log.jsonl"
    slice_b_rl = downloads / W6_SLICE_B_RUN_LEDGER_NAME
    rl_abs = _validate_mutable_run_ledger_target(
        downloads, run_ledger_path, allow_traindev_ledger=False
    )
    with (
        _exclusive_lock(downloads / ".ledger.lock"),
        _exclusive_lock(_run_ledger_lock_path(rl_abs)),
    ):
        raw_touch = touch_path.read_bytes()
        lines = raw_touch.splitlines(keepends=True)
        if len(lines) < 7:  # noqa: PLR2004
            _stop("w2-touch-log.jsonl missing settled 7-line prefix")
        if (
            hashlib.sha256(b"".join(lines[:7])).hexdigest()
            != PRESERVED_W2_TOUCH_LOG_7LINE_SHA256
        ):
            _stop("w2-touch-log.jsonl lines 1..7 SHA-256 mismatch")
        spent_pilot = copista.verify_w2_touch_log_bytes(
            raw_touch, slice_b_run_ledger_path=slice_b_rl
        )
        if spent_pilot >= copista.MAX_PILOT_TEST_TOUCHES:
            _stop("cumulative 5-touch pilot TEST cap exhausted")
        if (
            expected_spent_pilot is not None
            and spent_pilot != expected_spent_pilot
        ):
            _stop(
                f"expected {expected_spent_pilot} prior pilot TEST touches, "
                f"observed {spent_pilot}"
            )
        _verify_prior_pilot_leases_settled(
            downloads,
            rl_abs,
            lines,
            purpose,
            max_target_pilot_starts=max_target_pilot_starts,
        )

        next_idx = spent_pilot + 1
        token = uuid.uuid4().hex
        lease_record = {
            "utc": _utc_now(),
            "reservation_id": token,
            "target_run_ledger": rl_abs.name,
            "run_id": run_id,
            "git_commit": git_commit,
            "code_tree_sha256": code_tree_sha256,
            "reader_id": reader_id,
            "reader_sha256": reader_sha256,
            "weights_sha256": weights_sha256,
            "split": "TEST",
            "piece_count": piece_count,
            "pieces": piece_count,
            "pages": 23,
            "systems": 111,
            "measures": 432,
            "command": list(command),
            "purpose": purpose,
            "pilot_touch_index": next_idx,
            "pilot_touch_cap": copista.MAX_PILOT_TEST_TOUCHES,
            "preregistration_sha256": preregistration_sha256,
        }
        # Validate complete OMR-REQ-019/032 schema & open verified single-link
        # target FD BEFORE committing authoritative touch to w2-touch-log.jsonl!
        copista._validate_future_pilot_touch_record(  # noqa: SLF001
            lease_record, expected_touch_index=next_idx
        )
        rl_fd = _open_verified_single_link_append_fd(rl_abs)
        try:
            with touch_path.open("ab") as stream:
                stream.write(_json_bytes(lease_record) + b"\n")
                stream.flush()
                os.fsync(stream.fileno())
            _sync_parent(touch_path)
            if simulate_crash_before_run_fence:
                msg = "simulated mid-handoff crash after touch lease"
                raise RuntimeError(msg)
            mirror_bytes = (
                _json_bytes(
                    {
                        "utc": _utc_now(),
                        "event": "started",
                        "status": "started",
                        "reservation_id": token,
                        "kind": "pilot_test",
                        "purpose": purpose,
                        "run_id": run_id,
                        "git_commit": git_commit,
                        "code_tree_sha256": code_tree_sha256,
                        "command": list(command),
                        "preregistration_sha256": preregistration_sha256,
                    }
                )
                + b"\n"
            )
            if os.fstat(rl_fd).st_nlink != 1:
                _stop(f"concurrent hard-link detected on {rl_abs.name}")
            os.write(rl_fd, mirror_bytes)
            os.fsync(rl_fd)
        finally:
            os.close(rl_fd)
        _sync_parent(rl_abs)
    return token


def reconcile_run_ledger(
    downloads_dir: Path,
    *,
    run_ledger_path: Path,
) -> dict[str, object]:
    """Execute ``Pilot.Recover`` while holding verified-stopped worker lock."""
    downloads = downloads_dir.absolute()
    rl_abs = _validate_mutable_run_ledger_target(downloads, run_ledger_path)
    touch_path = downloads / "w2-touch-log.jsonl"
    slice_b_rl = downloads / W6_SLICE_B_RUN_LEDGER_NAME
    mirrored_ids: list[str] = []
    settled_ids: list[str] = []
    with (
        _hold_verified_stopped_worker_lock(downloads),
        _exclusive_lock(downloads / ".ledger.lock"),
        _exclusive_lock(_run_ledger_lock_path(rl_abs)),
    ):
        raw_rl = rl_abs.read_bytes() if rl_abs.is_file() else b""
        starts, settlements = _parse_run_ledger_state(raw_rl)
        if touch_path.is_file() and slice_b_rl.is_file():
            raw_touch = touch_path.read_bytes()
            _ = copista.verify_w2_touch_log_bytes(
                raw_touch, slice_b_run_ledger_path=slice_b_rl
            )
            t_lines = raw_touch.splitlines(keepends=True)
            for ln in t_lines[7:]:
                t_rec = json.loads(ln.decode("utf-8"))
                if t_rec.get("target_run_ledger") != rl_abs.name:
                    continue
                rid = str(t_rec["reservation_id"])
                if rid not in starts:
                    mirror_start = {
                        "event": "started",
                        "status": "started",
                        "reservation_id": rid,
                        "kind": "pilot_test",
                        "purpose": t_rec["purpose"],
                        "run_id": t_rec["run_id"],
                        "git_commit": t_rec["git_commit"],
                        "code_tree_sha256": t_rec["code_tree_sha256"],
                        "command": t_rec["command"],
                        "preregistration_sha256": t_rec[
                            "preregistration_sha256"
                        ],
                        "reconciled_handoff": True,
                    }
                    _append_jsonl_fsync(rl_abs, mirror_start)
                    starts[rid] = dict(mirror_start)
                    mirrored_ids.append(rid)

        for rid in sorted(starts):
            if rid not in settlements:
                _append_jsonl_fsync(
                    rl_abs,
                    {
                        "event": "settled",
                        "reservation_id": rid,
                        "status": "aborted",
                        "actual_pages": 0,
                        "charged_pages": 1,
                        "reconciled_by": "Pilot.Recover",
                    },
                )
                settled_ids.append(rid)
    return {
        "mirrored_reservations": mirrored_ids,
        "reconciled_aborted_reservations": settled_ids,
    }
