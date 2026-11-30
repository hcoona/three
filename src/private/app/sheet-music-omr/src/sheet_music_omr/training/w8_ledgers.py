"""W8 download ledger, run ledger, CUDA extension venv and token-cap audit."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat as stat_mod
import subprocess
import sys
import time
from collections import defaultdict
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Literal, NoReturn

from sheet_music_omr.evaluation import copista
from sheet_music_omr.evaluation.alignment import (
    check_no_symlink_under,
    venv_python_path,
)
from sheet_music_omr.harness.records import check_outside_repository
from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.parser import parse_document
from sheet_music_omr.timeline import build_timeline
from sheet_music_omr.training.asset_locks import (
    W6_GPU_LINUX_X86_64_WHEELS,
    W8_CAUSAL_CONV1D_SDIST_LOCK,
    W8_EXTRA_GPU_WHEELS,
    compute_w6_wheel_lock_sha256,
    compute_w8_extension_lock_sha256,
    resolve_host_w8_extra_gpu_wheels,
)
from sheet_music_omr.training.decoding import (
    _CandidateReader,
    _LengthCapError,
)
from sheet_music_omr.training.ledgers import (
    PRESERVED_SLICE_A_LEDGER_SHA256S,
    W6_OFFLINE_ENV,
    _exclusive_file_lock,
    _meta_assets,
    _sync_parent,
    _validate_https,
    _verified_file,
    _wheel_name,
    _write_json,
    check_w6_runs_root,
    verify_prior_campaign_ledgers,
)
from sheet_music_omr.training.models import (
    TextScore2DomainTokenizer,
    _MeasureBudget,
)
from sheet_music_omr.training.slice_b_ledgers import (
    W6_SLICE_B_DOWNLOAD_LEDGER_NAME,
    W6_SLICE_B_RUN_LEDGER_NAME,
)
from sheet_music_omr.training.w7_ledgers import (
    PRESERVED_W2_TOUCH_LOG_7LINE_SHA256,
    W7_TRAINDEV_RUN_LEDGER_NAME,
    _parse_run_ledger_state,
    _run_ledger_lock_path,
    active_worker_lease_lock,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


W8_DOWNLOAD_LEDGER_NAME: Final = "w8-download-ledger.json"
W8_DOWNLOAD_LOCK_NAME: Final = ".w8-download-ledger.lock"
W8_RUN_LEDGER_NAME: Final = "w8-run-ledger.jsonl"
W8_DISK_LOCK_NAME: Final = ".w8-disk.lock"
W8_DOWNLOAD_CAP_BYTES: Final = 5_000_000_000
W8_DISK_CAP_BYTES: Final = 60_000_000_000
W8_RUN_SCRATCH_HEADROOM_BYTES: Final = 2_000_000_000
W8_SETUP_TIMEOUT_SECONDS: Final = 1_800
W8_TRAIN_TIMEOUT_SECONDS: Final = 14_400
W8_MAX_MEASURE_TOKENS: Final = 768
W8_MAX_SYSTEM_TOKENS: Final = 3_072
EXPECTED_SYNTH_VAL_CROPS_SHA256: Final = (
    "755e9446e0b8ca629e8cb28db9dc4d109030f553488725a70312d429dc7d8b55"
)

PRESERVED_W6_SLICE_B_DOWNLOAD_LEDGER_SHA256: Final = (
    "2e5d03f6fe08a62f201a8f2c5d67f9791ea07186f2d7b1c912c636d485b6931d"
)
PRESERVED_W6_SLICE_B_RUN_LEDGER_SHA256: Final = (
    "c63692c184cb6b2286b991ade9caab12ab0294162a978e9c9d2619e463274945"
)
PRESERVED_W7_TRAINDEV_RUN_LEDGER_SHA256: Final = (
    "1dc0788a5bee219aca246110a94833806de6ffa92f7800e2084e850ce7748f36"
)

type W8RunKind = Literal[
    "setup_venv", "train_gpu_w8", "eval_traindev_w8", "pilot_test"
]
W8_RUN_CAPS: Final[dict[str, int]] = {
    "setup_venv": 5,
    "train_gpu_w8": 40,
    "eval_traindev_w8": 35,
    "pilot_test": 1,
}


def _stop(msg: str) -> NoReturn:
    raise StopConditionError(msg)


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _transfer_w8_payload(
    url: str,
    tmp: Path,
    expected_bytes: int,
    read_counter: list[int],
    *,
    deadline: float | None = None,
) -> None:
    rem = 600.0
    if deadline is not None:
        rem = deadline - time.monotonic()
        if rem <= 0.0:
            _stop("setup-w8-gpu-venv exceeded 1800s cumulative deadline")
    curl_bin = shutil.which("curl")
    if curl_bin is None:
        _stop("missing curl executable for W8 HTTPS transfer")
    try:
        subprocess.run(  # noqa: S603
            [
                curl_bin,
                "--fail",
                "--silent",
                "--show-error",
                "--location",
                "--proto",
                "=https",
                "--proto-redir",
                "=https",
                "--max-filesize",
                str(expected_bytes),
                "--output",
                str(tmp),
                url,
            ],
            check=True,
            timeout=rem,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        if tmp.is_file():
            read_counter[0] = tmp.stat().st_size
        msg = f"W8 HTTPS download failed or exceeded deadline: {exc}"
        raise StopConditionError(msg) from exc
    if tmp.is_file():
        read_counter[0] = tmp.stat().st_size


def _sha256_file_exact(path: Path) -> str:
    if not path.is_file():
        _stop(f"missing required preserved ledger: {path.name}")
    lst = path.lstat()
    if not stat_mod.S_ISREG(lst.st_mode):
        _stop(f"preserved ledger is not a regular file: {path.name}")
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def verify_all_ten_w1_to_w7_ledgers(
    downloads_dir: Path,
    *,
    allow_w8_pilot_touch: bool = False,
) -> dict[str, str]:
    """Verify read-only by full SHA-256 all 10 settled W1-W7 ledgers."""
    downloads = downloads_dir.absolute()
    check_outside_repository(downloads)
    check_no_symlink_under(downloads, Path(downloads.anchor))
    verify_prior_campaign_ledgers(downloads)

    pinned = {
        **PRESERVED_SLICE_A_LEDGER_SHA256S,
        W6_SLICE_B_DOWNLOAD_LEDGER_NAME: (
            PRESERVED_W6_SLICE_B_DOWNLOAD_LEDGER_SHA256
        ),
        W6_SLICE_B_RUN_LEDGER_NAME: PRESERVED_W6_SLICE_B_RUN_LEDGER_SHA256,
        W7_TRAINDEV_RUN_LEDGER_NAME: PRESERVED_W7_TRAINDEV_RUN_LEDGER_SHA256,
    }
    observed: dict[str, str] = {}
    for name, exp_sha in pinned.items():
        p = downloads / name
        check_no_symlink_under(p, downloads)
        got = _sha256_file_exact(p)
        if got != exp_sha:
            _stop(f"preserved ledger SHA-256 mismatch: {name}")
        observed[name] = got

    touch_p = downloads / "w2-touch-log.jsonl"
    check_no_symlink_under(touch_p, downloads)
    raw_touch = touch_p.read_bytes()
    lines = raw_touch.splitlines(keepends=True)
    if (
        len(lines) < 7  # noqa: PLR2004
        or (
            hashlib.sha256(b"".join(lines[:7])).hexdigest()
            != PRESERVED_W2_TOUCH_LOG_7LINE_SHA256
        )
    ):
        _stop("w2-touch-log.jsonl settled lines 1..7 SHA-256 mismatch")
    if not allow_w8_pilot_touch and len(lines) != 7:  # noqa: PLR2004
        _stop("w2-touch-log.jsonl mutated before W8-pilot-final authorization")
    if len(lines) > 8:  # noqa: PLR2004
        _stop("w2-touch-log.jsonl exceeds W8 single-touch ceiling (line 8)")
    spent = copista.verify_w2_touch_log_bytes(
        raw_touch,
        slice_b_run_ledger_path=downloads / W6_SLICE_B_RUN_LEDGER_NAME,
    )
    if spent > (2 if allow_w8_pilot_touch else 1):
        _stop("w2-touch-log.jsonl pilot touch count exceeds W8 allowance")
    observed["w2-touch-log.jsonl"] = hashlib.sha256(raw_touch).hexdigest()
    return observed


def w8_disk_bytes(runs_root: Path) -> int:  # noqa: C901
    """Return deduplicated regular-file bytes across ``RUNS/w8-*``."""
    if not runs_root.exists():
        return 0
    seen_inodes: set[tuple[int, int]] = set()
    total = 0
    for child in sorted(runs_root.iterdir()):
        if not child.name.startswith("w8-"):
            continue
        check_no_symlink_under(child, runs_root)
        if child.is_file():
            st = child.lstat()
            key = (st.st_dev, st.st_ino)
            if key not in seen_inodes:
                seen_inodes.add(key)
                total += st.st_size
            continue
        for dirpath, dirnames, filenames in os.walk(child, followlinks=False):
            dp = Path(dirpath)
            for dn in dirnames:
                if (dp / dn).is_symlink():
                    _stop(f"symlink directory forbidden under W8 run: {dn}")
            for fn in filenames:
                fp = dp / fn
                lst = fp.lstat()
                if stat_mod.S_ISLNK(lst.st_mode):
                    _stop(f"symlink file forbidden under W8 run: {fn}")
                if stat_mod.S_ISREG(lst.st_mode):
                    key = (lst.st_dev, lst.st_ino)
                    if key not in seen_inodes:
                        seen_inodes.add(key)
                        total += lst.st_size
    return total


class W8DownloadLedger:
    """Reserve exact locked wheel/sdist bytes within W8's 5 GB ceiling."""

    def __init__(self, downloads_dir: Path) -> None:
        """Bind W8 download ledger inside DOWNLOADS."""
        self.downloads_dir = downloads_dir.absolute()
        check_outside_repository(self.downloads_dir)
        check_no_symlink_under(
            self.downloads_dir, Path(self.downloads_dir.anchor)
        )
        self.path = self.downloads_dir / W8_DOWNLOAD_LEDGER_NAME
        self.lock_path = self.downloads_dir / W8_DOWNLOAD_LOCK_NAME

    def _load_or_init_unlocked(self) -> dict[str, Any]:
        verify_all_ten_w1_to_w7_ledgers(self.downloads_dir)
        if not self.path.exists():
            data: dict[str, Any] = {
                "schema": "omr-w8-download-ledger-v1",
                "total_bytes": 0,
                "entries": [],
            }
            _write_json(self.path, data)
            return data
        obj = json.loads(self.path.read_text(encoding="utf-8"))
        if obj.get("schema") != "omr-w8-download-ledger-v1":
            _stop("invalid W8 download ledger schema")
        return obj

    def total_bytes(self) -> int:
        """Return settled/charged bytes in W8 download ledger."""
        with _exclusive_file_lock(self.lock_path):
            return int(self._load_or_init_unlocked()["total_bytes"])

    def ensure_cached_file(
        self,
        *,
        url: str,
        dest: Path,
        expected_bytes: int,
        expected_sha256: str,
        deadline: float | None = None,
    ) -> Path:
        """Reuse verified file or reserve exact bytes before HTTPS GET."""
        _validate_https(url)
        name = _wheel_name(url)
        allowed_names = {_wheel_name(w.url) for w in W8_EXTRA_GPU_WHEELS} | {
            _wheel_name(W8_CAUSAL_CONV1D_SDIST_LOCK.url)
        }
        if name != dest.name or name not in allowed_names:
            _stop(f"unapproved W8 download artifact: {name}")
        dest = dest.absolute()
        check_no_symlink_under(dest, self.downloads_dir)
        with _exclusive_file_lock(self.lock_path):
            data = self._load_or_init_unlocked()
            if _verified_file(dest, expected_bytes, expected_sha256):
                return dest
            if dest.exists():
                _stop(f"cached W8 artifact drifted on disk: {name}")
            if (
                int(data["total_bytes"]) + expected_bytes
                > W8_DOWNLOAD_CAP_BYTES
            ):
                _stop("W8 5 GB download cap would be exceeded")
            rec: dict[str, Any] = {
                "asset": name,
                "started_utc": _utc_now(),
                "reserved_bytes": expected_bytes,
                "charged_bytes": expected_bytes,
                "status": "reserved",
            }
            data["entries"].append(rec)
            data["total_bytes"] = int(data["total_bytes"]) + expected_bytes
            _write_json(self.path, data)
            tmp = dest.with_name(f".{dest.name}.{os.getpid()}.part")
            read_counter = [0]
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                _transfer_w8_payload(
                    url, tmp, expected_bytes, read_counter, deadline=deadline
                )
                if read_counter[0] != expected_bytes or not _verified_file(
                    tmp, expected_bytes, expected_sha256
                ):
                    _stop(f"W8 artifact failed size or SHA-256 check: {name}")
                if deadline is not None and time.monotonic() >= deadline:
                    _stop(
                        "setup-w8-gpu-venv exceeded 1800s before asset promote"
                    )
                tmp.replace(dest)
                _sync_parent(dest)
                rec.update(
                    status="completed",
                    charged_bytes=expected_bytes,
                    settled_utc=_utc_now(),
                )
            except BaseException:
                rec.update(
                    status="failed",
                    charged_bytes=max(read_counter[0], 1),
                    settled_utc=_utc_now(),
                )
                raise
            finally:
                tmp.unlink(missing_ok=True)
                data["total_bytes"] = sum(
                    int(e["charged_bytes"]) for e in data["entries"]
                )
                _write_json(self.path, data)
        return dest


def _append_w8_ledger_line(
    ledger_path: Path, payload: Mapping[str, Any]
) -> None:
    line = (
        json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    flags = (
        os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    )
    fd = os.open(ledger_path, flags, 0o644)
    try:
        st = os.fstat(fd)
        if not stat_mod.S_ISREG(st.st_mode) or st.st_nlink > 1:
            _stop("W8 run ledger must be a regular unlinked file")
        os.write(fd, line)
        os.fsync(fd)
    finally:
        os.close(fd)
    _sync_parent(ledger_path)


def reserve_w8_run(  # noqa: PLR0913
    downloads_dir: Path,
    runs_parent: Path,
    *,
    kind: Literal["setup_venv", "train_gpu_w8", "eval_traindev_w8"],
    run_id: str,
    git_commit: str,
    clean_tree: bool,
    command: str,
    purpose: str,
    allow_w8_pilot_touch: bool = False,
) -> tuple[str, int]:
    """Reserve one non-TEST W8 start in ``w8-run-ledger.jsonl``."""
    if kind not in {"setup_venv", "train_gpu_w8", "eval_traindev_w8"}:
        _stop(f"unsupported non-TEST W8 run kind: {kind}")
    downloads = downloads_dir.absolute()
    runs = check_w6_runs_root(downloads, runs_parent)
    verify_all_ten_w1_to_w7_ledgers(
        downloads, allow_w8_pilot_touch=allow_w8_pilot_touch
    )
    rl_path = downloads / W8_RUN_LEDGER_NAME
    check_no_symlink_under(rl_path, downloads)
    with (
        _exclusive_file_lock(downloads / W8_DISK_LOCK_NAME),
        _exclusive_file_lock(_run_ledger_lock_path(rl_path)),
    ):
        used_disk = w8_disk_bytes(runs)
        if used_disk + W8_RUN_SCRATCH_HEADROOM_BYTES > W8_DISK_CAP_BYTES:
            _stop("W8 60 GB disk cap would be exceeded with 2 GB headroom")
        raw = rl_path.read_bytes() if rl_path.is_file() else b""
        starts, settlements = _parse_run_ledger_state(raw)
        if any(rid not in settlements for rid in starts):
            _stop("unsettled W8 run-ledger entry; run Pilot.Recover first")
        kind_count = sum(1 for s in starts.values() if s.get("kind") == kind)
        if kind_count >= W8_RUN_CAPS[kind]:
            _stop(f"W8 {kind} start allowance ({W8_RUN_CAPS[kind]}) exhausted")
        res_id = f"w8-{kind}-{kind_count + 1:02d}-{os.urandom(4).hex()}"
        entry = {
            "schema": "omr-w8-run-ledger-v1",
            "event": "started",
            "reservation_id": res_id,
            "kind": kind,
            "kind_start_index": kind_count + 1,
            "run_id": run_id,
            "purpose": purpose,
            "command": command,
            "git_commit": git_commit,
            "clean_tree": clean_tree,
            "w8_disk_bytes_before": used_disk,
            "reserved_write_allowance_bytes": W8_RUN_SCRATCH_HEADROOM_BYTES,
            "started_utc": _utc_now(),
        }
        _append_w8_ledger_line(rl_path, entry)
        return res_id, kind_count + 1


def settle_w8_run(
    downloads_dir: Path,
    *,
    reservation_id: str,
    status: Literal["completed", "failed", "aborted"],
    runs_parent: Path | None = None,
    detail: str | None = None,
) -> None:
    """Settle a reserved W8 start in ``w8-run-ledger.jsonl``."""
    downloads = downloads_dir.absolute()
    runs = check_w6_runs_root(downloads, runs_parent)
    rl_path = downloads / W8_RUN_LEDGER_NAME
    with (
        _exclusive_file_lock(downloads / W8_DISK_LOCK_NAME),
        _exclusive_file_lock(_run_ledger_lock_path(rl_path)),
    ):
        raw = rl_path.read_bytes() if rl_path.is_file() else b""
        starts, settlements = _parse_run_ledger_state(raw)
        if reservation_id not in starts or reservation_id in settlements:
            _stop(
                "cannot settle unknown or already-settled W8 run: "
                f"{reservation_id}"
            )
        used_after = w8_disk_bytes(runs)
        payload: dict[str, Any] = {
            "schema": "omr-w8-run-ledger-v1",
            "event": "settled",
            "reservation_id": reservation_id,
            "status": status,
            "w8_disk_bytes_after": used_after,
            "settled_utc": _utc_now(),
        }
        if detail:
            payload["detail"] = detail[:240]
        _append_w8_ledger_line(rl_path, payload)


def compute_two_stage_token_cap_audit(  # noqa: C901, PLR0915
    crops_jsonl_path: Path,
    *,
    qwen_tokenizer_dir: Path | None = None,
    max_measure_tokens: int = W8_MAX_MEASURE_TOKENS,
    max_system_tokens: int = W8_MAX_SYSTEM_TOKENS,
    verify_synth_val_sha256: bool = True,
) -> dict[str, Any]:
    """Replay both _MeasureBudget and _TokenBudget on BPE and domain streams."""
    raw = crops_jsonl_path.read_bytes()
    crops_sha = hashlib.sha256(raw).hexdigest()
    if verify_synth_val_sha256 and crops_sha != EXPECTED_SYNTH_VAL_CROPS_SHA256:
        _stop("synth_val/crops.jsonl SHA-256 mismatch during token-cap audit")

    rows = [json.loads(ln) for ln in raw.decode("utf-8").splitlines() if ln]
    by_variant: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_variant[str(r["variant_id"])].append(r)
    for v_rows in by_variant.values():
        v_rows.sort(key=lambda item: int(item["system_index"]))

    dom_tok = TextScore2DomainTokenizer()
    bpe_tok: Any = None
    if qwen_tokenizer_dir is not None:
        tr_mod = import_module("transformers")
        bpe_tok = tr_mod.AutoTokenizer.from_pretrained(
            str(qwen_tokenizer_dir),
            local_files_only=True,
            trust_remote_code=False,
        )

    def _bpe_pieces_incremental(txt: str) -> list[str]:
        from sheet_music_omr.training.slice_b_worker import (  # noqa: PLC0415
            _IncrementalBpeDecoder,
        )

        inc = _IncrementalBpeDecoder(bpe_tok)
        out_p: list[str] = [
            inc.push(int(tid))
            for tid in bpe_tok.encode(txt, add_special_tokens=False)
        ]
        if out_p and (rem := inc.flush_remainder()):
            out_p[-1] += rem
        return out_p

    def _audit_stream(  # noqa: C901
        piece_fn: Any,  # noqa: ANN401
        *,
        reserve_eos_slot: bool = False,
    ) -> dict[str, Any]:
        total = 0
        passed_both = 0
        stage1_fail = 0
        stage2_fail = 0
        max_sys_len = 0
        max_meas_len = 0
        eff_sys_limit = (
            max_system_tokens - 1 if reserve_eos_slot else max_system_tokens
        )
        for v_rows in by_variant.values():
            carry_seed = 0
            for r in v_rows:
                total += 1
                txt = str(r["target_text_v2"])
                pieces: list[str] = piece_fn(txt)
                max_sys_len = max(max_sys_len, len(pieces))
                mb = _MeasureBudget(carry_seed)
                s1_ok = len(pieces) <= eff_sys_limit
                if s1_ok:
                    for step_i, pc in enumerate(pieces, start=1):
                        if not mb.advance(pc, step_i, max_measure_tokens):
                            s1_ok = False
                            break
                        if mb.count is not None:
                            max_meas_len = max(max_meas_len, mb.count)
                    if s1_ok and not mb.can_end(max_measure_tokens):
                        s1_ok = False
                if not s1_ok:
                    stage1_fail += 1

                # Stage 2: replay exact _CandidateReader/_TokenBudget
                reader = _CandidateReader(
                    carry_seed,
                    max_measure_tokens=max_measure_tokens,
                    max_system_tokens=max_system_tokens,
                )
                try:
                    _ = reader.consume(pieces)
                    s2_ok = True
                except _LengthCapError:
                    s2_ok = False
                if not s2_ok:
                    stage2_fail += 1
                if s1_ok and s2_ok:
                    passed_both += 1

                # Propagate ground-truth split-measure carry regardless of cap
                probe_reader = _CandidateReader(
                    carry_seed,
                    max_measure_tokens=10**7,
                    max_system_tokens=10**7,
                )
                _ = probe_reader.consume(pieces)
                doc = parse_document(txt)
                owns_end = build_timeline(doc).frames[-1].owns_end  # type: ignore[arg-type]
                carry_seed = 0 if owns_end else probe_reader.budget.count
        rate = passed_both / total if total else 0.0
        return {
            "total_crops": total,
            "passed_both_stages": passed_both,
            "stage1_measure_budget_failures": stage1_fail,
            "stage2_token_budget_failures": stage2_fail,
            "two_stage_pass_rate": round(rate, 6),
            "max_observed_system_tokens": max_sys_len,
            "max_observed_measure_tokens": max_meas_len,
        }

    dom_res = _audit_stream(
        lambda txt: list(dom_tok.pieces(dom_tok.encode(txt))),
        reserve_eos_slot=True,
    )
    bpe_res = (
        _audit_stream(_bpe_pieces_incremental, reserve_eos_slot=True)
        if bpe_tok is not None
        else dom_res
    )

    return {
        "schema": "omr-w8-token-cap-audit-v1",
        "crops_jsonl_sha256": crops_sha,
        "max_measure_tokens": max_measure_tokens,
        "max_system_tokens": max_system_tokens,
        "domain_tokenizer": dom_res,
        "qwen35_bpe_tokenizer": bpe_res,
    }


_VERIFY_CUDA_DISPATCH_SCRIPT: Final = """
import functools
import json
import logging
import sys
import warnings
from pathlib import Path

sys.path.insert(0, sys.argv[1])
cfg = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
phase = ["prefill"]
counts = {
    "chunk_gated_delta_rule": {"prefill": 0, "decode": 0},
    "fused_recurrent_gated_delta_rule": {"prefill": 0, "decode": 0},
    "causal_conv1d_fn": {"prefill": 0, "decode": 0},
    "causal_conv1d_update": {"prefill": 0, "decode": 0},
}

import torch
import fla.ops.gated_delta_rule as gdr_mod
import causal_conv1d as cc_mod

def _has_cuda_tensor(args, kwargs):
    for x in list(args) + list(kwargs.values()):
        if isinstance(x, torch.Tensor) and x.is_cuda:
            return True
    return False

def _wrap(mod, attr, key):
    orig = getattr(mod, attr)
    @functools.wraps(orig)
    def wrapped(*args, **kwargs):
        if _has_cuda_tensor(args, kwargs):
            counts[key][phase[0]] += 1
        return orig(*args, **kwargs)
    setattr(mod, attr, wrapped)
    return wrapped

_wrap(gdr_mod, "chunk_gated_delta_rule", "chunk_gated_delta_rule")
_wrap(
    gdr_mod,
    "fused_recurrent_gated_delta_rule",
    "fused_recurrent_gated_delta_rule",
)
_wrap(cc_mod, "causal_conv1d_fn", "causal_conv1d_fn")
_wrap(cc_mod, "causal_conv1d_update", "causal_conv1d_update")

from transformers.utils import logging as hf_logging

hf_logging.set_verbosity_warning()
captured_msgs = []
class _ListHandler(logging.Handler):
    def emit(self, record):
        captured_msgs.append(str(record.getMessage()))

for log_name in (
    "transformers.integrations.hub_kernels",
    "transformers.models.qwen3_5.modeling_qwen3_5",
):
    hf_logging.get_logger(log_name).addHandler(_ListHandler())

from transformers import Qwen3_5Config, Qwen3_5ForConditionalGeneration

if not torch.cuda.is_available():
    raise RuntimeError("CUDA is required for W8 kernel dispatch verification")

cfg_p = Path(cfg["qwen_meta_dir"]) / "config.json"
meta_cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
t_cfg = dict(meta_cfg["text_config"])
t_cfg["num_hidden_layers"] = 2
t_cfg["layer_types"] = ["linear_attention", "full_attention"]
t_cfg["hidden_size"] = 256
t_cfg["intermediate_size"] = 512
t_cfg["num_attention_heads"] = 4
t_cfg["num_key_value_heads"] = 2
t_cfg["head_dim"] = 64
t_cfg["linear_num_key_heads"] = 2
t_cfg["linear_num_value_heads"] = 4
t_cfg["linear_key_head_dim"] = 64
t_cfg["linear_value_head_dim"] = 64
t_cfg["vocab_size"] = 1024
v_cfg = dict(meta_cfg["vision_config"])
v_cfg["depth"] = 2
v_cfg["hidden_size"] = 128
v_cfg["intermediate_size"] = 256
v_cfg["num_heads"] = 4
v_cfg["out_hidden_size"] = 256
q_cfg = Qwen3_5Config(text_config=t_cfg, vision_config=v_cfg)

with warnings.catch_warnings(record=True) as w_rec_list:
    warnings.simplefilter("always")
    model = Qwen3_5ForConditionalGeneration(q_cfg)
    model = model.to(device="cuda", dtype=torch.bfloat16).eval()
    ids = torch.randint(1, 500, (1, 16), device="cuda")
    mask = torch.ones_like(ids)
    with torch.inference_mode():
        phase[0] = "prefill"
        out1 = model(
            input_ids=ids,
            attention_mask=mask,
            use_cache=True,
            return_dict=True,
        )
        phase[0] = "decode"
        next_id = torch.randint(1, 500, (1, 1), device="cuda")
        mask2 = torch.ones((1, 17), dtype=mask.dtype, device="cuda")
        _ = model(
            input_ids=next_id,
            attention_mask=mask2,
            past_key_values=out1.past_key_values,
            use_cache=True,
            return_dict=True,
        )

fallback_warnings = [
    m for m in ([str(w.message) for w in w_rec_list] + captured_msgs)
    if (
        "fast path" in m.lower()
        or "falling back" in m.lower()
        or "fallback" in m.lower()
    )
]
del model
torch.cuda.empty_cache()

from sheet_music_omr.training.w8_ledgers import (
    compute_two_stage_token_cap_audit,
)
audit = compute_two_stage_token_cap_audit(
    Path(cfg["crops_jsonl"]),
    qwen_tokenizer_dir=Path(cfg["qwen_meta_dir"]),
    verify_synth_val_sha256=bool(cfg.get("verify_synth_val_sha256", True)),
)
Path(cfg["output_json"]).write_text(
    json.dumps(
        {
            "cuda_device": torch.cuda.get_device_name(0),
            "cuda_dispatch_counts": counts,
            "fallback_warnings": fallback_warnings,
            "token_cap_audit": audit,
        },
        indent=2,
        sort_keys=True,
    ) + "\\n",
    encoding="utf-8",
)
"""


def setup_w8_gpu_venv(  # noqa: C901, PLR0912, PLR0913, PLR0915
    downloads_dir: Path,
    run_dir: Path,
    *,
    dataset_dir: Path,
    cuda_home: Path = Path("/usr/local/cuda-13.2"),
    git_commit: str = "unknown",
    clean_tree: bool = True,
    verify_synth_val_sha256: bool = True,
    namespace_prefix: Sequence[str] = ("unshare", "-rn", "--"),
) -> dict[str, Any]:
    """Provision isolated ``w8-gpu-venv``, verify CUDA kernels & token caps."""
    downloads = downloads_dir.absolute()
    run = run_dir.absolute()
    runs = check_w6_runs_root(downloads, run.parent)
    if not run.name.startswith("w8-"):
        _stop("W8 setup run_dir name must start with 'w8-'")
    check_outside_repository(downloads, run, dataset_dir)
    check_no_symlink_under(dataset_dir.absolute(), Path(dataset_dir.anchor))
    extra_wheels = resolve_host_w8_extra_gpu_wheels()
    nvcc = cuda_home / "bin" / "nvcc"
    if not nvcc.is_file():
        _stop(f"missing CUDA 13.2 nvcc compiler at {nvcc}")

    with active_worker_lease_lock(downloads):
        res_id, _ = reserve_w8_run(
            downloads,
            runs,
            kind="setup_venv",
            run_id=run.name,
            git_commit=git_commit,
            clean_tree=clean_tree,
            command="setup-w8-gpu-venv",
            purpose="setup_w8_gpu_venv",
        )
        status: Literal["completed", "failed", "aborted"] = "failed"
        scratch = run / "scratch"
        deadline = time.monotonic() + float(W8_SETUP_TIMEOUT_SECONDS)

        def _rem_timeout() -> float:
            rem = deadline - time.monotonic()
            if rem <= 0.0:
                _stop("setup-w8-gpu-venv exceeded 1800s cumulative deadline")
            return rem

        try:
            run.mkdir(parents=True, exist_ok=True)
            scratch.mkdir(parents=True, exist_ok=True)
            _ = _rem_timeout()
            # 1. Verify existing W6 wheels & metadata at 0 new bytes
            base_wheel_paths: list[Path] = []
            for wheel in W6_GPU_LINUX_X86_64_WHEELS:
                _ = _rem_timeout()
                wp = downloads / "w6-wheels" / _wheel_name(wheel.url)
                check_no_symlink_under(wp, downloads)
                if not _verified_file(wp, wheel.size, wheel.sha256):
                    _stop(f"missing or drifted W6 GPU wheel: {wp.name}")
                base_wheel_paths.append(wp)
            for _, m_path, m_size, m_sha in _meta_assets(downloads):
                _ = _rem_timeout()
                check_no_symlink_under(m_path, downloads)
                if not _verified_file(m_path, m_size, m_sha):
                    _stop(
                        f"missing or drifted W6 model metadata: {m_path.name}"
                    )

            # 2. Download/verify W8 extra wheels + causal-conv1d sdist
            dl_ledger = W8DownloadLedger(downloads)
            w8_wheel_dir = downloads / "w8-wheels"
            extra_wheel_paths = []
            for w in extra_wheels:
                _ = _rem_timeout()
                extra_wheel_paths.append(
                    dl_ledger.ensure_cached_file(
                        url=w.url,
                        dest=w8_wheel_dir / _wheel_name(w.url),
                        expected_bytes=w.size,
                        expected_sha256=w.sha256,
                        deadline=deadline,
                    )
                )
            _ = _rem_timeout()
            sdist_path = dl_ledger.ensure_cached_file(
                url=W8_CAUSAL_CONV1D_SDIST_LOCK.url,
                dest=w8_wheel_dir
                / _wheel_name(W8_CAUSAL_CONV1D_SDIST_LOCK.url),
                expected_bytes=W8_CAUSAL_CONV1D_SDIST_LOCK.size,
                expected_sha256=W8_CAUSAL_CONV1D_SDIST_LOCK.sha256,
                deadline=deadline,
            )

            # 3. Create w8-gpu-venv and install base + W8 wheels
            venv = downloads / "w8-gpu-venv"
            check_no_symlink_under(venv, downloads)
            py = venv_python_path(venv)
            base_env = (
                os.environ
                | W6_OFFLINE_ENV
                | {
                    "TMPDIR": str(scratch),
                    "CUDA_HOME": str(cuda_home),
                    "PATH": f"{cuda_home / 'bin'}:{os.environ.get('PATH', '')}",
                }
            )
            subprocess.run(  # noqa: S603
                [sys.executable, "-I", "-m", "venv", "--clear", str(venv)],
                env=base_env,
                cwd=scratch,
                check=True,
                timeout=_rem_timeout(),
            )
            subprocess.run(  # noqa: S603
                [
                    *namespace_prefix,
                    str(py),
                    "-I",
                    "-m",
                    "pip",
                    "--isolated",
                    "install",
                    "--no-index",
                    "--no-deps",
                    "--no-cache-dir",
                    "--disable-pip-version-check",
                    *map(str, [*base_wheel_paths, *extra_wheel_paths]),
                ],
                env=base_env,
                cwd=scratch,
                check=True,
                timeout=_rem_timeout(),
            )

            # 4. Build causal-conv1d offline inside unshare -rn
            built_dir = downloads / "w8-built-wheels"
            check_no_symlink_under(built_dir, downloads)
            built_dir.mkdir(parents=True, exist_ok=True)
            manifest_p = built_dir / "build-manifest.json"
            built_whl: Path | None = None
            if manifest_p.is_file():
                bm = json.loads(manifest_p.read_text(encoding="utf-8"))
                cand = built_dir / str(bm.get("wheel_filename", ""))
                if bm.get(
                    "sdist_sha256"
                ) == W8_CAUSAL_CONV1D_SDIST_LOCK.sha256 and _verified_file(
                    cand, int(bm.get("size", 0)), str(bm.get("sha256", ""))
                ):
                    built_whl = cand
            if built_whl is None:
                nvcc_ver = subprocess.check_output(  # noqa: S603
                    [str(nvcc), "--version"],
                    text=True,
                    timeout=min(30.0, _rem_timeout()),
                ).strip()
                wheel_out = scratch / "built_wheel"
                wheel_out.mkdir(parents=True, exist_ok=True)
                build_env = base_env | {
                    "CAUSAL_CONV1D_FORCE_BUILD": "TRUE",
                    "TORCH_CUDA_ARCH_LIST": "8.9",
                    "MAX_JOBS": "8",
                }
                subprocess.run(  # noqa: S603
                    [
                        *namespace_prefix,
                        str(py),
                        "-I",
                        "-m",
                        "pip",
                        "--isolated",
                        "wheel",
                        "--no-index",
                        "--no-build-isolation",
                        "--no-deps",
                        "--no-cache-dir",
                        "--wheel-dir",
                        str(wheel_out),
                        str(sdist_path),
                    ],
                    env=build_env,
                    cwd=scratch,
                    check=True,
                    timeout=_rem_timeout(),
                )
                built_candidates = sorted(wheel_out.glob("causal_conv1d-*.whl"))
                if len(built_candidates) != 1:
                    _stop("expected exactly 1 built causal_conv1d wheel")
                src_whl = built_candidates[0]
                whl_bytes = src_whl.read_bytes()
                whl_sha = hashlib.sha256(whl_bytes).hexdigest()
                dst_whl = built_dir / src_whl.name
                dst_whl.write_bytes(whl_bytes)
                _sync_parent(dst_whl)
                _write_json(
                    manifest_p,
                    {
                        "schema": "omr-w8-built-wheel-manifest-v1",
                        "wheel_filename": dst_whl.name,
                        "size": len(whl_bytes),
                        "sha256": whl_sha,
                        "sdist_sha256": W8_CAUSAL_CONV1D_SDIST_LOCK.sha256,
                        "torch_cuda_arch_list": "8.9",
                        "nvcc_version": nvcc_ver.splitlines()[-1],
                    },
                )
                built_whl = dst_whl

            # 5. Install built causal-conv1d wheel offline into w8-gpu-venv
            subprocess.run(  # noqa: S603
                [
                    *namespace_prefix,
                    str(py),
                    "-I",
                    "-m",
                    "pip",
                    "--isolated",
                    "install",
                    "--no-index",
                    "--no-deps",
                    "--no-cache-dir",
                    "--disable-pip-version-check",
                    str(built_whl),
                ],
                env=base_env,
                cwd=scratch,
                check=True,
                timeout=_rem_timeout(),
            )

            # 6. Run live CUDA kernel-dispatch + two-stage token-cap audit
            verify_script = scratch / "verify_w8_venv.py"
            verify_cfg = scratch / "verify_w8_cfg.json"
            verify_out = scratch / "verify_w8_out.json"
            verify_script.write_text(
                _VERIFY_CUDA_DISPATCH_SCRIPT, encoding="utf-8"
            )
            omr_src = str(Path(__file__).resolve().parents[2])
            qwen_meta = downloads / "w6-model-meta" / "Qwen--Qwen3.5-2B"
            crops_jsonl = dataset_dir.absolute() / "synth_val" / "crops.jsonl"
            verify_cfg.write_text(
                json.dumps(
                    {
                        "qwen_meta_dir": str(qwen_meta),
                        "crops_jsonl": str(crops_jsonl),
                        "output_json": str(verify_out),
                        "verify_synth_val_sha256": verify_synth_val_sha256,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            subprocess.run(  # noqa: S603
                [
                    *namespace_prefix,
                    str(py),
                    "-I",
                    "-B",
                    str(verify_script),
                    omr_src,
                    str(verify_cfg),
                ],
                env=base_env,
                cwd=scratch,
                check=True,
                timeout=_rem_timeout(),
            )
            ver_res = json.loads(verify_out.read_text(encoding="utf-8"))
            counts = ver_res["cuda_dispatch_counts"]
            prefill_ok = (
                int(counts.get("chunk_gated_delta_rule", {}).get("prefill", 0))
                > 0
                and int(counts.get("causal_conv1d_fn", {}).get("prefill", 0))
                > 0
            )
            decode_ok = (
                int(
                    counts.get("fused_recurrent_gated_delta_rule", {}).get(
                        "decode", 0
                    )
                )
                > 0
                and int(counts.get("causal_conv1d_update", {}).get("decode", 0))
                > 0
            )
            if not (prefill_ok and decode_ok):
                _stop(f"W8 CUDA kernel dispatch check failed: {counts}")
            if ver_res["fallback_warnings"]:
                _stop(
                    "W8 CUDA fast-path fallback warning emitted: "
                    f"{ver_res['fallback_warnings']}"
                )
            audit = ver_res["token_cap_audit"]
            if (
                float(audit["domain_tokenizer"]["two_stage_pass_rate"]) < 0.99  # noqa: PLR2004
                or float(audit["qwen35_bpe_tokenizer"]["two_stage_pass_rate"])
                < 0.99  # noqa: PLR2004
            ):
                _stop(f"W8 (768, 3072) token-cap audit below 99.0%: {audit}")

            _ = _rem_timeout()
            _write_json(run / "token-cap-audit.json", audit)
            stamp_payload = {
                "schema": "omr-w8-venv-verified-v1",
                "w6_gpu_wheel_lock_sha256": compute_w6_wheel_lock_sha256(
                    W6_GPU_LINUX_X86_64_WHEELS
                ),
                "w8_extension_lock_sha256": compute_w8_extension_lock_sha256(),
                "built_causal_conv1d_sha256": json.loads(
                    manifest_p.read_text(encoding="utf-8")
                )["sha256"],
                "cuda_device": ver_res["cuda_device"],
                "cuda_dispatch_counts": counts,
                "download_bytes": dl_ledger.total_bytes(),
                "token_cap_audit_sha256": _sha256_file_exact(
                    run / "token-cap-audit.json"
                ),
            }
            _ = _rem_timeout()
            _write_json(venv / ".w8-venv-verified.json", stamp_payload)
            _write_json(run / "setup-summary.json", stamp_payload)
            status = "completed"
            return stamp_payload
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
            settle_w8_run(
                downloads,
                reservation_id=res_id,
                status=status,
                runs_parent=runs,
            )


def verify_w8_gpu_venv_ready(downloads_dir: Path) -> dict[str, Any]:
    """Verify ``w8-gpu-venv`` stamp matches locked wheels and built wheel."""
    downloads = downloads_dir.absolute()
    venv = downloads / "w8-gpu-venv"
    stamp_p = venv / ".w8-venv-verified.json"
    manifest_p = downloads / "w8-built-wheels" / "build-manifest.json"
    for p in (venv, stamp_p, manifest_p):
        check_no_symlink_under(p, downloads)
    if not stamp_p.is_file() or not manifest_p.is_file():
        _stop("missing verified w8-gpu-venv; run setup-w8-gpu-venv first")
    stamp = json.loads(stamp_p.read_text(encoding="utf-8"))
    bm = json.loads(manifest_p.read_text(encoding="utf-8"))
    built_whl = downloads / "w8-built-wheels" / str(bm["wheel_filename"])
    if (
        stamp.get("schema") != "omr-w8-venv-verified-v1"
        or stamp.get("w6_gpu_wheel_lock_sha256")
        != compute_w6_wheel_lock_sha256(W6_GPU_LINUX_X86_64_WHEELS)
        or stamp.get("w8_extension_lock_sha256")
        != compute_w8_extension_lock_sha256()
        or stamp.get("built_causal_conv1d_sha256") != bm.get("sha256")
        or not _verified_file(built_whl, int(bm["size"]), str(bm["sha256"]))
    ):
        _stop("w8-gpu-venv verification stamp or built wheel drifted")
    return stamp
