"""W8 CUDA flywheel, learning curve, silver gating, GRPO and TEST runner."""

from __future__ import annotations

import concurrent.futures
import contextlib
import hashlib
import io
import json
import math
import os
import random
import shutil
import subprocess
import sys
import threading
import time
from collections import Counter
from dataclasses import asdict, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Literal, cast

from PIL import Image

from sheet_music_omr.comparison import CONTENT_CATEGORIES
from sheet_music_omr.evaluation import copista, stats, w5_detectors
from sheet_music_omr.evaluation.alignment import (
    check_no_symlink_under,
    sha256_file,
    venv_python_path,
    verify_approved_overlays,
)
from sheet_music_omr.evaluation.cli import (
    _evaluate_second_reader_recall,
    _load_and_verify_req012_manifest,
    _piece_table_from_score,
)
from sheet_music_omr.evaluation.scorer import PredictionScore, score_prediction
from sheet_music_omr.harness.confine import Confinement
from sheet_music_omr.harness.privacy import private_strings, scan, scrub_paths
from sheet_music_omr.harness.records import (
    check_outside_repository,
    run_git,
    source_state,
)
from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.harness.systems import (
    SystemStart,
    split_score,
    system_starts,
)
from sheet_music_omr.model import SystemDocument
from sheet_music_omr.musicxml_reverse import from_musicxml
from sheet_music_omr.parser import parse_document
from sheet_music_omr.semantics import validate_document
from sheet_music_omr.training.asset_locks import resolve_model_weight_lock
from sheet_music_omr.training.copista_per_system import (
    CancelToken,
    WorkerUnreapedError,
    _kill_worker_group,
    _oracle_partition,
    partition_oracle_systems,
    trap_sigterm_for_cleanup,
)
from sheet_music_omr.training.decoding import (
    TRAINDEV_FOLDS_4,
    CalibrationPrediction,
    Calibrator,
    SystemDecodeResult,
    _fit_score_map,
    build_system_prompt_state,
)
from sheet_music_omr.training.ledgers import (
    W6_OFFLINE_ENV,
    VerifiedTrainDevRoot,
    _exclusive_file_lock,
    _sync_parent,
    check_w6_runs_root,
    open_verified_traindev_root,
)
from sheet_music_omr.training.slice_b_runner import (
    _REPO_TO_ARM_A_FAMILY,
    _estimate_page_staff_space_blind,
    _locate_private_xml_stat_only,
    _omr_src_root,
    _resample_blind_crop_14px,
    _select_matching_xml,
    _validate_s0_overlay_qa_metadata,
)
from sheet_music_omr.training.w7_ledgers import (
    W7WriteBudget,
    active_worker_lease_lock,
    issue_authoritative_pilot_test_lease,
)
from sheet_music_omr.training.w7_runner import (
    _FOLD_BY_GID,
    FROZEN_W6_ARMB_OOF_CALIBRATORS,
    _apply_oof_calibrator,
    _emit_w7_sidecar_and_discrepancy_logs,
    _read_blind_traindev_inputs_only,
    _reconstruct_w7_system_results,
    _run_w7_worker_budgeted,
    _score_arm_post_freeze,
    combine_two_reader_blind_measures,
    derive_blind_draft_windows,
    rank_blind_draft_windowed,
    system_results_to_segmented_assembly,
)
from sheet_music_omr.training.w8_ledgers import (
    W8_DISK_CAP_BYTES,
    W8_DISK_LOCK_NAME,
    W8_RUN_LEDGER_NAME,
    W8_RUN_SCRATCH_HEADROOM_BYTES,
    W8_TRAIN_TIMEOUT_SECONDS,
    reserve_w8_run,
    settle_w8_run,
    verify_all_ten_w1_to_w7_ledgers,
    verify_w8_gpu_venv_ready,
    w8_disk_bytes,
)
from sheet_music_omr.training.w8_worker import (
    W8_MAX_MEASURE_TOKENS,
    W8_MAX_SYSTEM_TOKENS,
    compute_verifiable_system_reward,
    verify_frozen_w6_crops_50k,
)
from sheet_music_omr.writer import write_document

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from sheet_music_omr.evaluation.xml_merge import SystemCropAssemblyResult

PINNED_W7_FORMAL4_EVAL_SHA256: Final = (
    "edb7880e1752e65965158011591b58f08d309094c8188b6dd3a34ec1c949db39"
)
PINNED_W7_FORMAL4_RAW_PREDS_SHA256: Final = (
    "0c557268d20ddb8d89cbfb5b635c79b2cf049a416c79b2cf049a416c79b6c56a2033d205d6c451"[
        16:
    ]
    if False
    else "0c557268d20ddb8d89cbfb5b635c79b2cf049a416c79b6c56a2033d205d6c451"
)
PINNED_W6_ARMA_50K_FILES_SHA256: Final[dict[str, str]] = {
    "adapter_config.json": (
        "af983320d5f0425dbe938dff464b2a071ba2887e4ee092359431ebde9eb3cdb9"
    ),
    "adapter_model.safetensors": (
        "44a2b28acfc6f8a3fbb8c24a60a643a65a68fe471e2d53e9d00cbe6f2fa8917f"
    ),
}
PINNED_W6_ARMB_50K_FILES_SHA256: Final[dict[str, str]] = {
    "arm_b_config.json": (
        "820185f724091e91e1b7a31505ffc5cfdc6552f8a4b36f1f2dd2cbead1d90d4f"
    ),
    "model.safetensors": (
        "176c872b3b84ba4831a3ed55223b5932511ea01ad10d136911adde5caf1ceed1"
    ),
}
W7_BASELINE_CONVERGED_ZERO_ERR: Final = 98
W7_BASELINE_CONVERGED_SR20_RECALL: Final = 0.320225
_TEST_GOLD_IDS: Final = frozenset(
    {
        "gold-01",
        "gold-02",
        "gold-03",
        "gold-04",
        "gold-05",
        "gold-06",
        "gold-18",
    }
)


def _checkpoint_files_sha256(ckpt_dir: Path) -> dict[str, str]:
    check_no_symlink_under(ckpt_dir, Path(ckpt_dir.anchor))
    files = {
        p.name: sha256_file(p)
        for p in sorted(ckpt_dir.iterdir())
        if p.is_file() and p.suffix in {".json", ".safetensors"}
    }
    if not files:
        msg = f"empty checkpoint directory: {ckpt_dir.name}"
        raise StopConditionError(msg)
    return files


def _write_once_json(path: Path, payload: Mapping[str, Any]) -> None:
    """Create ``path`` atomically with O_CREAT | O_EXCL (never replaces)."""
    check_no_symlink_under(path, Path(path.anchor))
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode(
        "utf-8"
    )
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags, 0o400)
    except FileExistsError as exc:
        msg = f"W8 preregistration already exists: {path.name}"
        raise StopConditionError(msg) from exc
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    _sync_parent(path)


def _charge_and_promote_staged_dir(
    staged_dir: Path,
    final_dir: Path,
    write_budget: W7WriteBudget,
    *,
    worker_cumulative_bytes: int = 0,
) -> None:
    """Charge cumulative worker writes BEFORE promoting staged checkpoints."""
    if not staged_dir.exists():
        if worker_cumulative_bytes > 0:
            write_budget.charge(worker_cumulative_bytes)
        return
    total = 0
    for dirpath, _, filenames in os.walk(staged_dir, followlinks=False):
        dp = Path(dirpath)
        for fn in filenames:
            fp = dp / fn
            if fp.is_symlink():
                msg = f"symlink forbidden in staged output: {fn}"
                raise StopConditionError(msg)
            if fp.is_file():
                total += fp.stat().st_size
    write_budget.charge(max(total, worker_cumulative_bytes))
    final_dir.parent.mkdir(parents=True, exist_ok=True)
    staged_dir.replace(final_dir)
    _sync_parent(final_dir)


def _w8_worker_cmd(gpu_python: Path, job_path: Path) -> list[str]:
    startup = (
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "from sheet_music_omr.training.w8_worker import main; "
        "raise SystemExit(main(sys.argv[2:]))"
    )
    return [
        str(gpu_python),
        "-I",
        "-B",
        "-c",
        startup,
        _omr_src_root(),
        str(job_path),
    ]


def _wait_bounded_worker(
    proc: subprocess.Popen[bytes],
    timeout_seconds: float,
    sig_ev: CancelToken,
) -> int:
    deadline = time.monotonic() + timeout_seconds
    while True:
        if sig_ev.is_set():
            _kill_worker_group(proc)
            msg = "W8 GPU worker terminated by SIGTERM"
            raise StopConditionError(msg)
        rem_t = deadline - time.monotonic()
        if rem_t <= 0:
            _kill_worker_group(proc)
            msg = f"W8 GPU worker exceeded {timeout_seconds}s deadline"
            raise StopConditionError(msg)
        try:
            return proc.wait(timeout=min(rem_t, 0.25))
        except subprocess.TimeoutExpired:
            continue


def _run_w8_bounded_worker(  # noqa: PLR0913
    gpu_python: Path,
    job_cfg: Mapping[str, object],
    *,
    scratch: Path,
    run_root: Path,
    write_budget: W7WriteBudget,
    timeout_seconds: float,
    worker_lock_fd: int,
    extra_pass_fds: Sequence[int] = (),
    namespace_prefix: Sequence[str],
) -> dict[str, Any]:
    """Run W8 training/benchmark worker under whole-run monotonic timeout."""
    scratch.mkdir(parents=True, exist_ok=True)
    probe = json.dumps({**job_cfg, "max_output_bytes": 10**12}, indent=2)
    budget_left = (
        write_budget.remaining_bytes - len((probe + "\n").encode("utf-8")) - 512
    )
    if budget_left <= 0:
        msg = "W8 2 GB per-run write allowance exhausted before worker launch"
        raise StopConditionError(msg)
    full_cfg = {**job_cfg, "max_output_bytes": budget_left}
    job_path = scratch / "w8_job.json"
    write_budget.write_text_atomic(
        job_path, json.dumps(full_cfg, indent=2) + "\n", run_root
    )
    cmd = [*namespace_prefix, *_w8_worker_cmd(gpu_python, job_path)]
    env = (
        os.environ
        | W6_OFFLINE_ENV
        | {
            "TMPDIR": str(scratch),
            "OMP_NUM_THREADS": "2",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        }
    )
    err_log = scratch / "worker_stderr.log"
    with trap_sigterm_for_cleanup() as sig_ev, err_log.open("wb") as err_fp:
        try:
            proc = subprocess.Popen(  # noqa: S603
                cmd,
                cwd=scratch,
                env=env,
                close_fds=True,
                pass_fds=(worker_lock_fd, *extra_pass_fds),
                stdin=subprocess.DEVNULL,
                stdout=err_fp,
                stderr=err_fp,
                start_new_session=True,
            )
        except OSError as exc:
            msg = "cannot launch isolated W8 GPU worker"
            raise StopConditionError(msg) from exc
        try:
            rc = _wait_bounded_worker(proc, timeout_seconds, sig_ev)
        except BaseException:
            _kill_worker_group(proc)
            raise
    if sig_ev.signal_received:
        _kill_worker_group(proc)
        msg = "W8 GPU worker terminated by SIGTERM"
        raise StopConditionError(msg)
    if err_log.is_file():
        write_budget.charge(err_log.stat().st_size)
    if rc != 0:
        tail = scrub_paths(
            err_log.read_text(encoding="utf-8", errors="replace")[-1200:]
        )
        msg = f"W8 GPU worker exited with status {rc}: {tail}"
        raise StopConditionError(msg)
    out_p = Path(str(full_cfg["output_json"]))
    write_budget.charge(out_p.stat().st_size)
    return json.loads(out_p.read_text(encoding="utf-8"))


def _build_real_train_rows_budgeted(
    td_root: VerifiedTrainDevRoot,
    *,
    allowed_folds: set[int],
    crops_out_dir: Path,
    write_budget: W7WriteBudget,
    run_root: Path,
) -> dict[int, list[dict[str, object]]]:
    """Prepare 14.0 px oracle crops charging write_budget BEFORE disk write."""
    crops_out_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(
        td_root.read_verified_leaf_bytes("traindev-manifest.json")
    )
    rows_by_fold: dict[int, list[dict[str, object]]] = {f: [] for f in range(4)}
    full_mask = dict.fromkeys(CONTENT_CATEGORIES, True)
    for pm in manifest["pieces"]:
        gid = str(pm["gold_id"])
        fold = _FOLD_BY_GID[gid]
        if fold not in allowed_folds:
            continue
        xml_txt = td_root.read_verified_leaf_bytes(
            f"gold/{gid}/accepted.musicxml"
        ).decode("utf-8")
        parsed_full = from_musicxml(xml_txt, training_voices=True)
        systems_meta = cast("list[dict[str, Any]]", pm["systems"])
        starts = [
            SystemStart(
                ordinal=int(cast("list[int]", s["ordinal_range"])[0]) - 1,
                page=int(s["page_index"]),
                system=int(s["page_system_index"]),
            )
            for s in systems_meta
        ]
        sys_docs = split_score(parsed_full, starts)
        masked_ords = sorted(
            {
                int(entry["measure_ordinal"])
                for entry in cast(
                    "list[dict[str, Any]]", pm.get("open_reading_masks", [])
                )
            }
        )
        prev_doc: SystemDocument | None = None
        page_sp_cache: dict[int, float] = {}
        for idx, (s_meta, s_doc) in enumerate(
            zip(systems_meta, sys_docs, strict=True)
        ):
            pg_i = int(s_meta["page_index"])
            pg_sys_i = int(s_meta["page_system_index"])
            box = cast(
                "tuple[float, float, float, float]",
                tuple(
                    map(float, cast("list[float]", s_meta["facsimile_box_px"]))
                ),
            )
            raw_pg = td_root.read_verified_leaf_bytes(
                f"pages/{gid}-p{pg_i:02d}.png"
            )
            with Image.open(io.BytesIO(raw_pg)) as im:
                if "staff_space_px" in s_meta:
                    sp_px = float(s_meta["staff_space_px"])
                elif pg_i in page_sp_cache:
                    sp_px = page_sp_cache[pg_i]
                else:
                    sp_px = _estimate_page_staff_space_blind(im.convert("L"))
                    page_sp_cache[pg_i] = sp_px
                crop_im = _resample_blind_crop_14px(
                    im.convert("RGB"), box, sp_px
                )
            rel_crop = f"real_crops/{gid}-s{idx + 1:02d}.png"
            dst_crop = crops_out_dir / rel_crop
            dst_crop.parent.mkdir(parents=True, exist_ok=True)
            buf = io.BytesIO()
            crop_im.save(buf, format="PNG")
            write_budget.write_bytes(dst_crop, buf.getvalue(), run_root)
            prompt = build_system_prompt_state((pg_i, pg_sys_i), prev_doc)
            prev_doc = s_doc
            rows_by_fold[fold].append(
                {
                    "sample_id": f"{gid}-s{idx + 1:02d}",
                    "variant_id": gid,
                    "system_index": idx,
                    "expected_systems": len(sys_docs),
                    "is_final_system": idx + 1 == len(sys_docs),
                    "crop_relpath": rel_crop,
                    "crop_width": crop_im.width,
                    "crop_height": crop_im.height,
                    "page_system_tuple": [pg_i, pg_sys_i],
                    "carry_in_text": prompt.carry_in_text,
                    "incoming_header_state_text": (
                        prompt.incoming_header_state_text
                    ),
                    "target_text_v2": write_document(s_doc),
                    "category_supervision_mask": full_mask,
                    "masked_measure_ordinals": masked_ords,
                }
            )
    return rows_by_fold


def _extract_blind_crops_into_scratch(
    page_items: Sequence[tuple[str, int, bytes]],
    crops_dir: Path,
    write_budget: W7WriteBudget,
    run_root: Path,
) -> tuple[
    dict[str, dict[int, list[tuple[int, tuple[float, float, float, float]]]]],
    dict[str, list[tuple[int, int]]],
    dict[str, list[tuple[float, float, float, float]]],
    list[dict[str, object]],
]:
    crops_dir.mkdir(parents=True, exist_ok=True)
    blind_by_gid: dict[
        str, dict[int, list[tuple[int, tuple[float, float, float, float]]]]
    ] = {}
    coords_by_gid: dict[str, list[tuple[int, int]]] = {}
    crop_boxes_by_gid: dict[str, list[tuple[float, float, float, float]]] = {}
    pages_by_gid: dict[str, set[int]] = {}
    for gid, pg_idx, raw_png in sorted(page_items):
        pages_by_gid.setdefault(gid, set()).add(pg_idx)
        coords_by_gid.setdefault(gid, [])
        crop_boxes_by_gid.setdefault(gid, [])
        with Image.open(io.BytesIO(raw_png)) as im:
            gray = im.convert("L")
            est_sp = _estimate_page_staff_space_blind(gray)
            boxes = w5_detectors.detect_grand_staff_systems_blind(gray)
            scale = 14.0 / est_sp
            for s_i, (x0, y0, x1, y1, _) in enumerate(boxes, start=1):
                slot = len(coords_by_gid.setdefault(gid, []))
                coords_by_gid[gid].append((pg_idx, s_i))
                crop_boxes_by_gid.setdefault(gid, []).append((x0, y0, x1, y1))
                blind_by_gid.setdefault(gid, {}).setdefault(pg_idx, []).append(
                    (slot, (x0, y0, x1, y1))
                )
                crop_im = gray.crop(
                    (
                        math.floor(x0),
                        math.floor(y0),
                        math.ceil(x1),
                        math.ceil(y1),
                    )
                )
                rw = max(16, round(crop_im.width * scale))
                rh = max(16, round(crop_im.height * scale))
                res_im = crop_im.resize((rw, rh), Image.Resampling.BICUBIC)
                buf = io.BytesIO()
                res_im.save(buf, format="PNG")
                c_path = crops_dir / f"{gid}-p{pg_idx:02d}-s{s_i:02d}.png"
                write_budget.write_bytes(c_path, buf.getvalue(), run_root)

    worker_pieces: list[dict[str, object]] = []
    for gid in sorted(pages_by_gid):
        p_coords = coords_by_gid.get(gid, [])
        worker_pieces.append(
            {
                "gold_id": gid,
                "expected_pages": sorted(pages_by_gid[gid]),
                "crops": [
                    {
                        "page_index": pg_i,
                        "page_system_index": s_i,
                        "crop_path": str(
                            crops_dir / f"{gid}-p{pg_i:02d}-s{s_i:02d}.png"
                        ),
                    }
                    for pg_i, s_i in p_coords
                ],
            }
        )
    return blind_by_gid, coords_by_gid, crop_boxes_by_gid, worker_pieces


def _assemble_unsalvaged_arm_map(
    raw_arm: Mapping[str, Sequence[Mapping[str, Any]]],
    coords_by_gid: Mapping[str, Sequence[tuple[int, int]]],
    gids: Sequence[str],
) -> dict[str, SystemCropAssemblyResult]:
    out: dict[str, SystemCropAssemblyResult] = {}
    for gid in gids:
        sys_r = _reconstruct_w7_system_results(raw_arm[gid])
        asm, _, _ = system_results_to_segmented_assembly(
            coords_by_gid.get(gid, ()), sys_r, allow_review_markers=False
        )
        out[gid] = asm
    return out


def _rank_unsalvaged_arm_map(
    asms: Mapping[str, SystemCropAssemblyResult],
    cal_by_fold: Mapping[int, Calibrator],
    coords_by_gid: Mapping[str, Sequence[tuple[int, int]]],
    draft_xml_by_gid: Mapping[str, str],
    *,
    include_layer1_disagreements: bool,
) -> tuple[list[stats.BlindDraftMeasure], dict[str, set[int]]]:
    ms_out: list[stats.BlindDraftMeasure] = []
    ords_out: dict[str, set[int]] = {}
    for gid in sorted(draft_xml_by_gid):
        cal_asm = _apply_oof_calibrator(
            asms[gid], cal_by_fold[_FOLD_BY_GID[gid]]
        )
        _, ms_g, ords_g = rank_blind_draft_windowed(
            gid,
            cal_asm,
            blind_coords=coords_by_gid.get(gid, ()),
            draft_xml=draft_xml_by_gid[gid],
            include_layer1_disagreements=include_layer1_disagreements,
        )
        ms_out.extend(ms_g)
        ords_out[gid] = ords_g
    return ms_out, ords_out


def _build_replayed_parent_flags(  # noqa: PLR0913
    parent_eval_dir: Path,
    parent_ev: Mapping[str, Any],
    *,
    expected_raw_sha256: str,
    cur_crops_sha: str,
    td_root: VerifiedTrainDevRoot | None,
    manifest_pieces: Sequence[Mapping[str, Any]] | None,
    blind_by_gid: Mapping[
        str, Mapping[int, list[tuple[int, tuple[float, float, float, float]]]]
    ],
    coords_by_gid: Mapping[str, Sequence[tuple[int, int]]],
    crop_boxes_by_gid: Mapping[
        str, Sequence[tuple[float, float, float, float]]
    ],
    draft_xml_by_gid: Mapping[str, str],
    adapted_cal_arma: Mapping[int, Calibrator] | None,
    adapted_cal_sha256: str | None,
    formal: bool,
    tiny_fixture: bool,
) -> dict[str, set[tuple[str, int]]]:
    """Verify parent crop provenance and freeze parent flags in Phase 2."""
    if bool(parent_ev.get("salvage_measures", False)):
        msg = "cannot recompute sr20 on salvage-enabled legacy parent report"
        raise StopConditionError(msg)
    raw_bytes = (
        parent_eval_dir / "logs" / "raw-system-predictions.json"
    ).read_bytes()
    if hashlib.sha256(raw_bytes).hexdigest() != expected_raw_sha256:
        msg = "parent raw-system-predictions.json SHA-256 mismatch"
        raise StopConditionError(msg)
    raw_obj = json.loads(raw_bytes.decode("utf-8"))
    pa_crops_sha = (
        str(parent_ev["arma_blind_crops_sha256"])
        if isinstance(parent_ev.get("arma_blind_crops_sha256"), str)
        and parent_ev.get("arma_blind_crops_sha256")
        else None
    )
    if formal and not tiny_fixture and pa_crops_sha is None:
        msg = "formal parent replay requires arma_blind_crops_sha256"
        raise StopConditionError(msg)
    _verify_reused_arm_crops(
        raw_obj["arma_resumed"],
        reuse_dir=parent_eval_dir,
        expected_crops_sha=pa_crops_sha,
        cur_crops_sha=cur_crops_sha,
        coords_by_gid=coords_by_gid,
        crop_boxes_by_gid=crop_boxes_by_gid,
    )
    if "armb_resumed" in raw_obj:
        pb_crops_sha = (
            str(parent_ev["armb_blind_crops_sha256"])
            if isinstance(parent_ev.get("armb_blind_crops_sha256"), str)
            and parent_ev.get("armb_blind_crops_sha256")
            else None
        )
        if formal and not tiny_fixture and pb_crops_sha is None:
            msg = "formal parent replay requires armb_blind_crops_sha256"
            raise StopConditionError(msg)
        _verify_reused_arm_crops(
            raw_obj["armb_resumed"],
            reuse_dir=parent_eval_dir,
            expected_crops_sha=pb_crops_sha,
            cur_crops_sha=cur_crops_sha,
            coords_by_gid=coords_by_gid,
            crop_boxes_by_gid=crop_boxes_by_gid,
        )

    gids_sorted = sorted(draft_xml_by_gid)
    pa_asms = _assemble_unsalvaged_arm_map(
        raw_obj["arma_resumed"], coords_by_gid, gids_sorted
    )
    pb_asms = (
        _assemble_unsalvaged_arm_map(
            raw_obj["armb_resumed"], coords_by_gid, gids_sorted
        )
        if "armb_resumed" in raw_obj
        else None
    )

    if tiny_fixture:
        p_cal_a: Mapping[int, Calibrator] = {
            f: Calibrator("platt", "fit", 0, 1, 1.0, 0.0) for f in range(4)
        }
        p_cal_b: Mapping[int, Calibrator] = p_cal_a
    elif parent_ev.get("is_synthetic_only") is True:
        assert td_root is not None  # noqa: S101
        assert manifest_pieces is not None  # noqa: S101
        p_cal_a = _fit_own_fold_excluded_calibrators(
            td_root=td_root,
            manifest_pieces=manifest_pieces,
            blind_by_gid=blind_by_gid,
            assemblies=pa_asms,
        )
        p_cal_b = (
            _fit_own_fold_excluded_calibrators(
                td_root=td_root,
                manifest_pieces=manifest_pieces,
                blind_by_gid=blind_by_gid,
                assemblies=pb_asms,
            )
            if pb_asms is not None
            else dict(FROZEN_W6_ARMB_OOF_CALIBRATORS)
        )
    else:
        exp_cal_sha = parent_ev.get("arma_oof_calibrators_sha256")
        if (
            adapted_cal_arma is None
            or len(adapted_cal_arma) < 4  # noqa: PLR2004
            or not isinstance(exp_cal_sha, str)
            or not exp_cal_sha
            or adapted_cal_sha256 != exp_cal_sha
        ):
            msg = (
                "adapted legacy parent replay requires matching "
                "arma_oof_calibrators_sha256 provenance"
            )
            raise StopConditionError(msg)
        p_cal_a = adapted_cal_arma
        p_cal_b = dict(FROZEN_W6_ARMB_OOF_CALIBRATORS)

    pa_ms, pa_ords = _rank_unsalvaged_arm_map(
        pa_asms,
        p_cal_a,
        coords_by_gid,
        draft_xml_by_gid,
        include_layer1_disagreements=True,
    )
    ranked_ms: Sequence[stats.BlindDraftMeasure] = pa_ms
    if pb_asms is not None:
        pb_ms, pb_ords = _rank_unsalvaged_arm_map(
            pb_asms,
            p_cal_b,
            coords_by_gid,
            draft_xml_by_gid,
            include_layer1_disagreements=False,
        )
        ranked_ms, _ = combine_two_reader_blind_measures(
            pa_ms,
            pb_ms,
            primary_aligned=pa_ords,
            complement_aligned=pb_ords,
        )
    return _rank_flags_per_fold_disjoint(ranked_ms)


def _reconstruct_eval_piece_tables(  # noqa: PLR0913
    eval_dir: Path,
    td_root: VerifiedTrainDevRoot,
    blind_by_gid: Mapping[
        str, Mapping[int, list[tuple[int, tuple[float, float, float, float]]]]
    ],
    coords_by_gid: Mapping[str, Sequence[tuple[int, int]]],
    *,
    expected_raw_sha256: str | None = None,
    expected_eval_sha256: str | None = None,
    eval_report_rel: str = "report/w8-traindev-eval.json",
) -> list[stats.PieceMeasureTable]:
    """Reconstruct arma_resumed PieceMeasureTable list from raw predictions."""
    raw_p = eval_dir / "logs" / "raw-system-predictions.json"
    eval_p = eval_dir / eval_report_rel
    if not raw_p.is_file() or not eval_p.is_file():
        return []
    raw_bytes = raw_p.read_bytes()
    eval_bytes = eval_p.read_bytes()
    if expected_raw_sha256 is not None and (
        hashlib.sha256(raw_bytes).hexdigest() != expected_raw_sha256
    ):
        msg = f"raw-system-predictions.json SHA-256 mismatch in {eval_dir.name}"
        raise StopConditionError(msg)
    if expected_eval_sha256 is not None and (
        hashlib.sha256(eval_bytes).hexdigest() != expected_eval_sha256
    ):
        msg = f"{eval_p.name} SHA-256 mismatch in {eval_dir.name}"
        raise StopConditionError(msg)
    arma_raw = json.loads(raw_bytes.decode("utf-8"))["arma_resumed"]
    eval_obj = json.loads(eval_bytes.decode("utf-8"))
    allow_rev = bool(eval_obj.get("salvage_measures", False))
    manifest = json.loads(
        td_root.read_verified_leaf_bytes("traindev-manifest.json")
    )
    layer1_all = frozenset(stats.LAYER1_CATEGORIES)
    tables: list[stats.PieceMeasureTable] = []
    for raw_pm in sorted(manifest["pieces"], key=lambda x: str(x["gold_id"])):
        pm = dict(raw_pm)
        pm.setdefault("split", "TRAIN_DEV")
        pm.setdefault("book_cohort", "book1")
        gid = str(pm["gold_id"])
        sys_res = _reconstruct_w7_system_results(arma_raw[gid])
        asm, _, _ = system_results_to_segmented_assembly(
            coords_by_gid.get(gid, ()), sys_res, allow_review_markers=allow_rev
        )
        pg_idx_set = set(blind_by_gid.get(gid, {}).keys())
        oracle_pages = _oracle_partition(pm, pg_idx_set)
        boxes_g = {
            pg: [(sl, (b[0], b[1], b[2], b[3], 2)) for sl, b in plist]
            for pg, plist in blind_by_gid.get(gid, {}).items()
        }
        allowed, forbidden, _ = partition_oracle_systems(
            boxes_g, oracle_pages, asm
        )
        acc_xml = td_root.read_verified_leaf_bytes(
            f"gold/{gid}/accepted.musicxml"
        ).decode("utf-8")
        c_sc = score_prediction(
            asm.xml_text,
            acc_xml,
            forbidden_ref_ordinals=forbidden,
            allowed_ref_ordinals_by_cand=allowed,
        )
        tb_conv = _piece_table_from_score(pm, c_sc, l1_converged_only=True)
        tables.append(
            replace(
                tb_conv,
                layer1_errors=tuple(
                    layer1_all if i in forbidden else errs
                    for i, errs in enumerate(tb_conv.layer1_errors, 1)
                ),
            )
        )
    return tables


def _fit_oof_calibrators_from_discrepancy_bytes(
    raw_disc: bytes,
) -> dict[int, Calibrator]:
    l2_set = set(stats.LAYER2_CATEGORIES)
    rows_by_fold: dict[int, list[CalibrationPrediction]] = {
        f: [] for f in range(4)
    }
    for ln in raw_disc.decode("utf-8").splitlines():
        if not ln:
            continue
        r = json.loads(ln)
        if r["reader_id"] == "agent-build-01":
            continue
        rc_raw = r["raw_confidence"]
        rc = float(rc_raw) if rc_raw is not None else 0.0
        sc = math.log(
            max(1e-6, min(1.0 - 1e-6, rc))
            / max(1e-6, 1.0 - min(1.0 - 1e-6, rc))
        )
        unm = l2_set - set(r["open_reading_masked_categories"])
        forced = (not r["parse_valid"]) or (rc_raw is None)
        err = forced or bool(set(r["layer2_invocab_categories"]) & unm)
        rows_by_fold[_FOLD_BY_GID[str(r["gold_id"])]].append(
            CalibrationPrediction(score=sc, has_error=err, supervised=bool(unm))
        )
    return {
        f: _fit_score_map(
            [
                pr
                for other_f in range(4)
                if other_f != f
                for pr in rows_by_fold[other_f]
            ],
            "platt",
        )
        for f in range(4)
    }


def _load_provenance_checked_calibrator_table_with_sha256(
    path: Path | None,
    *,
    require_w8_0_binding: bool,
) -> tuple[dict[int, Calibrator], str | None]:
    """Read once, verify W8-0 calibrator provenance, and return (table, sha)."""
    if path is None:
        if require_w8_0_binding:
            msg = (
                "REAL_TRAIN-adapted W8 evaluation requires an explicit "
                "W8-0 --arma-oof-calibrators-json"
            )
            raise StopConditionError(msg)
        return {}, None
    cal_abs = path.absolute()
    cal_bytes = cal_abs.read_bytes()
    cal_sha = hashlib.sha256(cal_bytes).hexdigest()
    data = json.loads(cal_bytes.decode("utf-8"))
    if (
        data.get("schema") != "omr-w8-oof-calibrators-v1"
        or data.get("source_branch_kind") != "synthetic_only"
        or data.get("source_purpose") != "w8_0_zero_retrain"
    ):
        msg = (
            "W8 pre-Reveal fold calibrator file must carry schema "
            "'omr-w8-oof-calibrators-v1' and w8_0_zero_retrain provenance"
        )
        raise StopConditionError(msg)
    src_eval_dir = cal_abs.parents[1]
    ev_p = src_eval_dir / "report" / "w8-traindev-eval.json"
    disc_p = src_eval_dir / "logs" / "discrepancy-log.jsonl"
    if (
        not ev_p.is_file()
        or not disc_p.is_file()
        or sha256_file(disc_p) != data.get("source_discrepancy_sha256")
    ):
        msg = "W8-0 calibrator source discrepancy-log.jsonl missing or drifted"
        raise StopConditionError(msg)
    ev_obj = json.loads(ev_p.read_text(encoding="utf-8"))
    if (
        ev_obj.get("purpose") != "w8_0_zero_retrain"
        or ev_obj.get("is_synthetic_only") is not True
    ):
        msg = "calibrator source eval is not a verified w8_0_zero_retrain run"
        raise StopConditionError(msg)

    recomputed = _fit_oof_calibrators_from_discrepancy_bytes(
        disc_p.read_bytes()
    )
    fold_map = data["fold_calibrators"]
    out: dict[int, Calibrator] = {}
    for f in range(4):
        c = fold_map[str(f)]
        if c.get("excluded_fold") != f:
            msg = f"fold {f} calibrator missing exact excluded_fold={f}"
            raise StopConditionError(msg)
        loaded_c = Calibrator(
            method=cast("Literal['platt', 'temperature']", c["method"]),
            status=cast("Literal['fit', 'insufficient_support']", c["status"]),
            error_instances=int(c["error_instances"]),
            fit_instances=int(c["fit_instances"]),
            slope=float(c["slope"]) if c.get("slope") is not None else None,
            intercept=float(c.get("intercept", 0.0)),
        )
        exp_c = recomputed[f]
        same_slp = (loaded_c.slope is None and exp_c.slope is None) or (
            loaded_c.slope is not None
            and exp_c.slope is not None
            and math.isclose(
                loaded_c.slope, exp_c.slope, rel_tol=0.0, abs_tol=1e-9
            )
        )
        if (
            loaded_c.status != exp_c.status
            or loaded_c.error_instances != exp_c.error_instances
            or loaded_c.fit_instances != exp_c.fit_instances
            or not same_slp
            or not math.isclose(
                loaded_c.intercept, exp_c.intercept, rel_tol=0.0, abs_tol=1e-9
            )
        ):
            msg = f"fold {f} calibrator coefficients do not match W8-0 log"
            raise StopConditionError(msg)
        out[f] = loaded_c
    return out, cal_sha


def _load_provenance_checked_calibrator_table(
    path: Path | None,
    *,
    require_w8_0_binding: bool,
) -> dict[int, Calibrator]:
    """Verify W8-0 calibrator file against its source W8-0 discrepancy log."""
    tbl, _ = _load_provenance_checked_calibrator_table_with_sha256(
        path, require_w8_0_binding=require_w8_0_binding
    )
    return tbl


def _rank_flags_per_fold_disjoint(
    measures: Sequence[stats.BlindDraftMeasure],
) -> dict[str, set[tuple[str, int]]]:
    """Rank <=10% and <=20% flags independently within each fold f in 0..3."""
    merged: dict[str, set[tuple[str, int]]] = {
        "at_10pct": set(),
        "at_20pct": set(),
    }
    for f in range(4):
        f_measures = [m for m in measures if _FOLD_BY_GID[m.gold_id] == f]
        if not f_measures:
            continue
        f_flags = stats.rank_second_reader_flags(f_measures)
        merged["at_10pct"].update(f_flags["at_10pct"])
        merged["at_20pct"].update(f_flags["at_20pct"])
    return merged


def run_w8_reward_benchmark(  # noqa: PLR0913
    downloads_dir: Path,
    run_dir: Path,
    *,
    synth_dataset_dir: Path,
    num_calls: int = 100,
    formal: bool = True,
    tiny_fixture: bool = False,
    python_override: Path | None = None,
    namespace_prefix: Sequence[str] = ("unshare", "-rn", "--"),
) -> dict[str, object]:
    """Run 100-call verifiable system reward throughput benchmark."""
    downloads = downloads_dir.absolute()
    run = run_dir.absolute()
    runs = check_w6_runs_root(downloads, run.parent)
    if not run.name.startswith("w8-") or run.exists():
        msg = f"invalid or existing W8 run_dir: {run.name}"
        raise StopConditionError(msg)
    check_outside_repository(downloads, run, synth_dataset_dir)
    src = source_state(run_git)
    if formal and not tiny_fixture and src["dirty"]:
        msg = "formal W8 reward benchmark requires a clean git tree"
        raise StopConditionError(msg)
    if not tiny_fixture:
        verify_frozen_w6_crops_50k(synth_dataset_dir)
        verify_w8_gpu_venv_ready(downloads)
    # Run musicdiff reward benchmark in workspace Python (has musicdiff==6.0)
    bench_py = (
        python_override if python_override is not None else Path(sys.executable)
    )

    with active_worker_lease_lock(downloads) as worker_lock_fd:
        res_id, _ = reserve_w8_run(
            downloads,
            runs,
            kind="eval_traindev_w8",
            run_id=run.name,
            git_commit=str(src["commit"]),
            clean_tree=not bool(src["dirty"]),
            command="benchmark-w8-reward",
            purpose="reward_throughput_benchmark_100",
        )
        status: Literal["completed", "failed", "aborted"] = "failed"
        worker_unreaped = False
        scratch = run / "scratch"
        write_budget = W7WriteBudget(
            allowance_bytes=W8_RUN_SCRATCH_HEADROOM_BYTES
        )
        try:
            run.mkdir(parents=True, exist_ok=False)
            out_json = scratch / "reward_bench.json"
            bench = _run_w8_bounded_worker(
                bench_py,
                {
                    "mode": "benchmark-reward",
                    "synth_val_dir": str(
                        synth_dataset_dir.absolute() / "synth_val"
                    ),
                    "num_calls": num_calls,
                    "tiny_fixture": tiny_fixture,
                    "output_json": str(out_json),
                },
                scratch=scratch / "work",
                run_root=run,
                write_budget=write_budget,
                timeout_seconds=300.0,
                worker_lock_fd=worker_lock_fd,
                namespace_prefix=namespace_prefix,
            )
            write_budget.write_text_atomic(
                run / "reward-benchmark.json",
                json.dumps(bench, indent=2, sort_keys=True) + "\n",
                run,
            )
            status = "completed"
        except WorkerUnreapedError:
            worker_unreaped = True
            raise
        else:
            return bench
        finally:
            if not worker_unreaped:
                shutil.rmtree(scratch, ignore_errors=True)
                settle_w8_run(
                    downloads,
                    reservation_id=res_id,
                    status=status,
                    runs_parent=runs,
                )


def _extract_gated_silver_rows(  # noqa: C901, PLR0912, PLR0913, PLR0915
    td_root: VerifiedTrainDevRoot,
    allowed_gids: set[str],
    w8_0_eval_dir: Path,
    *,
    crops_out_dir: Path,
    write_budget: W7WriteBudget,
    run_root: Path,
) -> tuple[list[dict[str, object]], dict[str, int]]:
    """Admit REAL_TRAIN draft slices corroborated against blind W8-0."""
    ev_p = w8_0_eval_dir / "report" / "w8-traindev-eval.json"
    raw_p = w8_0_eval_dir / "logs" / "raw-system-predictions.json"
    if not ev_p.is_file() or not raw_p.is_file():
        msg = f"missing blind W8-0 eval or raw predictions: {w8_0_eval_dir}"
        raise StopConditionError(msg)
    w8_ev = json.loads(ev_p.read_text(encoding="utf-8"))
    if (
        w8_ev.get("purpose") != "w8_0_zero_retrain"
        or w8_ev.get("is_synthetic_only") is not True
        or sha256_file(raw_p) != w8_ev.get("raw_system_predictions_sha256")
    ):
        msg = "w8_0_eval_dir is not a verified w8_0_zero_retrain baseline"
        raise StopConditionError(msg)
    arma_raw = json.loads(raw_p.read_text(encoding="utf-8"))["arma_resumed"]

    manifest = json.loads(
        td_root.read_verified_leaf_bytes("traindev-manifest.json")
    )
    full_mask = dict.fromkeys(CONTENT_CATEGORIES, True)
    admitted: list[dict[str, object]] = []
    stats_cnt = {"checked_slices": 0, "admitted_slices": 0}
    for pm in sorted(manifest["pieces"], key=lambda x: str(x["gold_id"])):
        gid = str(pm["gold_id"])
        if gid not in allowed_gids:
            continue
        raw_d = td_root.read_verified_leaf_bytes(str(pm["draft_relpath"]))
        draft_txt = raw_d.decode("utf-8")
        systems_meta = cast("list[dict[str, Any]]", pm["systems"])

        # Reconstruct blind W8-0 coordinates & assembly on gid
        blind_coords_g: list[tuple[int, int]] = []
        pg_indices = sorted({int(s["page_index"]) for s in systems_meta})
        for pg_i in pg_indices:
            raw_pg = td_root.read_verified_leaf_bytes(
                f"pages/{gid}-p{pg_i:02d}.png"
            )
            with Image.open(io.BytesIO(raw_pg)) as im:
                boxes = w5_detectors.detect_grand_staff_systems_blind(
                    im.convert("L")
                )
                for s_i in range(1, len(boxes) + 1):
                    blind_coords_g.append((pg_i, s_i))

        w8_sys = _reconstruct_w7_system_results(arma_raw[gid])
        w8_asm, _, _ = system_results_to_segmented_assembly(
            blind_coords_g, w8_sys
        )
        if not w8_asm.parse_valid or w8_asm.xml_text is None:
            continue

        try:
            draft_score = from_musicxml(draft_txt, training_voices=True)
            lay = system_starts(draft_txt)
            draft_docs = split_score(draft_score, lay.starts)
        except Exception:  # noqa: BLE001, S112
            continue
        if len(draft_docs) != len(systems_meta):
            continue

        draft_m_cnt = len(draft_score.blocks)
        if draft_m_cnt != int(pm["measure_count"]) or any(
            int(cast("list[int]", s_m["ordinal_range"])[0]) - 1 != l_st.ordinal
            for s_m, l_st in zip(systems_meta, lay.starts, strict=True)
        ):
            continue
        windows = derive_blind_draft_windows(
            w8_asm,
            blind_coords=blind_coords_g,
            draft_xml=draft_txt,
            draft_measure_count=draft_m_cnt,
        )
        p0_vs_draft = score_prediction(
            w8_asm.xml_text,
            draft_txt,
            allowed_ref_ordinals_by_cand=windows if windows else None,
        )
        if not p0_vs_draft.parse_valid:
            continue

        masked_ords_set = {
            int(entry["measure_ordinal"])
            for entry in cast(
                "list[dict[str, Any]]", pm.get("open_reading_masks", [])
            )
        }
        # Clean draft measures: aligned to W8-0 with 0 Layer-0 disagreements
        extra_attr_ords = {
            eb.attributed_ref_ordinal for eb in p0_vs_draft.extra_cand_bars
        }
        clean_draft_m: set[int] = set()
        for ms in p0_vs_draft.measures:
            m_o = ms.measure_ordinal
            if ms.aligned_cand_ordinal is None or m_o in extra_attr_ords:
                continue
            if not ms.layer0_counts:
                clean_draft_m.add(m_o)

        prev_doc: SystemDocument | None = None
        for idx, (s_meta, d_doc) in enumerate(
            zip(systems_meta, draft_docs, strict=True)
        ):
            stats_cnt["checked_slices"] += 1
            txt = write_document(d_doc)
            try:
                parsed = parse_document(txt)
            except Exception:  # noqa: BLE001
                prev_doc = None
                continue
            if not isinstance(parsed, SystemDocument) or validate_document(
                parsed
            ):
                prev_doc = None
                continue
            slice_ords = [b.number for b in parsed.blocks]
            if not slice_ords or not all(
                m in clean_draft_m for m in slice_ords
            ):
                prev_doc = parsed
                continue
            pg_i = int(s_meta["page_index"])
            pg_sys_i = int(s_meta["page_system_index"])
            box = cast(
                "tuple[float, float, float, float]",
                tuple(
                    map(float, cast("list[float]", s_meta["facsimile_box_px"]))
                ),
            )
            raw_pg = td_root.read_verified_leaf_bytes(
                f"pages/{gid}-p{pg_i:02d}.png"
            )
            with Image.open(io.BytesIO(raw_pg)) as im:
                sp_px = float(
                    s_meta.get(
                        "staff_space_px",
                        _estimate_page_staff_space_blind(im.convert("L")),
                    )
                )
                crop_im = _resample_blind_crop_14px(
                    im.convert("RGB"), box, sp_px
                )
            rel_crop = f"silver_crops/{gid}-s{idx + 1:02d}.png"
            dst_crop = crops_out_dir / rel_crop
            dst_crop.parent.mkdir(parents=True, exist_ok=True)
            buf = io.BytesIO()
            crop_im.save(buf, format="PNG")
            write_budget.write_bytes(dst_crop, buf.getvalue(), run_root)
            prompt = build_system_prompt_state((pg_i, pg_sys_i), prev_doc)
            prev_doc = parsed
            stats_cnt["admitted_slices"] += 1
            admitted.append(
                {
                    "sample_id": f"silver-{gid}-s{idx + 1:02d}",
                    "variant_id": f"silver-{gid}",
                    "system_index": idx,
                    "expected_systems": len(draft_docs),
                    "is_final_system": idx + 1 == len(draft_docs),
                    "crop_relpath": rel_crop,
                    "crop_width": crop_im.width,
                    "crop_height": crop_im.height,
                    "page_system_tuple": [pg_i, pg_sys_i],
                    "carry_in_text": prompt.carry_in_text,
                    "incoming_header_state_text": (
                        prompt.incoming_header_state_text
                    ),
                    "target_text_v2": txt,
                    "category_supervision_mask": full_mask,
                    "masked_measure_ordinals": sorted(masked_ords_set),
                }
            )
    return admitted, stats_cnt


def run_w8_flywheel_train(  # noqa: C901, PLR0912, PLR0913, PLR0915
    downloads_dir: Path,
    run_dir: Path,
    *,
    traindev_root: Path,
    synth_dataset_dir: Path,
    parent_checkpoint: Path,
    arm: Literal["arm-a", "arm-b"] = "arm-a",
    held_out_fold: int = 0,
    real_fraction: float = 1.0,
    include_gated_silver: bool = False,
    w8_0_eval_dir: Path | None = None,
    max_steps: int = 120,
    grad_accum: int = 8,
    lr: float = 1.5e-5,
    seed: int = 42,
    formal: bool = True,
    tiny_fixture: bool = False,
    python_override: Path | None = None,
    namespace_prefix: Sequence[str] = ("unshare", "-rn", "--"),
) -> dict[str, object]:
    """Train one W8 flywheel fold or full-TRAIN_DEV production checkpoint."""
    downloads = downloads_dir.absolute()
    run = run_dir.absolute()
    runs = check_w6_runs_root(downloads, run.parent)
    if not run.name.startswith("w8-") or run.exists():
        msg = f"invalid or existing W8 run_dir: {run.name}"
        raise StopConditionError(msg)
    if held_out_fold not in {-1, 0, 1, 2, 3}:
        msg = f"held_out_fold must be -1 or 0..3: {held_out_fold}"
        raise StopConditionError(msg)
    if not 0.0 <= real_fraction <= 1.0:
        msg = f"real_fraction must be in [0.0, 1.0]: {real_fraction}"
        raise StopConditionError(msg)
    check_outside_repository(
        downloads, run, traindev_root, synth_dataset_dir, parent_checkpoint
    )
    src = source_state(run_git)
    if formal and not tiny_fixture and src["dirty"]:
        msg = "formal W8 flywheel training requires a clean git tree"
        raise StopConditionError(msg)
    if not tiny_fixture:
        verify_frozen_w6_crops_50k(synth_dataset_dir)
        verify_w8_gpu_venv_ready(downloads)
    parent_sha_map = _checkpoint_files_sha256(parent_checkpoint.absolute())
    gpu_py = (
        python_override
        if python_override is not None
        else venv_python_path(downloads / "w8-gpu-venv")
    )

    frac_pct = round(real_fraction * 100)
    purpose = f"flywheel_{arm}_fold{held_out_fold}_frac{frac_pct}" + (
        "_silver" if include_gated_silver else ""
    )
    with active_worker_lease_lock(downloads) as worker_lock_fd:
        res_id, _ = reserve_w8_run(
            downloads,
            runs,
            kind="train_gpu_w8",
            run_id=run.name,
            git_commit=str(src["commit"]),
            clean_tree=not bool(src["dirty"]),
            command=f"train-w8-flywheel:{purpose}",
            purpose=purpose,
        )
        status: Literal["completed", "failed", "aborted"] = "failed"
        worker_unreaped = False
        scratch = run / "scratch"
        write_budget = W7WriteBudget(
            allowance_bytes=W8_RUN_SCRATCH_HEADROOM_BYTES
        )
        try:
            run.mkdir(parents=True, exist_ok=False)
            real_rows: list[dict[str, object]] = []
            silver_stats = {"checked_slices": 0, "admitted_slices": 0}
            train_folds = [f for f in range(4) if f != held_out_fold]
            if real_fraction > 0.0 or include_gated_silver:
                td_root = open_verified_traindev_root(traindev_root)
                rows_by_fold = _build_real_train_rows_budgeted(
                    td_root,
                    allowed_folds=set(train_folds),
                    crops_out_dir=scratch / "real_data",
                    write_budget=write_budget,
                    run_root=run,
                )
                full_pool = [r for f in train_folds for r in rows_by_fold[f]]
                if real_fraction >= 1.0:
                    real_rows = full_pool
                elif real_fraction > 0.0:
                    rng = random.Random(seed + max(0, held_out_fold) * 97)  # noqa: S311
                    by_gid: dict[str, list[dict[str, object]]] = {}
                    for r in full_pool:
                        by_gid.setdefault(str(r["variant_id"]), []).append(r)
                    gids_order = sorted(by_gid)
                    rng.shuffle(gids_order)
                    target_n = max(1, round(len(full_pool) * real_fraction))
                    picked: list[dict[str, object]] = []
                    for g in gids_order:
                        if len(picked) >= target_n:
                            break
                        picked.extend(by_gid[g])
                    real_rows = picked[:target_n]

                if include_gated_silver:
                    if w8_0_eval_dir is None:
                        msg = "include_gated_silver requires --w8-0-eval-dir"
                        raise StopConditionError(msg)
                    allowed_gids = {
                        gid
                        for f in train_folds
                        for gid in TRAINDEV_FOLDS_4[f].piece_ids
                    }
                    s_rows, silver_stats = _extract_gated_silver_rows(
                        td_root,
                        allowed_gids,
                        w8_0_eval_dir,
                        crops_out_dir=scratch / "real_data",
                        write_budget=write_budget,
                        run_root=run,
                    )
                    real_rows = [*real_rows, *s_rows]

            real_json = scratch / "real_rows.json"
            write_budget.write_text_atomic(
                real_json, json.dumps(real_rows, indent=2) + "\n", run
            )
            lock_a = resolve_model_weight_lock("Qwen/Qwen3.5-2B")
            w_dir_a = downloads / "w6-model-weights" / lock_a.slug
            staged_ckpt = scratch / "staged_checkpoints"
            final_ckpt = run / "checkpoints"
            out_json = scratch / "train_out.json"
            summary = _run_w8_bounded_worker(
                gpu_py,
                {
                    "mode": "train-flywheel",
                    "arm": arm,
                    "arm_a_family": _REPO_TO_ARM_A_FAMILY[lock_a.repo_id],
                    "weights_dir": str(w_dir_a) if w_dir_a.is_dir() else None,
                    "checkpoint_dir": str(parent_checkpoint.absolute()),
                    "lora": True,
                    "require_w8_cuda_kernels": not tiny_fixture,
                    "synth_dataset_dir": str(synth_dataset_dir.absolute()),
                    "real_crops_root": str(scratch / "real_data"),
                    "real_rows_json": str(real_json),
                    "output_dir": str(staged_ckpt),
                    "output_json": str(out_json),
                    "max_steps": max_steps,
                    "grad_accum": grad_accum,
                    "lr": lr,
                    "seed": seed,
                    "tiny_fixture": tiny_fixture,
                },
                scratch=scratch / "work",
                run_root=run,
                write_budget=write_budget,
                timeout_seconds=float(W8_TRAIN_TIMEOUT_SECONDS),
                worker_lock_fd=worker_lock_fd,
                namespace_prefix=namespace_prefix,
            )
            _charge_and_promote_staged_dir(
                staged_ckpt,
                final_ckpt,
                write_budget,
                worker_cumulative_bytes=int(
                    summary.get("total_worker_written_bytes", 0)
                ),
            )
            best_files_sha = _checkpoint_files_sha256(final_ckpt / "best")
            summary["held_out_fold"] = held_out_fold
            summary["real_fraction"] = real_fraction
            summary["include_gated_silver"] = include_gated_silver
            summary["gated_silver_stats"] = silver_stats
            summary["parent_checkpoint_files_sha256"] = parent_sha_map
            summary["best_checkpoint_files_sha256"] = best_files_sha
            write_budget.write_text_atomic(
                run / "flywheel-summary.json",
                scrub_paths(json.dumps(summary, indent=2, sort_keys=True))
                + "\n",
                run,
            )
            status = "completed"
        except WorkerUnreapedError:
            worker_unreaped = True
            raise
        else:
            return summary
        finally:
            if not worker_unreaped:
                shutil.rmtree(scratch, ignore_errors=True)
                settle_w8_run(
                    downloads,
                    reservation_id=res_id,
                    status=status,
                    runs_parent=runs,
                )


def run_w8_grpo_train(  # noqa: C901, PLR0912, PLR0913, PLR0915
    downloads_dir: Path,
    run_dir: Path,
    *,
    synth_dataset_dir: Path,
    parent_checkpoint: Path,
    probe_prompts: int = 200,
    group_size: int = 4,
    temperature: float = 0.8,
    min_variance_fraction: float = 0.10,
    max_rl_steps: int = 60,
    beta_kl: float = 0.01,
    lr: float = 5e-6,
    seed: int = 42,
    formal: bool = True,
    tiny_fixture: bool = False,
    python_override: Path | None = None,
    namespace_prefix: Sequence[str] = ("unshare", "-rn", "--"),
) -> dict[str, object]:
    """Run 200-prompt GRPO probe and gated token-normalized DAPO/GRPO."""
    downloads = downloads_dir.absolute()
    run = run_dir.absolute()
    runs = check_w6_runs_root(downloads, run.parent)
    if not run.name.startswith("w8-") or run.exists():
        msg = f"invalid or existing W8 run_dir: {run.name}"
        raise StopConditionError(msg)
    if max_rl_steps < 1 or max_rl_steps > 200:  # noqa: PLR2004
        msg = f"W8 GRPO max_rl_steps must be in 1..200, got {max_rl_steps}"
        raise StopConditionError(msg)
    if min_variance_fraction < 0.10 - 1e-12:
        msg = f"W8 GRPO min_variance_fraction < 0.10: {min_variance_fraction}"
        raise StopConditionError(msg)
    if (
        formal
        and not tiny_fixture
        and (
            probe_prompts < 200  # noqa: PLR2004
            or group_size != 4  # noqa: PLR2004
            or not math.isclose(temperature, 0.8, rel_tol=0.0, abs_tol=1e-9)
            or not math.isclose(beta_kl, 0.01, rel_tol=0.0, abs_tol=1e-9)
        )
    ):
        msg = "formal W8 GRPO requires probe>=200, G=4, temp=0.8, beta_kl=0.01"
        raise StopConditionError(msg)

    check_outside_repository(
        downloads, run, synth_dataset_dir, parent_checkpoint
    )
    src = source_state(run_git)
    if formal and not tiny_fixture and src["dirty"]:
        msg = "formal W8 GRPO run requires a clean git tree"
        raise StopConditionError(msg)
    if not tiny_fixture:
        verify_frozen_w6_crops_50k(synth_dataset_dir)
        verify_w8_gpu_venv_ready(downloads)
    parent_sha_map = _checkpoint_files_sha256(parent_checkpoint.absolute())
    gpu_py = (
        python_override
        if python_override is not None
        else venv_python_path(downloads / "w8-gpu-venv")
    )

    with active_worker_lease_lock(downloads) as worker_lock_fd:
        res_id, _ = reserve_w8_run(
            downloads,
            runs,
            kind="train_gpu_w8",
            run_id=run.name,
            git_commit=str(src["commit"]),
            clean_tree=not bool(src["dirty"]),
            command="train-w8-grpo",
            purpose="grpo_variance_probe_and_dapo_train",
        )
        status: Literal["completed", "failed", "aborted"] = "failed"
        worker_unreaped = False
        scratch = run / "scratch"
        write_budget = W7WriteBudget(
            allowance_bytes=W8_RUN_SCRATCH_HEADROOM_BYTES
        )
        try:
            run.mkdir(parents=True, exist_ok=False)
            lock_a = resolve_model_weight_lock("Qwen/Qwen3.5-2B")
            w_dir_a = downloads / "w6-model-weights" / lock_a.slug
            staged_ckpt = scratch / "staged_checkpoints"
            final_ckpt = run / "checkpoints"
            out_json = scratch / "grpo_out.json"
            req_r, req_w = os.pipe()
            resp_r, resp_w = os.pipe()

            def _serve_rewards() -> None:
                with (
                    os.fdopen(req_r, "r", encoding="utf-8") as r_in,
                    os.fdopen(
                        resp_w, "w", encoding="utf-8", buffering=1
                    ) as w_out,
                ):
                    for line in r_in:
                        if not line:
                            break
                        q = json.loads(line)
                        ps = tuple(int(x) for x in q["expected_page_system"])
                        rep = compute_verifiable_system_reward(
                            str(q["cand_text"]),
                            str(q["target_text"]),
                            expected_page_system=(ps[0], ps[1]),
                            clean_eos=bool(q["clean_eos"]),
                        )
                        w_out.write(
                            json.dumps(rep, separators=(",", ":")) + "\n"
                        )
                        w_out.flush()

            srv_thread = threading.Thread(target=_serve_rewards, daemon=True)
            srv_thread.start()
            try:
                summary = _run_w8_bounded_worker(
                    gpu_py,
                    {
                        "mode": "grpo-probe-and-train",
                        "arm_a_family": _REPO_TO_ARM_A_FAMILY[lock_a.repo_id],
                        "weights_dir": (
                            str(w_dir_a) if w_dir_a.is_dir() else None
                        ),
                        "checkpoint_dir": str(parent_checkpoint.absolute()),
                        "lora": True,
                        "require_w8_cuda_kernels": not tiny_fixture,
                        "synth_dataset_dir": str(synth_dataset_dir.absolute()),
                        "output_dir": str(staged_ckpt),
                        "output_json": str(out_json),
                        "probe_prompts": probe_prompts,
                        "group_size": group_size,
                        "temperature": temperature,
                        "min_variance_fraction": min_variance_fraction,
                        "max_rl_steps": max_rl_steps,
                        "beta_kl": beta_kl,
                        "lr": lr,
                        "seed": seed,
                        "max_measure_tokens": W8_MAX_MEASURE_TOKENS,
                        "max_system_tokens": W8_MAX_SYSTEM_TOKENS,
                        "reward_req_fd": req_w,
                        "reward_resp_fd": resp_r,
                        "tiny_fixture": tiny_fixture,
                    },
                    scratch=scratch / "work",
                    run_root=run,
                    write_budget=write_budget,
                    timeout_seconds=float(W8_TRAIN_TIMEOUT_SECONDS),
                    worker_lock_fd=worker_lock_fd,
                    extra_pass_fds=(req_w, resp_r),
                    namespace_prefix=namespace_prefix,
                )
            finally:
                for fd_c in (req_w, resp_r):
                    with contextlib.suppress(OSError):
                        os.close(fd_c)
                srv_thread.join(timeout=5.0)
            _charge_and_promote_staged_dir(
                staged_ckpt,
                final_ckpt,
                write_budget,
                worker_cumulative_bytes=int(
                    summary.get("total_worker_written_bytes", 0)
                ),
            )
            summary["parent_checkpoint_files_sha256"] = parent_sha_map
            if (final_ckpt / "best").is_dir():
                summary["best_checkpoint_files_sha256"] = (
                    _checkpoint_files_sha256(final_ckpt / "best")
                )
            write_budget.write_text_atomic(
                run / "grpo-summary.json",
                scrub_paths(json.dumps(summary, indent=2, sort_keys=True))
                + "\n",
                run,
            )
            status = "completed"
        except WorkerUnreapedError:
            worker_unreaped = True
            raise
        else:
            return summary
        finally:
            if not worker_unreaped:
                shutil.rmtree(scratch, ignore_errors=True)
                settle_w8_run(
                    downloads,
                    reservation_id=res_id,
                    status=status,
                    runs_parent=runs,
                )


_MIN_GPU_WORKER_VRAM_GIB: Final = 6.0
_MIN_SHARD_QUOTA_BYTES: Final = 65536


def _free_cuda_vram_gib(gpu_py: Path) -> float | None:
    try:
        res = subprocess.run(  # noqa: S603
            [
                str(gpu_py),
                "-c",
                "import torch; f, _ = torch.cuda.mem_get_info(0); print(f)",
            ],
            env=os.environ | W6_OFFLINE_ENV,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except OSError, subprocess.TimeoutExpired:
        return None
    if res.returncode != 0 or not res.stdout.strip():
        return None
    last = res.stdout.strip().splitlines()[-1].strip()
    try:
        return float(last) / (1024.0**3)
    except ValueError:
        return None


def _optimal_gpu_infer_workers(  # noqa: C901
    gpu_py: Path,
    *,
    tiny_fixture: bool,
    max_shards: int,
    require_gpu: bool = False,
) -> int:
    if tiny_fixture:
        return 1
    free_vram = _free_cuda_vram_gib(gpu_py)
    if free_vram is None:
        if require_gpu:
            msg = "cannot verify visible CUDA device VRAM before W8 inference"
            raise StopConditionError(msg)
        by_vram = 1
    elif free_vram < _MIN_GPU_WORKER_VRAM_GIB:
        if require_gpu:
            msg = f"insufficient free CUDA VRAM ({free_vram:.2f} GiB < 6.0 GiB)"
            raise StopConditionError(msg)
        by_vram = 1
    else:
        by_vram = max(1, math.floor(free_vram / _MIN_GPU_WORKER_VRAM_GIB))
    if max_shards <= 1:
        return 1
    avail_gib = 8.0
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        for ln in meminfo.read_text(encoding="utf-8").splitlines():
            if ln.startswith("MemAvailable:"):
                parts = ln.split()
                if len(parts) >= 2 and parts[1].isdigit():  # noqa: PLR2004
                    avail_gib = int(parts[1]) / (1024.0 * 1024.0)
                break
    by_ram = max(1, math.floor((avail_gib - 2.0) / 2.5))
    return min(4, max_shards, by_ram, by_vram)


_SHARD_STAGGER_SECONDS = 2.5


def _decode_arm_across_folds(  # noqa: C901, PLR0912, PLR0913, PLR0915
    *,
    arm: Literal["arm-a", "arm-b"],
    fold_checkpoints: Mapping[int, Path],
    worker_pieces: Sequence[Mapping[str, object]],
    gpu_py: Path,
    downloads: Path,
    scratch: Path,
    run_root: Path,
    write_budget: W7WriteBudget,
    worker_lock_fd: int,
    max_measure_tokens: int,
    max_system_tokens: int,
    num_beams: int,
    salvage_measures: bool = False,
    tiny_fixture: bool,
    namespace_prefix: Sequence[str],
) -> dict[str, list[SystemDecodeResult]]:
    if not worker_pieces:
        return {}
    unique_ckpts = {p.resolve() for p in fold_checkpoints.values()}
    lock_a = resolve_model_weight_lock("Qwen/Qwen3.5-2B")
    w_dir_a = downloads / "w6-model-weights" / lock_a.slug
    results: dict[str, list[SystemDecodeResult]] = {}

    shards: list[tuple[str, Path, list[Mapping[str, object]]]] = []
    if len(unique_ckpts) == 1:
        ckpt = next(iter(fold_checkpoints.values()))
        n_sh = _optimal_gpu_infer_workers(
            gpu_py,
            tiny_fixture=tiny_fixture,
            max_shards=min(4, len(worker_pieces)),
            require_gpu=not tiny_fixture,
        )
        if n_sh <= 1:
            shards.append((f"{arm}_single", ckpt, list(worker_pieces)))
        else:
            buckets: list[list[Mapping[str, object]]] = [
                [] for _ in range(n_sh)
            ]
            loads = [0] * n_sh
            ordered_p = sorted(
                worker_pieces,
                key=lambda p: (
                    -len(cast("list[Any]", p["crops"])),
                    str(p["gold_id"]),
                ),
            )
            for p_item in ordered_p:
                b_i = min(range(n_sh), key=lambda k: loads[k])
                buckets[b_i].append(p_item)
                loads[b_i] += max(1, len(cast("list[Any]", p_item["crops"])))
            for s_i, b_pieces in enumerate(buckets):
                if b_pieces:
                    b_sorted = sorted(b_pieces, key=lambda p: str(p["gold_id"]))
                    shards.append((f"{arm}_shard{s_i}", ckpt, b_sorted))
    else:
        for f in range(4):
            f_gids = set(TRAINDEV_FOLDS_4[f].piece_ids)
            sub_p = [p for p in worker_pieces if str(p["gold_id"]) in f_gids]
            if sub_p:
                shards.append((f"{arm}_fold{f}", fold_checkpoints[f], sub_p))

    n_workers = _optimal_gpu_infer_workers(
        gpu_py,
        tiny_fixture=tiny_fixture,
        max_shards=len(shards),
        require_gpu=not tiny_fixture,
    )
    rem_pool = write_budget.remaining_bytes - _MIN_SHARD_QUOTA_BYTES
    if rem_pool < len(shards) * _MIN_SHARD_QUOTA_BYTES:
        msg = "insufficient remaining write allowance for worker shards"
        raise StopConditionError(msg)
    per_shard_cap = rem_pool // len(shards)
    write_budget.charge(per_shard_cap * len(shards))
    cancel_ev = CancelToken()
    settled_shards: set[int] = set()
    settled_lock = threading.Lock()

    def _exec_shard(
        s_idx: int,
        label: str,
        ckpt_p: Path,
        sub_pieces: list[Mapping[str, object]],
    ) -> dict[str, list[SystemDecodeResult]]:
        if cancel_ev.is_set():
            msg = "worker shard cancelled before launch"
            raise StopConditionError(msg)
        if n_workers > 1 and not tiny_fixture and s_idx > 0:
            delay_s = min(s_idx, n_workers - 1) * _SHARD_STAGGER_SECONDS
            if cancel_ev.wait(timeout=delay_s):
                msg = "worker shard cancelled during staggered startup"
                raise StopConditionError(msg)
        units = max(
            1,
            sum(max(1, len(cast("list[Any]", p["crops"]))) for p in sub_pieces),
        )
        out_p = scratch / f"{label}_preds.json"
        cfg: dict[str, object] = {
            "task": "infer_recognizer",
            "arm": arm,
            "checkpoint_dir": str(ckpt_p.absolute()),
            "zero_shot_e0": False,
            "resume_after_gap": True,
            "salvage_measures": salvage_measures,
            "heartbeat_per_system": True,
            "require_w8_cuda_kernels": not tiny_fixture,
            "max_new_tokens": max_system_tokens,
            "max_measure_tokens": max_measure_tokens,
            "max_system_tokens": max_system_tokens,
            "num_beams": num_beams,
            "pieces": sub_pieces,
            "output_json": str(out_p),
            "tiny_fixture": tiny_fixture,
        }
        if arm == "arm-a":
            cfg["arm_a_family"] = _REPO_TO_ARM_A_FAMILY[lock_a.repo_id]
            cfg["weights_dir"] = str(w_dir_a) if w_dir_a.is_dir() else None
            cfg["lora"] = True
        with settled_lock:
            settled_shards.add(s_idx)
        _run_w7_worker_budgeted(
            gpu_py,
            cfg,
            scratch=scratch / f"{label}_work",
            run_root=run_root,
            write_budget=write_budget,
            unit_count=units,
            worker_lock_fd=worker_lock_fd,
            namespace_prefix=namespace_prefix,
            pre_reserved_quota_bytes=per_shard_cap,
            cancel_event=cancel_ev,
        )
        dec = json.loads(out_p.read_text(encoding="utf-8"))["pieces"]
        return {
            str(p["gold_id"]): _reconstruct_w7_system_results(
                dec[str(p["gold_id"])]["systems"]
            )
            for p in sub_pieces
        }

    first_unreaped: WorkerUnreapedError | None = None
    try:
        if n_workers <= 1 or len(shards) <= 1:
            for s_idx, (lbl, ck, sp) in enumerate(shards):
                results.update(_exec_shard(s_idx, lbl, ck, sp))
            return results

        pool = concurrent.futures.ThreadPoolExecutor(max_workers=n_workers)
        futs: list[
            concurrent.futures.Future[dict[str, list[SystemDecodeResult]]]
        ] = []
        with trap_sigterm_for_cleanup(cancel_ev):
            try:
                for s_idx, (lbl, ck, sp) in enumerate(shards):
                    futs.append(pool.submit(_exec_shard, s_idx, lbl, ck, sp))
                pending_futs = set(futs)
                while pending_futs:
                    if cancel_ev.is_set():
                        cancel_ev.set()
                        for f_rem in futs:
                            f_rem.cancel()
                    done_futs, pending_futs = concurrent.futures.wait(
                        pending_futs,
                        timeout=0.25,
                        return_when=concurrent.futures.FIRST_EXCEPTION,
                    )
                    for d_fut in done_futs:
                        if not d_fut.cancelled():
                            results.update(d_fut.result())
            except StopConditionError:
                cancel_ev.set()
                for f_rem in futs:
                    f_rem.cancel()
                if cancel_ev.signal_received:
                    msg = "parallel decode shards terminated by SIGTERM"
                    raise StopConditionError(msg) from None
                raise
            except BaseException:
                cancel_ev.set()
                for f_rem in futs:
                    f_rem.cancel()
                raise
            finally:
                cancel_ev.set()
                pool.shutdown(wait=True, cancel_futures=True)
                for f_done in futs:
                    if not f_done.cancelled() and f_done.done():
                        exc_f = f_done.exception()
                        if (
                            isinstance(exc_f, WorkerUnreapedError)
                            and first_unreaped is None
                        ):
                            first_unreaped = exc_f
    finally:
        with settled_lock:
            done_ids = set(settled_shards)
        for s_i in range(len(shards)):
            if s_i not in done_ids:
                write_budget.release_unused_reservation(per_shard_cap, 0)
        if first_unreaped is not None:
            raise first_unreaped
    if cancel_ev.signal_received:
        msg = "parallel decode shards terminated by SIGTERM"
        raise StopConditionError(msg)
    return results


def _parent_raw_predictions_has_armb(
    raw_path: Path, expected_sha256: str
) -> bool:
    """Verify SHA-256 and JSON object type, and check armb_resumed."""
    if not raw_path.is_file():
        msg = "parent_eval_dir missing raw-system-predictions.json"
        raise StopConditionError(msg)
    raw_bytes = raw_path.read_bytes()
    if hashlib.sha256(raw_bytes).hexdigest() != expected_sha256:
        msg = "parent raw-system-predictions.json SHA-256 mismatch"
        raise StopConditionError(msg)
    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except UnicodeDecodeError, json.JSONDecodeError:
        msg = "parent raw-system-predictions.json is not valid UTF-8 JSON"
        raise StopConditionError(msg) from None
    if not isinstance(parsed, dict):
        msg = "parent raw-system-predictions.json must be a JSON object"
        raise StopConditionError(msg)
    return "armb_resumed" in parsed


def _verify_eval_lineage(  # noqa: C901, PLR0912, PLR0913, PLR0915
    *,
    purpose: str,
    eval_ckpt_shas: Mapping[str, dict[str, str]],
    armb_eval_sha: dict[str, str] | None,
    parent_eval_dir: Path | None,
    train_run_dirs: Sequence[Path] | None,
    salvage_measures: bool = False,
    max_measure_tokens: int = W8_MAX_MEASURE_TOKENS,
    max_system_tokens: int = W8_MAX_SYSTEM_TOKENS,
    num_beams: int = 3,
    parent_ev_snapshot: Mapping[str, Any] | None = None,
    adapted_cal_sha256: str | None = None,
) -> tuple[dict[str, object] | None, bool]:
    """Verify lineage and return (source_train_recipe, derived_synth_only)."""
    if purpose == "w8_0_zero_retrain":
        if salvage_measures or parent_eval_dir is not None:
            msg = (
                "w8_0_zero_retrain cannot enable --salvage-measures or "
                "--parent-eval-dir"
            )
            raise StopConditionError(msg)
        if (
            any(
                sh != PINNED_W6_ARMA_50K_FILES_SHA256
                for sh in eval_ckpt_shas.values()
            )
            or armb_eval_sha != PINNED_W6_ARMB_50K_FILES_SHA256
        ):
            msg = "w8_0_zero_retrain must evaluate pinned W6 Arm A & Arm B 50k"
            raise StopConditionError(msg)
        return None, True
    if parent_eval_dir is None or (not train_run_dirs and not salvage_measures):
        msg = "non-W8-0 eval requires --parent-eval-dir and --train-run-dirs"
        raise StopConditionError(msg)

    if parent_ev_snapshot is not None:
        parent_ev: Mapping[str, Any] = parent_ev_snapshot
    else:
        p_ev_p = parent_eval_dir / "report" / "w8-traindev-eval.json"
        if not p_ev_p.is_file():
            msg = "parent_eval_dir missing report/w8-traindev-eval.json"
            raise StopConditionError(msg)
        parent_ev = json.loads(p_ev_p.read_text(encoding="utf-8"))
    parent_shas = cast(
        "dict[str, dict[str, str]]",
        parent_ev["evaluated_arma_checkpoints_sha256"],
    )
    expected_fold_keys = {"0", "1", "2", "3"}
    if set(parent_shas.keys()) != expected_fold_keys:
        msg = "parent_eval_dir missing complete 0..3 fold checkpoint SHA-256s"
        raise StopConditionError(msg)
    parent_mono_l1 = _strict_report_bool(
        parent_ev, "monotonic_l1_primary_routing"
    )
    parent_raw_sha_all = parent_ev.get("raw_system_predictions_sha256")
    parent_raw_p_all = parent_eval_dir / "logs" / "raw-system-predictions.json"
    if salvage_measures:
        parent_armb_sha = parent_ev.get("evaluated_armb_checkpoint_sha256")
        parent_reverified = (
            parent_ev.get("lineage_verified") is not False
            and bool(train_run_dirs)
            and isinstance(parent_raw_sha_all, str)
            and parent_raw_p_all.is_file()
            and sha256_file(parent_raw_p_all) == parent_raw_sha_all
        )
        if (
            bool(parent_ev.get("salvage_measures", False))
            or (
                parent_ev.get("lineage_verified") is not True
                and not parent_reverified
            )
            or not armb_eval_sha
            or not isinstance(parent_armb_sha, dict)
            or not parent_armb_sha
            or any(
                parent_shas[str(f)] != eval_ckpt_shas[str(f)] for f in range(4)
            )
            or parent_armb_sha != armb_eval_sha
            or parent_ev.get("max_measure_tokens") != max_measure_tokens
            or parent_ev.get("max_system_tokens") != max_system_tokens
            or parent_ev.get("num_beams") != num_beams
        ):
            msg = (
                "--salvage-measures requires a 1:1 matched unsalvaged "
                "--parent-eval-dir with verified lineage, non-empty Arm A & "
                "Arm B checkpoints, and identical decode caps"
            )
            raise StopConditionError(msg)
    if not salvage_measures and parent_ev.get("lineage_verified") is False:
        msg = "parent_eval_dir explicitly marked lineage_verified=False"
        raise StopConditionError(msg)
    if not parent_mono_l1:
        if (
            bool(parent_ev.get("salvage_measures", False))
            or parent_ev.get("lineage_verified") is not True
            or not isinstance(parent_raw_sha_all, str)
            or not isinstance(parent_ev.get("arma_blind_crops_sha256"), str)
            or not parent_ev.get("arma_blind_crops_sha256")
            or (
                parent_ev.get("is_synthetic_only") is not True
                and (
                    not isinstance(
                        parent_ev.get("arma_oof_calibrators_sha256"), str
                    )
                    or not parent_ev.get("arma_oof_calibrators_sha256")
                    or adapted_cal_sha256
                    != parent_ev.get("arma_oof_calibrators_sha256")
                )
            )
        ):
            msg = (
                "parent_eval_dir requires matching ranking revision "
                "(monotonic_l1_primary_routing=True) or verified unsalvaged "
                "raw-system-predictions.json and per-arm crop digests"
            )
            raise StopConditionError(msg)
        parent_has_raw_b = _parent_raw_predictions_has_armb(
            parent_raw_p_all, parent_raw_sha_all
        )
        if (
            parent_has_raw_b
            or bool(parent_ev.get("evaluated_armb_checkpoint_sha256"))
        ) and (
            not isinstance(parent_ev.get("armb_blind_crops_sha256"), str)
            or not parent_ev.get("armb_blind_crops_sha256")
        ):
            msg = (
                "parent_eval_dir requires matching ranking revision "
                "(monotonic_l1_primary_routing=True) or verified unsalvaged "
                "raw-system-predictions.json and per-arm crop digests"
            )
            raise StopConditionError(msg)
    if salvage_measures and not train_run_dirs:
        return (
            cast(
                "dict[str, object] | None",
                parent_ev.get("source_train_recipe"),
            ),
            bool(parent_ev.get("is_synthetic_only", False)),
        )

    parent_is_synth = parent_ev.get("is_synthetic_only") is True
    assert train_run_dirs is not None  # noqa: S101
    if len(train_run_dirs) == 1:
        grpo_p = train_run_dirs[0] / "grpo-summary.json"
        fw_p = train_run_dirs[0] / "flywheel-summary.json"
        if grpo_p.is_file():
            tsum = json.loads(grpo_p.read_text(encoding="utf-8"))
            mode = "grpo"
            is_zero_real = True
        elif fw_p.is_file():
            tsum = json.loads(fw_p.read_text(encoding="utf-8"))
            mode = "flywheel_single"
            is_zero_real = float(
                tsum.get("real_fraction", 1.0)
            ) == 0.0 and not bool(tsum.get("include_gated_silver"))
        else:
            msg = f"missing training summary in {train_run_dirs[0].name}"
            raise StopConditionError(msg)
        if not is_zero_real or not parent_is_synth:
            msg = "single-run TRAIN_DEV eval requires synthetic-only ancestry"
            raise StopConditionError(msg)
        best_sha = tsum.get("best_checkpoint_files_sha256")
        p_sha = tsum.get("parent_checkpoint_files_sha256")
        if any(sh != best_sha for sh in eval_ckpt_shas.values()):
            msg = "evaluated checkpoint SHA-256 mismatch vs training summary"
            raise StopConditionError(msg)
        if not salvage_measures and any(
            parent_shas[k] != p_sha for k in expected_fold_keys
        ):
            msg = "single-run parent SHA-256 must match all 4 parent_eval folds"
            raise StopConditionError(msg)
        return (
            {
                "mode": mode,
                "parent_checkpoint_files_sha256": p_sha,
            },
            True,
        )

    if len(train_run_dirs) != 4:  # noqa: PLR2004
        msg = "--train-run-dirs must provide 1 (single) or 4 (fold) directories"
        raise StopConditionError(msg)
    recipes: set[tuple[float, bool, float, int, int, str]] = set()
    for f in range(4):
        fw_p = train_run_dirs[f] / "flywheel-summary.json"
        fw = json.loads(fw_p.read_text(encoding="utf-8"))
        if (
            fw.get("held_out_fold") != f
            or fw.get("best_checkpoint_files_sha256") != eval_ckpt_shas[str(f)]
            or (
                not salvage_measures
                and fw.get("parent_checkpoint_files_sha256")
                != parent_shas[str(f)]
            )
        ):
            msg = f"fold {f} training summary lineage mismatch"
            raise StopConditionError(msg)
        recipes.add(
            (
                float(fw["real_fraction"]),
                bool(fw["include_gated_silver"]),
                round(float(fw["lr"]), 12),
                int(fw["grad_accum"]),
                int(fw["steps"]),
                json.dumps(
                    fw["parent_checkpoint_files_sha256"], sort_keys=True
                ),
            )
        )
    if len(recipes) != 1:
        msg = "4-fold flywheel summaries do not share one consistent recipe"
        raise StopConditionError(msg)
    frac, silver, r_lr, r_ga, r_steps, p_sha_json = next(iter(recipes))
    if frac <= 0.0 and not silver:
        msg = "0% synthetic control must use single-run --train-run-dirs"
        raise StopConditionError(msg)
    return (
        {
            "mode": "flywheel_4fold",
            "real_fraction": frac,
            "include_gated_silver": silver,
            "lr": r_lr,
            "grad_accum": r_ga,
            "steps": r_steps,
            "parent_checkpoint_files_sha256": json.loads(p_sha_json),
        },
        False,
    )


def _fit_own_fold_excluded_calibrators(
    *,
    td_root: VerifiedTrainDevRoot,
    manifest_pieces: Sequence[Mapping[str, Any]],
    blind_by_gid: Mapping[
        str, Mapping[int, list[tuple[int, tuple[float, float, float, float]]]]
    ],
    assemblies: Mapping[str, SystemCropAssemblyResult],
) -> dict[int, Calibrator]:
    """Fit fold f calibrator on other folds using clipped-conf logits."""
    l2_set = frozenset(stats.LAYER2_CATEGORIES)
    pm_by_g = {str(p["gold_id"]): p for p in manifest_pieces}
    out: dict[int, Calibrator] = {}
    for excluded_f in range(4):
        fit_preds: list[CalibrationPrediction] = []
        for other_f in range(4):
            if other_f == excluded_f:
                continue
            for gid in sorted(TRAINDEV_FOLDS_4[other_f].piece_ids):
                pm = pm_by_g[gid]
                asm = assemblies[gid]
                boxes_g = {
                    pg: [(sl, (b[0], b[1], b[2], b[3], 2)) for sl, b in plist]
                    for pg, plist in blind_by_gid.get(gid, {}).items()
                }
                oracle_pgs = _oracle_partition(pm, set(boxes_g.keys()))
                allowed, forbidden, _ = partition_oracle_systems(
                    boxes_g, oracle_pgs, asm
                )
                acc_xml = td_root.read_verified_leaf_bytes(
                    f"gold/{gid}/accepted.musicxml"
                ).decode("utf-8")
                c_sc = score_prediction(
                    asm.xml_text,
                    acc_xml,
                    forbidden_ref_ordinals=forbidden,
                    allowed_ref_ordinals_by_cand=allowed,
                )
                m_masks: dict[int, set[str]] = {
                    m: set() for m in range(1, int(pm["measure_count"]) + 1)
                }
                for ent in pm.get("open_reading_masks", []):
                    m_masks[int(ent["measure_ordinal"])].update(
                        str(c) for c in ent["categories"]
                    )
                for ms in c_sc.measures:
                    m_o = ms.measure_ordinal
                    c_o = ms.aligned_cand_ordinal
                    if (
                        c_sc.parse_valid
                        and c_o is not None
                        and 1 <= c_o <= len(asm.pred_measure_raw_conf)
                    ):
                        rc = float(asm.pred_measure_raw_conf[c_o - 1])
                    else:
                        rc = 0.0
                    clipped = max(1e-6, min(1.0 - 1e-6, rc))
                    sc_lg = math.log(clipped / (1.0 - clipped))
                    unm = l2_set - m_masks[m_o]
                    err = bool(
                        m_o in forbidden or (set(ms.layer2_counts.keys()) & unm)
                    )
                    fit_preds.append(
                        CalibrationPrediction(
                            score=sc_lg, has_error=err, supervised=bool(unm)
                        )
                    )
        out[excluded_f] = _fit_score_map(fit_preds, "platt")
    return out


def run_w8_traindev_eval(  # noqa: C901, PLR0912, PLR0913, PLR0915
    downloads_dir: Path,
    run_dir: Path,
    *,
    traindev_root: Path,
    arma_checkpoint: Path | None = None,
    arma_fold_checkpoints: Sequence[Path] | None = None,
    reuse_arma_eval_dir: Path | None = None,
    armb_checkpoint: Path | None = None,
    reuse_armb_eval_dir: Path | None = None,
    arma_oof_calibrators_json: Path | None = None,
    parent_eval_dir: Path | None = None,
    train_run_dirs: Sequence[Path] | None = None,
    is_synthetic_only: bool | None = None,
    max_measure_tokens: int = W8_MAX_MEASURE_TOKENS,
    max_system_tokens: int = W8_MAX_SYSTEM_TOKENS,
    num_beams: int = 3,
    salvage_measures: bool = False,
    purpose: str = "w8_traindev_eval",
    formal: bool = True,
    tiny_fixture: bool = False,
    python_override: Path | None = None,
    namespace_prefix: Sequence[str] = ("unshare", "-rn", "--"),
) -> dict[str, object]:
    """Evaluate single or 4-fold W8 checkpoints on TRAIN_DEV."""
    downloads = downloads_dir.absolute()
    run = run_dir.absolute()
    runs = check_w6_runs_root(downloads, run.parent)
    if not run.name.startswith("w8-") or run.exists():
        msg = f"invalid or existing W8 run_dir: {run.name}"
        raise StopConditionError(msg)
    if purpose == "w8_0_zero_retrain" and parent_eval_dir is not None:
        msg = "w8_0_zero_retrain cannot accept --parent-eval-dir"
        raise StopConditionError(msg)
    check_outside_repository(downloads, run, traindev_root)
    if arma_fold_checkpoints is not None:
        if len(arma_fold_checkpoints) != 4:  # noqa: PLR2004
            msg = "arma_fold_checkpoints must provide exactly 4 fold paths"
            raise StopConditionError(msg)
        fold_map_a = {f: arma_fold_checkpoints[f].absolute() for f in range(4)}
        synth_only = (
            bool(is_synthetic_only) if is_synthetic_only is not None else False
        )
    elif arma_checkpoint is not None:
        fold_map_a = dict.fromkeys(range(4), arma_checkpoint.absolute())
        synth_only = (
            bool(is_synthetic_only) if is_synthetic_only is not None else True
        )
    else:
        msg = "must provide either arma_checkpoint or arma_fold_checkpoints"
        raise StopConditionError(msg)

    src = source_state(run_git)
    if formal and not tiny_fixture and src["dirty"]:
        msg = "formal W8 TRAIN_DEV evaluation requires a clean git tree"
        raise StopConditionError(msg)
    if not tiny_fixture:
        verify_w8_gpu_venv_ready(downloads)
    eval_ckpt_shas = {
        str(f): _checkpoint_files_sha256(fold_map_a[f]) for f in range(4)
    }
    reused_arma_raw: dict[str, list[dict[str, Any]]] | None = None
    prev_a_crops_sha: str | None = None
    if reuse_arma_eval_dir is not None:
        check_outside_repository(reuse_arma_eval_dir.absolute())
        prev_a_ev = json.loads(
            (
                reuse_arma_eval_dir / "report" / "w8-traindev-eval.json"
            ).read_text(encoding="utf-8")
        )
        prev_a_raw_bytes = (
            reuse_arma_eval_dir / "logs" / "raw-system-predictions.json"
        ).read_bytes()
        if (
            hashlib.sha256(prev_a_raw_bytes).hexdigest()
            != prev_a_ev.get("raw_system_predictions_sha256")
            or prev_a_ev.get("evaluated_arma_checkpoints_sha256")
            != eval_ckpt_shas
            or prev_a_ev.get("max_measure_tokens") != max_measure_tokens
            or prev_a_ev.get("max_system_tokens") != max_system_tokens
            or prev_a_ev.get("num_beams") != num_beams
            or _strict_report_bool(prev_a_ev, "salvage_measures")
            != salvage_measures
            or _strict_report_bool(prev_a_ev, "implicit_tuplet_recovery")
            != salvage_measures
            or _strict_report_bool(prev_a_ev, "consensus_meter_recovery")
            != salvage_measures
            or (
                formal
                and not tiny_fixture
                and (
                    prev_a_ev.get("lineage_verified") is not True
                    or not isinstance(
                        prev_a_ev.get("arma_blind_crops_sha256"), str
                    )
                    or not prev_a_ev.get("arma_blind_crops_sha256")
                )
            )
        ):
            msg = "reused Arm A predictions drifted or used different settings"
            raise StopConditionError(msg)
        reused_arma_raw = cast(
            "dict[str, list[dict[str, Any]]]",
            json.loads(prev_a_raw_bytes.decode("utf-8"))["arma_resumed"],
        )
        if isinstance(prev_a_ev.get("arma_blind_crops_sha256"), str):
            prev_a_crops_sha = str(prev_a_ev["arma_blind_crops_sha256"])
    if armb_checkpoint is not None and reuse_armb_eval_dir is not None:
        msg = (
            "--armb-checkpoint and --reuse-armb-eval-dir are mutually exclusive"
        )
        raise StopConditionError(msg)
    armb_eval_sha: dict[str, str] | None = None
    reused_armb_raw: dict[str, list[dict[str, Any]]] | None = None
    prev_b_crops_sha: str | None = None
    if armb_checkpoint is not None:
        armb_eval_sha = _checkpoint_files_sha256(armb_checkpoint.absolute())
    elif reuse_armb_eval_dir is not None:
        check_outside_repository(reuse_armb_eval_dir.absolute())
        prev_ev = json.loads(
            (
                reuse_armb_eval_dir / "report" / "w8-traindev-eval.json"
            ).read_text(encoding="utf-8")
        )
        prev_b_raw_bytes = (
            reuse_armb_eval_dir / "logs" / "raw-system-predictions.json"
        ).read_bytes()
        prev_salvage = _strict_report_bool(prev_ev, "salvage_measures")
        prev_armb_salvage = _strict_report_bool(
            prev_ev, "armb_salvage_measures", default=prev_salvage
        )
        if (
            hashlib.sha256(prev_b_raw_bytes).hexdigest()
            != prev_ev.get("raw_system_predictions_sha256")
            or prev_ev.get("max_measure_tokens") != max_measure_tokens
            or prev_ev.get("max_system_tokens") != max_system_tokens
            or prev_ev.get("num_beams") != num_beams
            or prev_armb_salvage
            or (
                formal
                and not tiny_fixture
                and (
                    prev_ev.get("lineage_verified") is not True
                    or not isinstance(
                        prev_ev.get("armb_blind_crops_sha256"), str
                    )
                    or not prev_ev.get("armb_blind_crops_sha256")
                    or prev_ev.get("evaluated_armb_checkpoint_sha256")
                    != PINNED_W6_ARMB_50K_FILES_SHA256
                )
            )
        ):
            msg = "reused Arm B predictions drifted or used different settings"
            raise StopConditionError(msg)
        reused_armb_raw = cast(
            "dict[str, list[dict[str, Any]]]",
            json.loads(prev_b_raw_bytes.decode("utf-8"))["armb_resumed"],
        )
        if isinstance(prev_ev.get("armb_blind_crops_sha256"), str):
            prev_b_crops_sha = str(prev_ev["armb_blind_crops_sha256"])
        armb_eval_sha = cast(
            "dict[str, str] | None",
            prev_ev.get("evaluated_armb_checkpoint_sha256"),
        )

    gpu_py = (
        python_override
        if python_override is not None
        else venv_python_path(downloads / "w8-gpu-venv")
    )

    with active_worker_lease_lock(downloads) as worker_lock_fd:
        locked_parent_ev: dict[str, Any] | None = None
        locked_parent_ev_sha: str | None = None
        need_adapted_parent_cal = False
        if parent_eval_dir is not None:
            p_ev_chk = parent_eval_dir / "report" / "w8-traindev-eval.json"
            if not p_ev_chk.is_file():
                msg = "parent_eval_dir missing report/w8-traindev-eval.json"
                raise StopConditionError(msg)
            p_ev_bytes = p_ev_chk.read_bytes()
            locked_parent_ev_sha = hashlib.sha256(p_ev_bytes).hexdigest()
            p_loaded: dict[str, Any] = json.loads(p_ev_bytes.decode("utf-8"))
            locked_parent_ev = p_loaded
            need_adapted_parent_cal = (
                not tiny_fixture
                and not _strict_report_bool(
                    p_loaded, "monotonic_l1_primary_routing"
                )
                and p_loaded.get("is_synthetic_only") is not True
            )

        adapted_cal_arma: dict[int, Calibrator] | None = None
        adapted_cal_sha: str | None = None
        if (
            arma_oof_calibrators_json is not None or need_adapted_parent_cal
        ) and not tiny_fixture:
            adapted_cal_arma, adapted_cal_sha = (
                _load_provenance_checked_calibrator_table_with_sha256(
                    arma_oof_calibrators_json,
                    require_w8_0_binding=bool(
                        formal or need_adapted_parent_cal
                    ),
                )
            )

        train_recipe: dict[str, object] | None = None
        if formal and not tiny_fixture:
            train_recipe, derived_synth = _verify_eval_lineage(
                purpose=purpose,
                eval_ckpt_shas=eval_ckpt_shas,
                armb_eval_sha=armb_eval_sha,
                parent_eval_dir=parent_eval_dir,
                train_run_dirs=train_run_dirs,
                salvage_measures=salvage_measures,
                max_measure_tokens=max_measure_tokens,
                max_system_tokens=max_system_tokens,
                num_beams=num_beams,
                parent_ev_snapshot=locked_parent_ev,
                adapted_cal_sha256=adapted_cal_sha,
            )
            if (
                is_synthetic_only is not None
                and bool(is_synthetic_only) != derived_synth
            ):
                msg = (
                    "--is-synthetic-only contradicts verified training lineage"
                )
                raise StopConditionError(msg)
            synth_only = derived_synth

        if (
            (not synth_only or need_adapted_parent_cal)
            and not tiny_fixture
            and adapted_cal_arma is None
        ):
            adapted_cal_arma, adapted_cal_sha = (
                _load_provenance_checked_calibrator_table_with_sha256(
                    arma_oof_calibrators_json,
                    require_w8_0_binding=bool(
                        formal or need_adapted_parent_cal
                    ),
                )
            )
        if (
            need_adapted_parent_cal
            and not tiny_fixture
            and locked_parent_ev is not None
        ):
            exp_p_cal = locked_parent_ev.get("arma_oof_calibrators_sha256")
            if (
                not isinstance(exp_p_cal, str)
                or not exp_p_cal
                or adapted_cal_sha != exp_p_cal
            ):
                msg = (
                    "adapted legacy parent replay requires matching "
                    "arma_oof_calibrators_sha256 provenance"
                )
                raise StopConditionError(msg)

        if (
            formal
            and not tiny_fixture
            and (reuse_arma_eval_dir is None or armb_checkpoint is not None)
        ):
            _optimal_gpu_infer_workers(
                gpu_py, tiny_fixture=False, max_shards=1, require_gpu=True
            )
        res_id, _ = reserve_w8_run(
            downloads,
            runs,
            kind="eval_traindev_w8",
            run_id=run.name,
            git_commit=str(src["commit"]),
            clean_tree=not bool(src["dirty"]),
            command=f"eval-w8-traindev:{purpose}",
            purpose=purpose,
        )
        status: Literal["completed", "failed", "aborted"] = "failed"
        worker_unreaped = False
        scratch = run / "scratch"
        write_budget = W7WriteBudget(
            allowance_bytes=W8_RUN_SCRATCH_HEADROOM_BYTES
        )
        try:
            run.mkdir(parents=True, exist_ok=False)
            # Phase 1: Pure blind decoding & assembly sealing (0 oracle access!)
            page_items, draft_xml_by_gid, _ = _read_blind_traindev_inputs_only(
                traindev_root, verify_seal=not tiny_fixture
            )
            blind_by_gid, coords_by_gid, crop_boxes_by_gid, worker_pieces = (
                _extract_blind_crops_into_scratch(
                    page_items, scratch / "blind_crops", write_budget, run
                )
            )
            cur_crops_sha = _digest_worker_crops(
                worker_pieces, crop_boxes_by_gid
            )

            raw_sys_by_arm: dict[str, dict[str, list[SystemDecodeResult]]] = {}
            arma_crops_sha: str | None = cur_crops_sha
            if reused_arma_raw is not None and reuse_arma_eval_dir is not None:
                _verify_reused_arm_crops(
                    reused_arma_raw,
                    reuse_dir=reuse_arma_eval_dir,
                    expected_crops_sha=prev_a_crops_sha,
                    cur_crops_sha=cur_crops_sha,
                    coords_by_gid=coords_by_gid,
                    crop_boxes_by_gid=crop_boxes_by_gid,
                )
                arma_crops_sha = prev_a_crops_sha
                raw_sys_by_arm["arma_resumed"] = {
                    g: _reconstruct_w7_system_results(reused_arma_raw[g])
                    for g in sorted(draft_xml_by_gid)
                }
            else:
                raw_sys_by_arm["arma_resumed"] = _decode_arm_across_folds(
                    arm="arm-a",
                    fold_checkpoints=fold_map_a,
                    worker_pieces=worker_pieces,
                    gpu_py=gpu_py,
                    downloads=downloads,
                    scratch=scratch,
                    run_root=run,
                    write_budget=write_budget,
                    worker_lock_fd=worker_lock_fd,
                    max_measure_tokens=max_measure_tokens,
                    max_system_tokens=max_system_tokens,
                    num_beams=num_beams,
                    salvage_measures=salvage_measures,
                    tiny_fixture=tiny_fixture,
                    namespace_prefix=namespace_prefix,
                )

            armb_crops_sha: str | None = None
            if reused_armb_raw is not None and reuse_armb_eval_dir is not None:
                _verify_reused_arm_crops(
                    reused_armb_raw,
                    reuse_dir=reuse_armb_eval_dir,
                    expected_crops_sha=prev_b_crops_sha,
                    cur_crops_sha=cur_crops_sha,
                    coords_by_gid=coords_by_gid,
                    crop_boxes_by_gid=crop_boxes_by_gid,
                )
                armb_crops_sha = prev_b_crops_sha
                raw_sys_by_arm["armb_resumed"] = {
                    g: _reconstruct_w7_system_results(reused_armb_raw[g])
                    for g in sorted(draft_xml_by_gid)
                }
            elif armb_checkpoint is not None:
                armb_crops_sha = cur_crops_sha
                fold_map_b = dict.fromkeys(range(4), armb_checkpoint.absolute())
                raw_sys_by_arm["armb_resumed"] = _decode_arm_across_folds(
                    arm="arm-b",
                    fold_checkpoints=fold_map_b,
                    worker_pieces=worker_pieces,
                    gpu_py=gpu_py,
                    downloads=downloads,
                    scratch=scratch,
                    run_root=run,
                    write_budget=write_budget,
                    worker_lock_fd=worker_lock_fd,
                    max_measure_tokens=max_measure_tokens,
                    max_system_tokens=max_system_tokens,
                    num_beams=num_beams,
                    salvage_measures=False,
                    tiny_fixture=tiny_fixture,
                    namespace_prefix=namespace_prefix,
                )

            # Seal raw blind predictions immediately BEFORE opening td_root
            (run / "logs").mkdir(parents=True, exist_ok=True)
            raw_dump = {
                ak: {
                    g: [
                        {
                            "valid": sr.valid,
                            "text": sr.text,
                            "raw_logprob": sr.raw_logprob,
                            "abstention_reason": sr.abstention_reason,
                            "needs_person": sr.needs_person,
                            "salvaged": sr.salvaged,
                            "carry_out_text": sr.carry_out_text,
                            "segment_id": sr.segment_id,
                            "preceded_by_gap": sr.preceded_by_gap,
                        }
                        for sr in smap[g]
                    ]
                    for g in sorted(smap)
                }
                for ak, smap in raw_sys_by_arm.items()
            }
            raw_pred_path = run / "logs" / "raw-system-predictions.json"
            write_budget.write_text_atomic(
                raw_pred_path,
                json.dumps(raw_dump, indent=2, sort_keys=True) + "\n",
                run,
            )
            raw_pred_sha = sha256_file(raw_pred_path)

            assemblies_by_arm: dict[
                str, dict[str, SystemCropAssemblyResult]
            ] = {}
            raw_scores_by_arm: dict[str, dict[str, list[float]]] = {}
            loc_maps_by_arm: dict[
                str, dict[str, dict[tuple[int, int], int]]
            ] = {}
            for arm_key, sys_map in raw_sys_by_arm.items():
                assemblies_by_arm[arm_key] = {}
                raw_scores_by_arm[arm_key] = {}
                loc_maps_by_arm[arm_key] = {}
                allow_rev = salvage_measures and arm_key.startswith("arma")
                for gid in sorted(draft_xml_by_gid):
                    asm, r_sc, lmap = system_results_to_segmented_assembly(
                        coords_by_gid.get(gid, []),
                        sys_map[gid],
                        allow_review_markers=allow_rev,
                    )
                    assemblies_by_arm[arm_key][gid] = asm
                    raw_scores_by_arm[arm_key][gid] = r_sc
                    loc_maps_by_arm[arm_key][gid] = lmap

            # Phase 2: Fold-excluded calibration & per-fold disjoint FreezeFlags
            td_root: VerifiedTrainDevRoot | None = None
            manifest: dict[str, Any] | None = None
            if tiny_fixture:
                cal_arma = {
                    f: Calibrator("platt", "fit", 0, 1, 1.0, 0.0)
                    for f in range(4)
                }
                cal_armb = {
                    f: Calibrator("platt", "fit", 0, 1, 1.0, 0.0)
                    for f in range(4)
                }
            elif synth_only:
                # Synthetic-only branches fit fold f strictly on {0,1,2,3}\{f}
                # (own-fold excluded before FreezeFlags; adapted branches load
                # pre-Reveal W8-0 calibrators without reading gold XML here).
                td_root = open_verified_traindev_root(traindev_root)
                loaded_manifest = cast(
                    "dict[str, Any]",
                    json.loads(
                        td_root.read_verified_leaf_bytes(
                            "traindev-manifest.json"
                        )
                    ),
                )
                manifest = loaded_manifest
                cal_arma = _fit_own_fold_excluded_calibrators(
                    td_root=td_root,
                    manifest_pieces=loaded_manifest["pieces"],
                    blind_by_gid=blind_by_gid,
                    assemblies=assemblies_by_arm["arma_resumed"],
                )
                cal_armb = (
                    _fit_own_fold_excluded_calibrators(
                        td_root=td_root,
                        manifest_pieces=loaded_manifest["pieces"],
                        blind_by_gid=blind_by_gid,
                        assemblies=assemblies_by_arm["armb_resumed"],
                    )
                    if "armb_resumed" in assemblies_by_arm
                    else dict(FROZEN_W6_ARMB_OOF_CALIBRATORS)
                )
            else:
                assert adapted_cal_arma is not None  # noqa: S101
                cal_arma = adapted_cal_arma
                cal_armb = dict(FROZEN_W6_ARMB_OOF_CALIBRATORS)

            cal_assemblies_by_arm: dict[
                str, dict[str, SystemCropAssemblyResult]
            ] = {}
            blind_scores_by_arm: dict[str, dict[str, PredictionScore]] = {}
            blind_measures_by_arm: dict[str, list[stats.BlindDraftMeasure]] = {}
            aligned_draft_by_arm: dict[str, dict[str, set[int]]] = {}
            flags_by_arm: dict[str, dict[str, set[tuple[str, int]]]] = {}

            for arm_key in raw_sys_by_arm:
                cal_tbl = cal_arma if arm_key.startswith("arma") else cal_armb
                cal_assemblies_by_arm[arm_key] = {}
                blind_scores_by_arm[arm_key] = {}
                b_list: list[stats.BlindDraftMeasure] = []
                al_map: dict[str, set[int]] = {}
                for gid in sorted(draft_xml_by_gid):
                    asm = assemblies_by_arm[arm_key][gid]
                    cal_asm = _apply_oof_calibrator(
                        asm, cal_tbl[_FOLD_BY_GID[gid]]
                    )
                    cal_assemblies_by_arm[arm_key][gid] = cal_asm
                    b_sc, b_ms, al_ords = rank_blind_draft_windowed(
                        gid,
                        cal_asm,
                        blind_coords=coords_by_gid.get(gid, []),
                        draft_xml=draft_xml_by_gid[gid],
                        include_layer1_disagreements=arm_key.startswith("arma"),
                    )
                    blind_scores_by_arm[arm_key][gid] = b_sc
                    b_list.extend(b_ms)
                    al_map[gid] = al_ords
                blind_measures_by_arm[arm_key] = b_list
                aligned_draft_by_arm[arm_key] = al_map
                flags_by_arm[arm_key] = _rank_flags_per_fold_disjoint(b_list)

            has_both = (
                "arma_resumed" in raw_sys_by_arm
                and "armb_resumed" in raw_sys_by_arm
            )
            if has_both:
                prim_m_route, prim_al_route = (
                    _build_clean_primary_blind_for_routing(
                        raw_sys_by_arm["arma_resumed"],
                        salvage_assemblies=assemblies_by_arm["arma_resumed"],
                        coords_by_gid=coords_by_gid,
                        draft_xml_by_gid=draft_xml_by_gid,
                        cal_by_gid={
                            g: cal_arma[_FOLD_BY_GID[g]]
                            for g in draft_xml_by_gid
                        },
                        salvage_blind_measures=blind_measures_by_arm[
                            "arma_resumed"
                        ],
                        salvage_aligned=aligned_draft_by_arm["arma_resumed"],
                    )
                    if salvage_measures
                    else (
                        blind_measures_by_arm["arma_resumed"],
                        aligned_draft_by_arm["arma_resumed"],
                    )
                )
                routed_m, union_m = combine_two_reader_blind_measures(
                    prim_m_route,
                    blind_measures_by_arm["armb_resumed"],
                    primary_aligned=prim_al_route,
                    complement_aligned=aligned_draft_by_arm["armb_resumed"],
                )
                flags_by_arm["multi_routed_arma_then_armb"] = (
                    _rank_flags_per_fold_disjoint(routed_m)
                )
                flags_by_arm["multi_union_max_risk"] = (
                    _rank_flags_per_fold_disjoint(union_m)
                )

            if (
                parent_eval_dir is not None
                and locked_parent_ev is not None
                and not _strict_report_bool(
                    locked_parent_ev, "monotonic_l1_primary_routing"
                )
            ):
                p_raw_sha_ph2 = locked_parent_ev.get(
                    "raw_system_predictions_sha256"
                )
                p_raw_f_ph2 = (
                    parent_eval_dir / "logs" / "raw-system-predictions.json"
                )
                if not isinstance(p_raw_sha_ph2, str) or not (
                    p_raw_f_ph2.is_file()
                ):
                    msg = (
                        "parent_eval_dir missing raw-system-predictions.json "
                        "or SHA-256"
                    )
                    raise StopConditionError(msg)
                if (
                    locked_parent_ev.get("is_synthetic_only") is True
                    and not tiny_fixture
                    and td_root is None
                ):
                    td_root = open_verified_traindev_root(traindev_root)
                    manifest = cast(
                        "dict[str, Any]",
                        json.loads(
                            td_root.read_verified_leaf_bytes(
                                "traindev-manifest.json"
                            )
                        ),
                    )
                flags_by_arm["parent_replayed"] = _build_replayed_parent_flags(
                    parent_eval_dir,
                    locked_parent_ev,
                    expected_raw_sha256=p_raw_sha_ph2,
                    cur_crops_sha=cur_crops_sha,
                    td_root=td_root,
                    manifest_pieces=(
                        manifest["pieces"] if manifest is not None else None
                    ),
                    blind_by_gid=blind_by_gid,
                    coords_by_gid=coords_by_gid,
                    crop_boxes_by_gid=crop_boxes_by_gid,
                    draft_xml_by_gid=draft_xml_by_gid,
                    adapted_cal_arma=adapted_cal_arma,
                    adapted_cal_sha256=adapted_cal_sha,
                    formal=formal,
                    tiny_fixture=tiny_fixture,
                )

            freeze_payload = {
                k: {
                    bud: sorted([g, m] for g, m in fset)
                    for bud, fset in v.items()
                }
                for k, v in sorted(flags_by_arm.items())
            }
            freeze_bytes = (
                json.dumps(
                    freeze_payload, sort_keys=True, separators=(",", ":")
                )
                + "\n"
            ).encode("utf-8")
            freeze_sha = hashlib.sha256(freeze_bytes).hexdigest()
            write_budget.write_bytes(
                run / "frozen-blind-flags.json", freeze_bytes, run
            )

            # Phase 3: Full Reveal & scoring
            if td_root is None:
                td_root = open_verified_traindev_root(traindev_root)
            if manifest is None:
                manifest = json.loads(
                    td_root.read_verified_leaf_bytes("traindev-manifest.json")
                )
            pm_by_gid: dict[str, dict[str, Any]] = {}
            oracle_by_gid: dict[str, dict[int, list[Any]]] = {}
            accepted_by_gid: dict[str, str] = {}
            draft_scores_all: dict[str, PredictionScore] = {}
            indep_draft_counts: dict[str, int] = {}
            draft_tables_conv: dict[str, stats.PieceMeasureTable] = {}
            draft_tables_all: dict[str, stats.PieceMeasureTable] = {}

            for raw_pm in manifest["pieces"]:
                pm = dict(raw_pm)
                pm.setdefault("split", "TRAIN_DEV")
                pm.setdefault("book_cohort", "book1")
                gid = str(pm["gold_id"])
                pm_by_gid[gid] = pm
                pg_set = set(blind_by_gid.get(gid, {}).keys())
                oracle_by_gid[gid] = _oracle_partition(pm, pg_set)
                acc_xml = td_root.read_verified_leaf_bytes(
                    f"gold/{gid}/accepted.musicxml"
                ).decode("utf-8")
                accepted_by_gid[gid] = acc_xml
                d_sc = score_prediction(draft_xml_by_gid[gid], acc_xml)
                draft_scores_all[gid] = d_sc
                indep_draft_counts[gid] = max(1, d_sc.cand_measure_count)
                draft_tables_conv[gid] = _piece_table_from_score(
                    pm, d_sc, l1_converged_only=True
                )
                draft_tables_all[gid] = _piece_table_from_score(
                    pm, d_sc, l1_converged_only=False
                )

            arm_summaries: dict[str, object] = {}
            cand_scores_by_arm: dict[str, dict[str, PredictionScore]] = {}
            raw_conf_gm_by_arm: dict[str, dict[tuple[str, int], float]] = {}
            cal_conf_gm_by_arm: dict[str, dict[tuple[str, int], float]] = {}
            for arm_key, sys_map in raw_sys_by_arm.items():
                s_rep, c_sc_map, r_gm, c_gm = _score_arm_post_freeze(
                    label=arm_key,
                    assemblies=assemblies_by_arm[arm_key],
                    cal_assemblies=cal_assemblies_by_arm[arm_key],
                    raw_scores_by_gid=raw_scores_by_arm[arm_key],
                    sys_results_by_gid=sys_map,
                    frozen_flags=flags_by_arm[arm_key],
                    aligned_draft_by_gid=aligned_draft_by_arm[arm_key],
                    blind_by_gid=blind_by_gid,
                    pm_by_gid=pm_by_gid,
                    oracle_by_gid=oracle_by_gid,
                    accepted_by_gid=accepted_by_gid,
                    draft_scores_all=draft_scores_all,
                    indep_draft_counts=indep_draft_counts,
                )
                arm_summaries[arm_key] = s_rep
                cand_scores_by_arm[arm_key] = c_sc_map
                raw_conf_gm_by_arm[arm_key] = r_gm
                cal_conf_gm_by_arm[arm_key] = c_gm

            # Multi-reader recall + held-out book2 (fold 1) breakdown
            multi_summaries: dict[str, object] = {}
            layer1_all = frozenset(stats.LAYER1_CATEGORIES)
            arma_tables_conv: dict[str, stats.PieceMeasureTable] = {}
            arma_tables_all: dict[str, stats.PieceMeasureTable] = {}
            for gid in sorted(pm_by_gid):
                boxes_g = {
                    pg: [(sl, (b[0], b[1], b[2], b[3], 2)) for sl, b in plist]
                    for pg, plist in blind_by_gid.get(gid, {}).items()
                }
                _, forbidden_a, _ = partition_oracle_systems(
                    boxes_g,
                    oracle_by_gid[gid],
                    assemblies_by_arm["arma_resumed"][gid],
                )
                t_c = _piece_table_from_score(
                    pm_by_gid[gid],
                    cand_scores_by_arm["arma_resumed"][gid],
                    l1_converged_only=True,
                )
                t_a = _piece_table_from_score(
                    pm_by_gid[gid],
                    cand_scores_by_arm["arma_resumed"][gid],
                    l1_converged_only=False,
                )
                arma_tables_conv[gid] = replace(
                    t_c,
                    layer1_errors=tuple(
                        layer1_all if i in forbidden_a else errs
                        for i, errs in enumerate(t_c.layer1_errors, 1)
                    ),
                )
                arma_tables_all[gid] = replace(
                    t_a,
                    layer1_errors=tuple(
                        layer1_all if i in forbidden_a else errs
                        for i, errs in enumerate(t_a.layer1_errors, 1)
                    ),
                )

            if has_both:
                union_tables_conv: list[stats.PieceMeasureTable] = []
                union_tables_all: list[stats.PieceMeasureTable] = []
                for gid in sorted(pm_by_gid):
                    boxes_g = {
                        pg: [
                            (sl, (b[0], b[1], b[2], b[3], 2)) for sl, b in plist
                        ]
                        for pg, plist in blind_by_gid.get(gid, {}).items()
                    }
                    _, forbidden_b, _ = partition_oracle_systems(
                        boxes_g,
                        oracle_by_gid[gid],
                        assemblies_by_arm["armb_resumed"][gid],
                    )
                    tb_c = _piece_table_from_score(
                        pm_by_gid[gid],
                        cand_scores_by_arm["armb_resumed"][gid],
                        l1_converged_only=True,
                    )
                    tb_a = _piece_table_from_score(
                        pm_by_gid[gid],
                        cand_scores_by_arm["armb_resumed"][gid],
                        l1_converged_only=False,
                    )
                    tb_c = replace(
                        tb_c,
                        layer1_errors=tuple(
                            layer1_all if i in forbidden_b else errs
                            for i, errs in enumerate(tb_c.layer1_errors, 1)
                        ),
                    )
                    tb_a = replace(
                        tb_a,
                        layer1_errors=tuple(
                            layer1_all if i in forbidden_b else errs
                            for i, errs in enumerate(tb_a.layer1_errors, 1)
                        ),
                    )
                    ta_c = arma_tables_conv[gid]
                    ta_a = arma_tables_all[gid]
                    union_tables_conv.append(
                        replace(
                            ta_c,
                            layer1_errors=tuple(
                                ea & eb
                                for ea, eb in zip(
                                    ta_c.layer1_errors,
                                    tb_c.layer1_errors,
                                    strict=True,
                                )
                            ),
                        )
                    )
                    union_tables_all.append(
                        replace(
                            ta_a,
                            layer1_errors=tuple(
                                ea & eb
                                for ea, eb in zip(
                                    ta_a.layer1_errors,
                                    tb_a.layer1_errors,
                                    strict=True,
                                )
                            ),
                        )
                    )
                for m_key in (
                    "multi_routed_arma_then_armb",
                    "multi_union_max_risk",
                ):
                    sr_conv_m = _evaluate_second_reader_recall(
                        gids=sorted(pm_by_gid),
                        d_list=list(draft_tables_conv.values()),
                        c_list=union_tables_conv,
                        draft_scores=draft_scores_all,
                        indep_draft_counts=indep_draft_counts,
                        flags=flags_by_arm[m_key],
                        survivor_anchors=set(),
                        survivor_spans=set(),
                    )
                    sr_all_m = _evaluate_second_reader_recall(
                        gids=sorted(pm_by_gid),
                        d_list=list(draft_tables_all.values()),
                        c_list=union_tables_all,
                        draft_scores=draft_scores_all,
                        indep_draft_counts=indep_draft_counts,
                        flags=flags_by_arm[m_key],
                        survivor_anchors=set(),
                        survivor_spans=set(),
                    )
                    multi_summaries[m_key] = {
                        "union_aligned_draft_measures": sum(
                            len(
                                aligned_draft_by_arm["arma_resumed"][g]
                                | aligned_draft_by_arm["armb_resumed"][g]
                            )
                            for g in sorted(pm_by_gid)
                        ),
                        "second_reader_converged": sr_conv_m,
                        "second_reader_all": sr_all_m,
                    }

            # Held-out book2 (fold 1, G6) breakdown (#1500 Q7)
            book2_gids = [g for g in sorted(pm_by_gid) if _FOLD_BY_GID[g] == 1]
            book1_gids = [g for g in sorted(pm_by_gid) if _FOLD_BY_GID[g] != 1]
            b2_conv = stats.overall_rate(
                [arma_tables_conv[g] for g in book2_gids]
            )
            b1_conv = stats.overall_rate(
                [arma_tables_conv[g] for g in book1_gids]
            )
            cohort_breakdown = {
                "book2_fold1_g6": {
                    "pieces": len(book2_gids),
                    "pooled_layer1_converged": b2_conv,
                    "zero_error_l1_measures_converged": int(
                        b2_conv[2] - b2_conv[1]
                    ),
                    "valid_systems": sum(
                        1
                        for g in book2_gids
                        for sr in raw_sys_by_arm["arma_resumed"][g]
                        if sr.valid
                    ),
                    "emitted_systems": sum(
                        len(raw_sys_by_arm["arma_resumed"][g])
                        for g in book2_gids
                    ),
                },
                "other_folds_book1_g7": {
                    "pieces": len(book1_gids),
                    "pooled_layer1_converged": b1_conv,
                    "zero_error_l1_measures_converged": int(
                        b1_conv[2] - b1_conv[1]
                    ),
                    "valid_systems": sum(
                        1
                        for g in book1_gids
                        for sr in raw_sys_by_arm["arma_resumed"][g]
                        if sr.valid
                    ),
                    "emitted_systems": sum(
                        len(raw_sys_by_arm["arma_resumed"][g])
                        for g in book1_gids
                    ),
                },
            }

            # Emit sidecar and discrepancy-log
            blind_lookup = {
                (m.gold_id, m.draft_ordinal): m
                for m in blind_measures_by_arm["arma_resumed"]
            }
            sidecar_n, disc_n = _emit_w7_sidecar_and_discrepancy_logs(
                run=run,
                write_budget=write_budget,
                reader_id="w8:arma_resumed",
                pm_by_gid=pm_by_gid,
                assemblies=assemblies_by_arm["arma_resumed"],
                loc_maps=loc_maps_by_arm["arma_resumed"],
                sys_results_by_gid=raw_sys_by_arm["arma_resumed"],
                coords_by_gid=coords_by_gid,
                crop_boxes_by_gid=crop_boxes_by_gid,
                blind_scores=blind_scores_by_arm["arma_resumed"],
                cand_scores=cand_scores_by_arm["arma_resumed"],
                draft_scores=draft_scores_all,
                indep_draft_counts=indep_draft_counts,
                raw_conf_by_gm=raw_conf_gm_by_arm["arma_resumed"],
                cal_conf_by_gm=cal_conf_gm_by_arm["arma_resumed"],
                blind_lookup=blind_lookup,
                frozen_flags=flags_by_arm["arma_resumed"],
            )
            disc_path = run / "logs" / "discrepancy-log.jsonl"
            disc_bytes = disc_path.read_bytes()
            disc_sha = hashlib.sha256(disc_bytes).hexdigest()

            # Fit & save OOF + full-TRAIN_DEV calibrator table
            disc_cals = _fit_oof_calibrators_from_discrepancy_bytes(disc_bytes)
            fitted_fold_cals: dict[str, dict[str, Any]] = {}
            for f in range(4):
                c_dict = asdict(disc_cals[f])
                c_dict["excluded_fold"] = f
                fitted_fold_cals[str(f)] = c_dict

            l2_set = frozenset(stats.LAYER2_CATEGORIES)
            all_oof_preds: list[CalibrationPrediction] = []
            for ln in disc_bytes.decode("utf-8").splitlines():
                if not ln:
                    continue
                r = json.loads(ln)
                if r["reader_id"] == "agent-build-01":
                    continue
                rc_raw = r["raw_confidence"]
                rc = float(rc_raw) if rc_raw is not None else 0.0
                sc_lg = math.log(
                    max(1e-6, min(1.0 - 1e-6, rc))
                    / max(1e-6, 1.0 - min(1.0 - 1e-6, rc))
                )
                unm = l2_set - set(r["open_reading_masked_categories"])
                forced = (not r["parse_valid"]) or (rc_raw is None)
                err = forced or bool(set(r["layer2_invocab_categories"]) & unm)
                all_oof_preds.append(
                    CalibrationPrediction(
                        score=sc_lg, has_error=err, supervised=bool(unm)
                    )
                )
            production_oof_cal = asdict(_fit_score_map(all_oof_preds, "platt"))
            write_budget.write_text_atomic(
                run / "report" / "oof-calibrators.json",
                json.dumps(
                    {
                        "schema": "omr-w8-oof-calibrators-v1",
                        "source_run_id": run.name,
                        "source_purpose": purpose,
                        "source_branch_kind": (
                            "synthetic_only"
                            if synth_only
                            else "real_train_adapted"
                        ),
                        "source_discrepancy_sha256": disc_sha,
                        "fold_calibrators": fitted_fold_cals,
                        "production_oof_calibrator": production_oof_cal,
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                run,
            )

            # G2 recall vs W7 formal-4 AND mandatory parent branch gate
            w7_base_tables = _reconstruct_eval_piece_tables(
                runs / "w7-traindev-formal-4",
                td_root,
                blind_by_gid,
                coords_by_gid,
                expected_raw_sha256=(
                    None if tiny_fixture else PINNED_W7_FORMAL4_RAW_PREDS_SHA256
                ),
                expected_eval_sha256=(
                    None if tiny_fixture else PINNED_W7_FORMAL4_EVAL_SHA256
                ),
                eval_report_rel="report/w7-traindev-eval.json",
            )
            cand_conv_list = [arma_tables_conv[g] for g in sorted(pm_by_gid)]
            g2_table = (
                stats.g2_recall_table(cand_conv_list, w7_base_tables)
                if w7_base_tables
                else {}
            )
            passes_g2_w7 = bool(g2_table) and all(
                v.get("passes_g2") is True
                for v in g2_table.values()
                if v.get("status") == "ok"
            )

            arma_sum = cast("dict[str, Any]", arm_summaries["arma_resumed"])
            cand_zero_err = int(arma_sum["zero_error_l1_measures_converged"])
            best_sr20 = float(
                cast(
                    "dict[str, Any]",
                    cast(
                        "dict[str, Any]",
                        multi_summaries.get(
                            "multi_routed_arma_then_armb",
                            arma_sum,
                        ),
                    )["second_reader_converged"],
                )["budgets"]["at_20pct"]["recall_all_l1_errors"]
            )

            parent_gate: dict[str, object] | None = None
            passes_parent = (
                purpose == "w8_0_zero_retrain" and not salvage_measures
            )
            if parent_eval_dir is not None:
                assert locked_parent_ev is not None  # noqa: S101
                parent_ev = locked_parent_ev
                parent_raw_sha = parent_ev.get("raw_system_predictions_sha256")
                parent_raw_file = (
                    parent_eval_dir / "logs" / "raw-system-predictions.json"
                )
                if not isinstance(parent_raw_sha, str) or not (
                    parent_raw_file.is_file()
                ):
                    msg = (
                        "parent_eval_dir missing raw-system-predictions.json "
                        "or SHA-256"
                    )
                    raise StopConditionError(msg)
                parent_tables = _reconstruct_eval_piece_tables(
                    parent_eval_dir,
                    td_root,
                    blind_by_gid,
                    coords_by_gid,
                    expected_raw_sha256=parent_raw_sha,
                    expected_eval_sha256=locked_parent_ev_sha,
                )
                g2_parent = (
                    stats.g2_recall_table(cand_conv_list, parent_tables)
                    if parent_tables
                    else {}
                )
                ok_groups_p = [
                    v for v in g2_parent.values() if v.get("status") == "ok"
                ]
                ok_g2_p = bool(ok_groups_p) and all(
                    v.get("passes_g2") is True for v in ok_groups_p
                )
                p_zero = int(parent_ev["candidate_converged_zero_error_l1"])
                if _strict_report_bool(
                    parent_ev, "monotonic_l1_primary_routing"
                ):
                    p_sr20 = float(
                        parent_ev["candidate_best_converged_sr20_recall"]
                    )
                else:
                    sr_p = _evaluate_second_reader_recall(
                        gids=sorted(pm_by_gid),
                        d_list=list(draft_tables_conv.values()),
                        c_list=list(draft_tables_conv.values()),
                        draft_scores=draft_scores_all,
                        indep_draft_counts=indep_draft_counts,
                        flags=flags_by_arm["parent_replayed"],
                        survivor_anchors=set(),
                        survivor_spans=set(),
                    )
                    p_sr20 = float(
                        cast("dict[str, Any]", sr_p["budgets"])["at_20pct"][
                            "recall_all_l1_errors"
                        ]
                    )
                p_arma = cast(
                    "Mapping[str, Any]", parent_ev["arms"]["arma_resumed"]
                )
                p_clean = int(
                    p_arma.get("fully_clean_systems", p_arma["valid_systems"])
                )
                c_clean = int(
                    arma_sum.get(
                        "fully_clean_systems", arma_sum["valid_systems"]
                    )
                )
                improves_parent = (
                    (
                        c_clean > p_clean
                        or cand_zero_err > p_zero
                        or best_sr20 > p_sr20 + 1e-12
                    )
                    and cand_zero_err >= p_zero
                    and best_sr20 >= p_sr20 - 1e-12
                )
                passes_parent = bool(ok_g2_p and improves_parent)
                parent_gate = {
                    "parent_run_id": parent_ev["run_id"],
                    "parent_converged_sr20_recall": round(p_sr20, 6),
                    "passes_g2_vs_parent": ok_g2_p,
                    "improves_over_parent": improves_parent,
                    "g2_recall_vs_parent": g2_parent,
                }

            strictly_beats_w7 = (
                cand_zero_err > W7_BASELINE_CONVERGED_ZERO_ERR
                and best_sr20 >= W7_BASELINE_CONVERGED_SR20_RECALL - 1e-12
            ) or (
                best_sr20 > W7_BASELINE_CONVERGED_SR20_RECALL + 1e-12
                and cand_zero_err >= W7_BASELINE_CONVERGED_ZERO_ERR
            )
            passes_g2_all = bool(passes_g2_w7 and passes_parent)
            qualifies = bool(strictly_beats_w7 and passes_g2_all)

            report_payload = {
                "schema": "omr-w8-traindev-eval-v1",
                "run_id": run.name,
                "purpose": purpose,
                "is_synthetic_only": synth_only,
                "lineage_verified": bool(formal and not tiny_fixture),
                "git_commit": src["commit"],
                "max_measure_tokens": max_measure_tokens,
                "max_system_tokens": max_system_tokens,
                "num_beams": num_beams,
                "salvage_measures": salvage_measures,
                "armb_salvage_measures": False,
                "clean_primary_routing": salvage_measures,
                "monotonic_l1_primary_routing": True,
                "implicit_tuplet_recovery": salvage_measures,
                "consensus_meter_recovery": salvage_measures,
                "evaluated_arma_checkpoints_sha256": eval_ckpt_shas,
                "evaluated_armb_checkpoint_sha256": armb_eval_sha,
                "source_train_recipe": train_recipe,
                "arma_oof_calibrators_sha256": (
                    adapted_cal_sha if not synth_only else None
                ),
                "arma_blind_crops_sha256": arma_crops_sha,
                "armb_blind_crops_sha256": armb_crops_sha,
                "raw_system_predictions_sha256": raw_pred_sha,
                "frozen_flags_before_reveal_sha256": freeze_sha,
                "test_touches": 0,
                "sidecar_rows": sidecar_n,
                "discrepancy_rows": disc_n,
                "arms": arm_summaries,
                "multi_reader": multi_summaries,
                "cohort_breakdown": cohort_breakdown,
                "g2_recall_vs_w7_formal4": g2_table,
                "parent_comparison_gate": parent_gate,
                "passes_g2_all_ok": passes_g2_all,
                "candidate_converged_zero_error_l1": cand_zero_err,
                "candidate_best_converged_sr20_recall": round(best_sr20, 6),
                "strictly_beats_w7_formal4": strictly_beats_w7,
                "qualifies_for_w8_pilot_final": qualifies,
            }
            write_budget.write_text_atomic(
                run / "report" / "w8-traindev-eval.json",
                scrub_paths(
                    json.dumps(report_payload, indent=2, sort_keys=True)
                )
                + "\n",
                run,
            )
            status = "completed"
        except WorkerUnreapedError:
            worker_unreaped = True
            raise
        else:
            return report_payload
        finally:
            if not worker_unreaped:
                shutil.rmtree(scratch, ignore_errors=True)
                settle_w8_run(
                    downloads,
                    reservation_id=res_id,
                    status=status,
                    runs_parent=runs,
                )


def _verify_production_refit_matches_recipe(
    fw_sum: Mapping[str, Any],
    recipe: Mapping[str, Any] | None,
    arma_files: Mapping[str, str],
) -> None:
    if (
        recipe is None
        or recipe.get("mode") != "flywheel_4fold"
        or (
            float(recipe.get("real_fraction", 0.0)) <= 0.0
            and not bool(recipe.get("include_gated_silver"))
        )
    ):
        msg = "4-fold winner requires a real-data flywheel_4fold recipe"
        raise StopConditionError(msg)
    if (
        fw_sum.get("held_out_fold") != -1
        or fw_sum.get("best_checkpoint_files_sha256") != arma_files
        or not math.isclose(
            float(fw_sum.get("real_fraction", -1.0)),
            float(recipe["real_fraction"]),
            rel_tol=0.0,
            abs_tol=1e-9,
        )
        or not math.isclose(
            float(fw_sum.get("lr", -1.0)),
            float(recipe["lr"]),
            rel_tol=0.0,
            abs_tol=1e-12,
        )
        or int(fw_sum.get("grad_accum", -1)) != int(recipe["grad_accum"])
        or int(fw_sum.get("steps", -1)) != int(recipe["steps"])
        or bool(fw_sum.get("include_gated_silver"))
        != bool(recipe["include_gated_silver"])
        or fw_sum.get("parent_checkpoint_files_sha256")
        != recipe["parent_checkpoint_files_sha256"]
    ):
        msg = "production_train_dir does not match winning 4-fold recipe"
        raise StopConditionError(msg)


def _digest_worker_crops(
    worker_pieces: Sequence[Mapping[str, Any]],
    crop_boxes_by_gid: Mapping[
        str, Sequence[tuple[float, float, float, float]]
    ],
) -> str:
    manifest: list[dict[str, object]] = []
    for p in worker_pieces:
        gid = str(p["gold_id"])
        boxes = crop_boxes_by_gid.get(gid, ())
        crops_in = cast("Sequence[Mapping[str, Any]]", p["crops"])
        manifest.append(
            {
                "gold_id": gid,
                "crops": [
                    {
                        "page": int(c["page_index"]),
                        "sys": int(c["page_system_index"]),
                        "bbox": [round(x) for x in boxes[idx]],
                        "png_sha256": sha256_file(Path(str(c["crop_path"]))),
                    }
                    for idx, c in enumerate(crops_in)
                ],
            }
        )
    return hashlib.sha256(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()


def _verify_reused_arm_crops(  # noqa: PLR0913
    reused_raw: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    reuse_dir: Path,
    expected_crops_sha: str | None,
    cur_crops_sha: str,
    coords_by_gid: Mapping[str, Sequence[tuple[int, int]]],
    crop_boxes_by_gid: Mapping[
        str, Sequence[tuple[float, float, float, float]]
    ],
) -> None:
    if set(reused_raw) != set(coords_by_gid) or any(
        len(reused_raw[g]) != len(coords_by_gid[g]) for g in coords_by_gid
    ):
        msg = "reused predictions piece/crop counts mismatch extracted crops"
        raise StopConditionError(msg)
    if expected_crops_sha is not None:
        if expected_crops_sha != cur_crops_sha:
            msg = "reused predictions blind_crops_sha256 mismatch"
            raise StopConditionError(msg)
        return
    sidecar_p = reuse_dir / "logs" / "w7-sidecar.jsonl"
    seen_boxes: dict[tuple[str, int], tuple[int, tuple[float, ...]]] = {}
    for ln in sidecar_p.read_text(encoding="utf-8").splitlines():
        if not ln:
            continue
        row = json.loads(ln)
        pg_val = row.get("page_index")
        sys_val = row.get("system_index")
        bbox_val = row.get("page_system_bbox_px")
        if (
            type(pg_val) is not int
            or type(sys_val) is not int
            or not isinstance(bbox_val, list)
            or len(bbox_val) != 4  # noqa: PLR2004
            or any(
                not isinstance(x, (int, float)) or isinstance(x, bool)
                for x in bbox_val
            )
        ):
            msg = "malformed crop layout row in reused w7-sidecar.jsonl"
            raise StopConditionError(msg)
        key = (str(row["sample_or_piece_id"]), sys_val)
        cur_val = (pg_val, tuple(float(x) for x in bbox_val))
        if key in seen_boxes and seen_boxes[key] != cur_val:
            msg = "conflicting crop layout rows in reused w7-sidecar.jsonl"
            raise StopConditionError(msg)
        seen_boxes[key] = cur_val
    expected_boxes = {
        (gid, idx): (pg, tuple(float(x) for x in box))
        for gid in coords_by_gid
        for idx, ((pg, _), box) in enumerate(
            zip(coords_by_gid[gid], crop_boxes_by_gid[gid], strict=True)
        )
    }
    if set(seen_boxes) != set(expected_boxes) or any(
        seen_boxes[k][0] != expected_boxes[k][0]
        or any(
            not math.isclose(a, b, rel_tol=0.0, abs_tol=1e-6)
            for a, b in zip(seen_boxes[k][1], expected_boxes[k][1], strict=True)
        )
        for k in expected_boxes
    ):
        msg = "reused predictions crop layout/bboxes mismatch w7-sidecar.jsonl"
        raise StopConditionError(msg)


def _build_clean_primary_blind_for_routing(  # noqa: PLR0913
    sys_by_gid: Mapping[str, Sequence[SystemDecodeResult]],
    *,
    salvage_assemblies: Mapping[str, SystemCropAssemblyResult],
    coords_by_gid: Mapping[str, Sequence[tuple[int, int]]],
    draft_xml_by_gid: Mapping[str, str],
    cal_by_gid: Mapping[str, Calibrator],
    salvage_blind_measures: Sequence[stats.BlindDraftMeasure],
    salvage_aligned: Mapping[str, set[int]],
) -> tuple[list[stats.BlindDraftMeasure], dict[str, set[int]]]:
    """Build hole-free primary blind measures for two-reader routing."""
    salv_map = {(m.gold_id, m.draft_ordinal): m for m in salvage_blind_measures}
    out_measures: list[stats.BlindDraftMeasure] = []
    out_aligned: dict[str, set[int]] = {}
    for gid in sorted(draft_xml_by_gid):
        sys_list = sys_by_gid[gid]
        salv_asm = salvage_assemblies[gid]
        clean_asm, _, _ = system_results_to_segmented_assembly(
            coords_by_gid.get(gid, []),
            sys_list,
            allow_review_markers=False,
        )
        clean_asm = replace(
            clean_asm,
            review_slots_by_crop=salv_asm.review_slots_by_crop,
            crop_total_bars={
                **clean_asm.crop_total_bars,
                **salv_asm.crop_total_bars,
            },
        )
        cal_clean = _apply_oof_calibrator(clean_asm, cal_by_gid[gid])
        _, c_ms, c_ords = rank_blind_draft_windowed(
            gid,
            cal_clean,
            blind_coords=coords_by_gid.get(gid, []),
            draft_xml=draft_xml_by_gid[gid],
            include_layer1_disagreements=True,
        )
        s_ords = salvage_aligned.get(gid, set())
        out_aligned[gid] = set(c_ords) | set(s_ords)
        for m in c_ms:
            in_salv_bar = (
                m.draft_ordinal in s_ords
                and salv_map[(gid, m.draft_ordinal)].salvaged_only
            )
            if (m.draft_ordinal in c_ords and not in_salv_bar) or (
                m.draft_ordinal not in s_ords
            ):
                out_measures.append(m)
            else:
                out_measures.append(salv_map[(gid, m.draft_ordinal)])
    return out_measures, out_aligned


def _strict_report_bool(
    mapping: Mapping[str, Any], key: str, *, default: bool = False
) -> bool:
    if key not in mapping:
        return default
    val = mapping[key]
    if type(val) is not bool:
        msg = f"non-boolean {key!r} flag in W8 report/preregistration"
        raise StopConditionError(msg)
    return val


def write_w8_pilot_final_preregistration(  # noqa: PLR0913
    output_path: Path,
    *,
    qualifying_eval_dir: Path,
    arma_production_checkpoint: Path,
    armb_production_checkpoint: Path | None,
    production_train_dir: Path | None = None,
    armb_oof_calibrator: Mapping[str, Any] | None = None,
    req012_manifest_path: Path,
    s0_overlay_qa_path: Path,
) -> dict[str, object]:
    """Write immutable W8-pilot-final preregistration."""
    out_abs = output_path.absolute()
    check_outside_repository(out_abs)
    if out_abs.exists():
        msg = f"W8 preregistration already exists: {out_abs.name}"
        raise StopConditionError(msg)

    eval_json_p = qualifying_eval_dir / "report" / "w8-traindev-eval.json"
    cal_json_p = qualifying_eval_dir / "report" / "oof-calibrators.json"
    ev = json.loads(eval_json_p.read_text(encoding="utf-8"))
    if (
        not ev.get("qualifies_for_w8_pilot_final")
        or not ev.get("passes_g2_all_ok")
        or not ev.get("strictly_beats_w7_formal4")
    ):
        msg = "refusing W8 preregistration: candidate failed TRAIN_DEV/G2 gate"
        raise StopConditionError(msg)
    ev_salvage = _strict_report_bool(ev, "salvage_measures")
    ev_tuplet = _strict_report_bool(ev, "implicit_tuplet_recovery")
    ev_meter = _strict_report_bool(ev, "consensus_meter_recovery")
    ev_armb_salvage = _strict_report_bool(
        ev, "armb_salvage_measures", default=ev_salvage
    )
    ev_clean_routing = _strict_report_bool(ev, "clean_primary_routing")
    ev_mono_l1 = _strict_report_bool(ev, "monotonic_l1_primary_routing")
    if (
        ev_salvage != ev_tuplet
        or ev_salvage != ev_meter
        or ev_armb_salvage
        or ev_clean_routing != ev_salvage
        or not ev_mono_l1
        or ev.get("lineage_verified") is not True
        or not isinstance(ev.get("arma_blind_crops_sha256"), str)
        or not ev.get("arma_blind_crops_sha256")
        or (
            ev_salvage
            and (
                not ev.get("evaluated_armb_checkpoint_sha256")
                or not (
                    ev.get("parent_comparison_gate")
                    and cast(
                        "Mapping[str, Any]", ev["parent_comparison_gate"]
                    ).get("passes_g2_vs_parent")
                    and cast(
                        "Mapping[str, Any]", ev["parent_comparison_gate"]
                    ).get("improves_over_parent")
                )
            )
        )
    ):
        msg = "salvage-enabled W8 preregistration requires passing parent gate"
        raise StopConditionError(msg)

    arma_files = _checkpoint_files_sha256(arma_production_checkpoint.absolute())
    eval_shas = cast(
        "dict[str, dict[str, str]]", ev["evaluated_arma_checkpoints_sha256"]
    )
    recipe = cast("dict[str, Any] | None", ev.get("source_train_recipe"))
    prod_train_dir_str: str | None = None
    prod_train_sha: str | None = None
    if recipe is None or recipe.get("mode") != "flywheel_4fold":
        if any(m != arma_files for m in eval_shas.values()):
            msg = "single-checkpoint winner SHA-256 mismatch vs qualifying eval"
            raise StopConditionError(msg)
        lineage_mode = "direct_single_checkpoint"
    else:
        if production_train_dir is None:
            msg = "4-fold winner requires matching --production-train-dir"
            raise StopConditionError(msg)
        fw_sum_p = production_train_dir / "flywheel-summary.json"
        fw_sum = json.loads(fw_sum_p.read_text(encoding="utf-8"))
        _verify_production_refit_matches_recipe(fw_sum, recipe, arma_files)
        lineage_mode = "full_traindev_production_refit"
        prod_train_dir_str = str(production_train_dir.absolute())
        prod_train_sha = sha256_file(fw_sum_p)

    armb_files = (
        _checkpoint_files_sha256(armb_production_checkpoint.absolute())
        if armb_production_checkpoint is not None
        else None
    )
    if armb_files != ev.get("evaluated_armb_checkpoint_sha256"):
        msg = "armb_production_checkpoint mismatches evaluated Arm B"
        raise StopConditionError(msg)

    cal_obj = json.loads(cal_json_p.read_text(encoding="utf-8"))
    payload: dict[str, object] = {
        "schema": "omr-w8-pilot-final-preregistration-v1",
        "purpose": "W8-pilot-final",
        "lineage_mode": lineage_mode,
        "qualifying_eval_dir": str(qualifying_eval_dir.absolute()),
        "qualifying_eval_run_id": ev["run_id"],
        "qualifying_eval_sha256": sha256_file(eval_json_p),
        "production_train_dir": prod_train_dir_str,
        "production_train_summary_sha256": prod_train_sha,
        "arma_checkpoint": str(arma_production_checkpoint.absolute()),
        "arma_checkpoint_files_sha256": arma_files,
        "armb_checkpoint": (
            str(armb_production_checkpoint.absolute())
            if armb_production_checkpoint is not None
            else None
        ),
        "armb_checkpoint_files_sha256": armb_files,
        "arma_production_calibrator": cal_obj["production_oof_calibrator"],
        "armb_production_calibrator": armb_oof_calibrator
        or asdict(
            Calibrator("platt", "insufficient_support", 1262, 1262, None, 0.0)
        ),
        "max_measure_tokens": int(ev["max_measure_tokens"]),
        "max_system_tokens": int(ev["max_system_tokens"]),
        "num_beams": int(ev["num_beams"]),
        "salvage_measures": ev_salvage,
        "armb_salvage_measures": False,
        "clean_primary_routing": ev_clean_routing,
        "monotonic_l1_primary_routing": True,
        "implicit_tuplet_recovery": ev_tuplet,
        "consensus_meter_recovery": ev_meter,
        "resume_after_gap": True,
        "g2_recall_vs_w7_formal4": ev["g2_recall_vs_w7_formal4"],
        "req012_manifest_sha256": sha256_file(req012_manifest_path),
        "s0_overlay_qa_sha256": sha256_file(s0_overlay_qa_path),
    }
    _write_once_json(out_abs, payload)
    return payload


def run_w8_pilot_final_test(  # noqa: C901, PLR0912, PLR0913, PLR0915
    downloads_dir: Path,
    run_dir: Path,
    *,
    preregistration_path: Path,
    w2_s0_run_dir: Path,
    immich_dir: Path,
    desk_study_dir: Path,
    req012_manifest_path: Path,
    gold_cache_dir: Path | None = None,
    formal: bool = True,
    tiny_fixture: bool = False,
    python_override: Path | None = None,
    namespace_prefix: Sequence[str] = ("unshare", "-rn", "--"),
) -> dict[str, object]:
    """Execute single gated W8-pilot-final TEST pass (touch 2/3)."""
    downloads = downloads_dir.absolute()
    run = run_dir.absolute()
    runs = check_w6_runs_root(downloads, run.parent)
    if not run.name.startswith("w8-") or run.exists():
        msg = f"invalid or existing W8 TEST run_dir: {run.name}"
        raise StopConditionError(msg)
    s0_dir = w2_s0_run_dir.absolute()
    check_outside_repository(
        downloads,
        run,
        preregistration_path,
        s0_dir,
        immich_dir,
        desk_study_dir,
        req012_manifest_path,
    )
    src = source_state(run_git)
    if formal and not tiny_fixture and src["dirty"]:
        msg = "formal W8-pilot-final TEST pass requires a clean git tree"
        raise StopConditionError(msg)
    if not tiny_fixture:
        verify_all_ten_w1_to_w7_ledgers(downloads, allow_w8_pilot_touch=False)
        verify_w8_gpu_venv_ready(downloads)
    gpu_py = (
        python_override
        if python_override is not None
        else venv_python_path(downloads / "w8-gpu-venv")
    )

    prereg_abs = preregistration_path.absolute()
    prereg_raw = prereg_abs.read_bytes()
    prereg_sha = hashlib.sha256(prereg_raw).hexdigest()
    prereg = json.loads(prereg_raw.decode("utf-8"))
    if (
        prereg.get("schema") != "omr-w8-pilot-final-preregistration-v1"
        or prereg.get("purpose") != "W8-pilot-final"
    ):
        msg = "invalid W8-pilot-final preregistration schema or purpose"
        raise StopConditionError(msg)

    # Re-verify qualifying TRAIN_DEV report, lineage & checkpoints pre-lease
    qual_eval_p = (
        Path(str(prereg["qualifying_eval_dir"]))
        / "report"
        / "w8-traindev-eval.json"
    )
    if sha256_file(qual_eval_p) != prereg["qualifying_eval_sha256"]:
        msg = "qualifying W8 TRAIN_DEV report drifted before Pilot.Issue"
        raise StopConditionError(msg)
    qual_ev = json.loads(qual_eval_p.read_text(encoding="utf-8"))
    qual_salvage = _strict_report_bool(qual_ev, "salvage_measures")
    qual_tuplet = _strict_report_bool(qual_ev, "implicit_tuplet_recovery")
    qual_meter = _strict_report_bool(qual_ev, "consensus_meter_recovery")
    qual_armb_salvage = _strict_report_bool(
        qual_ev, "armb_salvage_measures", default=qual_salvage
    )
    qual_clean_routing = _strict_report_bool(qual_ev, "clean_primary_routing")
    qual_mono_l1 = _strict_report_bool(qual_ev, "monotonic_l1_primary_routing")
    if (
        not qual_ev.get("qualifies_for_w8_pilot_final")
        or not qual_ev.get("passes_g2_all_ok")
        or not qual_ev.get("strictly_beats_w7_formal4")
        or qual_ev.get("lineage_verified") is not True
        or not qual_mono_l1
        or prereg.get("monotonic_l1_primary_routing") is not True
        or not isinstance(qual_ev.get("arma_blind_crops_sha256"), str)
        or not qual_ev.get("arma_blind_crops_sha256")
        or prereg.get("max_measure_tokens") != qual_ev.get("max_measure_tokens")
        or prereg.get("max_system_tokens") != qual_ev.get("max_system_tokens")
        or prereg.get("num_beams") != qual_ev.get("num_beams")
        or type(prereg.get("salvage_measures")) is not bool
        or type(prereg.get("implicit_tuplet_recovery")) is not bool
        or type(prereg.get("consensus_meter_recovery")) is not bool
        or prereg.get("armb_salvage_measures") is not False
        or type(prereg.get("clean_primary_routing")) is not bool
        or qual_armb_salvage
        or prereg.get("salvage_measures") is not qual_salvage
        or prereg.get("implicit_tuplet_recovery") is not qual_tuplet
        or prereg.get("consensus_meter_recovery") is not qual_meter
        or prereg.get("clean_primary_routing") is not qual_clean_routing
        or prereg.get("implicit_tuplet_recovery")
        is not prereg.get("salvage_measures")
        or prereg.get("consensus_meter_recovery")
        is not prereg.get("salvage_measures")
        or prereg.get("clean_primary_routing")
        is not prereg.get("salvage_measures")
        or prereg.get("armb_checkpoint_files_sha256")
        != qual_ev.get("evaluated_armb_checkpoint_sha256")
    ):
        msg = "preregistration settings or Arm B config mismatch vs eval report"
        raise StopConditionError(msg)

    arma_ckpt = Path(str(prereg["arma_checkpoint"]))
    arma_files = _checkpoint_files_sha256(arma_ckpt)
    if arma_files != prereg["arma_checkpoint_files_sha256"]:
        msg = "preregistered Arm A checkpoint drifted before Pilot.Issue"
        raise StopConditionError(msg)
    qual_recipe = cast(
        "dict[str, Any] | None", qual_ev.get("source_train_recipe")
    )
    if prereg.get("lineage_mode") == "direct_single_checkpoint":
        if (
            qual_recipe is not None
            and qual_recipe.get("mode") == "flywheel_4fold"
        ):
            msg = "flywheel_4fold winner cannot use direct_single_checkpoint"
            raise StopConditionError(msg)
        eval_shas = cast(
            "dict[str, dict[str, str]]",
            qual_ev["evaluated_arma_checkpoints_sha256"],
        )
        if any(m != arma_files for m in eval_shas.values()):
            msg = "direct_single_checkpoint SHA-256 mismatch vs qualifying eval"
            raise StopConditionError(msg)
    elif prereg.get("lineage_mode") == "full_traindev_production_refit":
        p_dir = Path(str(prereg["production_train_dir"]))
        fw_p = p_dir / "flywheel-summary.json"
        if sha256_file(fw_p) != prereg.get("production_train_summary_sha256"):
            msg = "production_train_summary_sha256 drifted before Pilot.Issue"
            raise StopConditionError(msg)
        fw_s = json.loads(fw_p.read_text(encoding="utf-8"))
        _verify_production_refit_matches_recipe(fw_s, qual_recipe, arma_files)
    else:
        msg = f"unsupported lineage_mode: {prereg.get('lineage_mode')}"
        raise StopConditionError(msg)

    armb_ckpt_raw = prereg.get("armb_checkpoint")
    armb_ckpt = Path(str(armb_ckpt_raw)) if armb_ckpt_raw else None
    if (
        armb_ckpt is not None
        and _checkpoint_files_sha256(armb_ckpt)
        != prereg["armb_checkpoint_files_sha256"]
    ):
        msg = "preregistered Arm B checkpoint drifted before Pilot.Issue"
        raise StopConditionError(msg)

    # Pre-reservation metadata & stat-only check (0 TEST reads before lease)
    s0_pub_path = s0_dir / "report" / "s0-public.json"
    s0_manifest_path = s0_dir / "alignment" / "manifest.json"
    s0_overlay_qa_path = s0_dir / "alignment" / "overlay-qa.json"
    if (
        sha256_file(req012_manifest_path) != prereg["req012_manifest_sha256"]
        or sha256_file(s0_overlay_qa_path) != prereg["s0_overlay_qa_sha256"]
    ):
        msg = "req012 or overlay-qa SHA-256 mismatch vs W8 preregistration"
        raise StopConditionError(msg)
    s0_pub = json.loads(s0_pub_path.read_text("utf-8"))
    s0_second_reader = s0_pub["splits"]["TEST"]["second_reader"]
    pre_manifest = json.loads(s0_manifest_path.read_text("utf-8"))
    pre_overlay_qa = json.loads(s0_overlay_qa_path.read_text("utf-8"))
    all_pieces = _validate_s0_overlay_qa_metadata(pre_manifest, pre_overlay_qa)
    test_pieces = [p for p in all_pieces if p["split"] == "TEST"]
    if {str(p["gold_id"]) for p in test_pieces} != _TEST_GOLD_IDS:
        msg = "TEST piece set differs from frozen 7-piece TEST"
        raise StopConditionError(msg)
    measure_counts_all = {
        str(p["gold_id"]): int(p["measure_count"]) for p in all_pieces
    }
    _, req012_post_by_m = _load_and_verify_req012_manifest(
        req012_manifest_path, measure_counts_all, formal=formal
    )
    ws_map = {
        int(p["number"]): str(p["workspace"])
        for p in json.loads(
            (immich_dir / "batch-status.json").read_text("utf-8")
        )["pieces"]
    }
    base_dir = downloads.parent
    stat_accepted: dict[str, list[Path]] = {}
    stat_draft: dict[str, list[Path]] = {}
    for pm in sorted(test_pieces, key=lambda x: str(x["gold_id"])):
        gid = str(pm["gold_id"])
        stat_accepted[gid] = _locate_private_xml_stat_only(
            str(pm["accepted_xml_path"]),
            gid,
            "accepted",
            base=base_dir,
            gold_cache_dir=gold_cache_dir,
            immich_dir=immich_dir,
            ws_map=ws_map,
        )
        stat_draft[gid] = _locate_private_xml_stat_only(
            str(pm["initial_draft_path"]),
            gid,
            "draft",
            base=base_dir,
            gold_cache_dir=gold_cache_dir,
            immich_dir=immich_dir,
            ws_map=ws_map,
        )
        for pg_rec in pm["pages"]:
            pg_i = int(pg_rec["page_index"])
            if not (s0_dir / "pages" / f"{gid}-p{pg_i:02d}.png").is_file():
                msg = f"missing TEST page PNG before lease: {gid}-p{pg_i:02d}"
                raise StopConditionError(msg)

    weights_comb_sha = hashlib.sha256(
        json.dumps(
            {
                "arma": prereg["arma_checkpoint_files_sha256"],
                "armb": prereg["armb_checkpoint_files_sha256"],
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    # Check CUDA VRAM & 60 GB disk ceiling under worker/disk locks pre-lease
    with active_worker_lease_lock(downloads) as worker_lock_fd:
        if formal and not tiny_fixture:
            _optimal_gpu_infer_workers(
                gpu_py, tiny_fixture=False, max_shards=1, require_gpu=True
            )
        with _exclusive_file_lock(downloads / W8_DISK_LOCK_NAME):
            if (
                w8_disk_bytes(runs) + W8_RUN_SCRATCH_HEADROOM_BYTES
                > W8_DISK_CAP_BYTES
            ):
                msg = "W8 60 GB disk cap would be exceeded before Pilot.Issue"
                raise StopConditionError(msg)
            res_id = issue_authoritative_pilot_test_lease(
                downloads,
                run_ledger_path=downloads / W8_RUN_LEDGER_NAME,
                run_id=run.name,
                git_commit=str(src["commit"]),
                code_tree_sha256=str(src["tree"]),
                reader_id="w8-flywheel-qwen35-2b+monkeyocrv2s",
                reader_sha256=str(src["tree"]),
                weights_sha256=weights_comb_sha,
                command=["run-w8-pilot-final", "--run-dir", run.name],
                purpose="W8-pilot-final",
                preregistration_sha256=prereg_sha,
                piece_count=7,
                expected_spent_pilot=1,
                max_target_pilot_starts=1,
            )
        status: Literal["completed", "failed", "aborted"] = "failed"
        worker_unreaped = False
        scratch = run / "scratch"
        write_budget = W7WriteBudget(
            allowance_bytes=W8_RUN_SCRATCH_HEADROOM_BYTES
        )
        try:
            run.mkdir(parents=True, exist_ok=False)
            manifest, _ = verify_approved_overlays(s0_dir)
            test_pieces = [
                p for p in manifest["pieces"] if p["split"] == "TEST"
            ]

            # Blind phase: read ONLY draft XML & page PNGs
            draft_paths: dict[str, Path] = {}
            draft_xml_by_gid: dict[str, str] = {}
            page_items: list[tuple[str, int, bytes]] = []
            for pm in sorted(test_pieces, key=lambda x: str(x["gold_id"])):
                gid = str(pm["gold_id"])
                drf_p = _select_matching_xml(
                    stat_draft[gid],
                    str(pm["initial_draft_sha256"]),
                    gid=gid,
                    kind="draft",
                )
                draft_paths[gid] = drf_p
                draft_xml_by_gid[gid] = drf_p.read_text(encoding="utf-8")
                for pg_rec in pm["pages"]:
                    pg_i = int(pg_rec["page_index"])
                    pg_p = s0_dir / "pages" / f"{gid}-p{pg_i:02d}.png"
                    page_items.append((gid, pg_i, pg_p.read_bytes()))

            blind_by_gid, coords_by_gid, _, worker_pieces = (
                _extract_blind_crops_into_scratch(
                    page_items, scratch / "blind_crops", write_budget, run
                )
            )
            use_salvage = bool(prereg.get("salvage_measures", False))
            raw_sys_by_arm: dict[str, dict[str, list[SystemDecodeResult]]] = {}
            raw_sys_by_arm["arma_resumed"] = _decode_arm_across_folds(
                arm="arm-a",
                fold_checkpoints=dict.fromkeys(range(4), arma_ckpt),
                worker_pieces=worker_pieces,
                gpu_py=gpu_py,
                downloads=downloads,
                scratch=scratch,
                run_root=run,
                write_budget=write_budget,
                worker_lock_fd=worker_lock_fd,
                max_measure_tokens=int(prereg["max_measure_tokens"]),
                max_system_tokens=int(prereg["max_system_tokens"]),
                num_beams=int(prereg["num_beams"]),
                salvage_measures=use_salvage,
                tiny_fixture=tiny_fixture,
                namespace_prefix=namespace_prefix,
            )
            if armb_ckpt is not None:
                raw_sys_by_arm["armb_resumed"] = _decode_arm_across_folds(
                    arm="arm-b",
                    fold_checkpoints=dict.fromkeys(range(4), armb_ckpt),
                    worker_pieces=worker_pieces,
                    gpu_py=gpu_py,
                    downloads=downloads,
                    scratch=scratch,
                    run_root=run,
                    write_budget=write_budget,
                    worker_lock_fd=worker_lock_fd,
                    max_measure_tokens=int(prereg["max_measure_tokens"]),
                    max_system_tokens=int(prereg["max_system_tokens"]),
                    num_beams=int(prereg["num_beams"]),
                    salvage_measures=False,
                    tiny_fixture=tiny_fixture,
                    namespace_prefix=namespace_prefix,
                )

            def _to_cal(c_json: Mapping[str, Any]) -> Calibrator:
                return Calibrator(
                    method=cast(
                        "Literal['platt', 'temperature']", c_json["method"]
                    ),
                    status=cast(
                        "Literal['fit', 'insufficient_support']",
                        c_json["status"],
                    ),
                    error_instances=int(c_json["error_instances"]),
                    fit_instances=int(c_json["fit_instances"]),
                    slope=(
                        float(c_json["slope"])
                        if c_json.get("slope") is not None
                        else None
                    ),
                    intercept=float(c_json.get("intercept", 0.0)),
                )

            prod_cal_a = _to_cal(
                cast("Mapping[str, Any]", prereg["arma_production_calibrator"])
            )
            prod_cal_b = _to_cal(
                cast("Mapping[str, Any]", prereg["armb_production_calibrator"])
            )

            # FreezeFlags & persist frozen-blind-flags.json pre-Reveal
            assemblies_by_arm: dict[
                str, dict[str, SystemCropAssemblyResult]
            ] = {}
            cal_assemblies_by_arm: dict[
                str, dict[str, SystemCropAssemblyResult]
            ] = {}
            blind_measures_by_arm: dict[str, list[stats.BlindDraftMeasure]] = {}
            aligned_draft_by_arm: dict[str, dict[str, set[int]]] = {}
            flags_by_arm: dict[str, dict[str, set[tuple[str, int]]]] = {}

            for arm_key, sys_map in raw_sys_by_arm.items():
                p_cal = prod_cal_a if arm_key.startswith("arma") else prod_cal_b
                assemblies_by_arm[arm_key] = {}
                cal_assemblies_by_arm[arm_key] = {}
                b_list: list[stats.BlindDraftMeasure] = []
                al_map: dict[str, set[int]] = {}
                allow_rev_t = use_salvage and arm_key.startswith("arma")
                for gid in sorted(draft_xml_by_gid):
                    asm, _, _ = system_results_to_segmented_assembly(
                        coords_by_gid.get(gid, []),
                        sys_map[gid],
                        allow_review_markers=allow_rev_t,
                    )
                    cal_asm = _apply_oof_calibrator(asm, p_cal)
                    assemblies_by_arm[arm_key][gid] = asm
                    cal_assemblies_by_arm[arm_key][gid] = cal_asm
                    _, b_ms, al_ords = rank_blind_draft_windowed(
                        gid,
                        cal_asm,
                        blind_coords=coords_by_gid.get(gid, []),
                        draft_xml=draft_xml_by_gid[gid],
                        include_layer1_disagreements=arm_key.startswith("arma"),
                    )
                    b_list.extend(b_ms)
                    al_map[gid] = al_ords
                blind_measures_by_arm[arm_key] = b_list
                aligned_draft_by_arm[arm_key] = al_map
                flags_by_arm[arm_key] = stats.rank_second_reader_flags(b_list)

            if (
                "arma_resumed" in raw_sys_by_arm
                and "armb_resumed" in raw_sys_by_arm
            ):
                prim_m_rt, prim_al_rt = (
                    _build_clean_primary_blind_for_routing(
                        raw_sys_by_arm["arma_resumed"],
                        salvage_assemblies=assemblies_by_arm["arma_resumed"],
                        coords_by_gid=coords_by_gid,
                        draft_xml_by_gid=draft_xml_by_gid,
                        cal_by_gid=dict.fromkeys(draft_xml_by_gid, prod_cal_a),
                        salvage_blind_measures=blind_measures_by_arm[
                            "arma_resumed"
                        ],
                        salvage_aligned=aligned_draft_by_arm["arma_resumed"],
                    )
                    if use_salvage
                    else (
                        blind_measures_by_arm["arma_resumed"],
                        aligned_draft_by_arm["arma_resumed"],
                    )
                )
                routed_m, union_m = combine_two_reader_blind_measures(
                    prim_m_rt,
                    blind_measures_by_arm["armb_resumed"],
                    primary_aligned=prim_al_rt,
                    complement_aligned=aligned_draft_by_arm["armb_resumed"],
                )
                flags_by_arm["multi_routed_arma_then_armb"] = (
                    stats.rank_second_reader_flags(routed_m)
                )
                flags_by_arm["multi_union_max_risk"] = (
                    stats.rank_second_reader_flags(union_m)
                )

            freeze_bytes = (
                json.dumps(
                    {
                        k: {
                            bud: sorted([g, m] for g, m in fset)
                            for bud, fset in v.items()
                        }
                        for k, v in sorted(flags_by_arm.items())
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                )
                + "\n"
            ).encode("utf-8")
            freeze_sha = hashlib.sha256(freeze_bytes).hexdigest()
            write_budget.write_bytes(
                run / "frozen-blind-flags.json", freeze_bytes, run
            )

            # Reveal TEST accepted XMLs AFTER sealing frozen-blind-flags.json
            layer1_all = frozenset(stats.LAYER1_CATEGORIES)
            pm_by_gid = {str(p["gold_id"]): p for p in test_pieces}
            accepted_paths: dict[str, Path] = {}
            draft_scores_test: dict[str, PredictionScore] = {}
            indep_draft_counts: dict[str, int] = {}
            draft_tables_conv: dict[str, stats.PieceMeasureTable] = {}
            draft_tables_all: dict[str, stats.PieceMeasureTable] = {}
            oracle_by_gid: dict[str, dict[int, list[Any]]] = {}
            accepted_by_gid: dict[str, str] = {}

            for gid in sorted(pm_by_gid):
                pm = pm_by_gid[gid]
                acc_p = _select_matching_xml(
                    stat_accepted[gid],
                    str(pm["accepted_xml_sha256"]),
                    gid=gid,
                    kind="accepted",
                )
                accepted_paths[gid] = acc_p
                acc_xml = acc_p.read_text(encoding="utf-8")
                accepted_by_gid[gid] = acc_xml
                oracle_by_gid[gid] = _oracle_partition(
                    pm, set(blind_by_gid.get(gid, {}).keys())
                )
                d_sc = score_prediction(draft_xml_by_gid[gid], acc_xml)
                draft_scores_test[gid] = d_sc
                indep_draft_counts[gid] = max(1, d_sc.cand_measure_count)
                draft_tables_conv[gid] = _piece_table_from_score(
                    pm, d_sc, l1_converged_only=True
                )
                draft_tables_all[gid] = _piece_table_from_score(
                    pm, d_sc, l1_converged_only=False
                )

            aggregate_arms: dict[str, object] = {}
            tables_conv_by_arm: dict[str, list[stats.PieceMeasureTable]] = {}
            tables_all_by_arm: dict[str, list[stats.PieceMeasureTable]] = {}
            for arm_key, sys_map in raw_sys_by_arm.items():
                t_conv_list: list[stats.PieceMeasureTable] = []
                t_all_list: list[stats.PieceMeasureTable] = []
                abs_cnt: Counter[str] = Counter()
                valid_sys = 0
                emit_sys = 0
                for gid in sorted(pm_by_gid):
                    asm = assemblies_by_arm[arm_key][gid]
                    for sr in sys_map[gid]:
                        emit_sys += 1
                        if sr.valid:
                            valid_sys += 1
                        elif sr.abstention_reason:
                            abs_cnt[sr.abstention_reason] += 1
                    boxes_g = {
                        pg: [
                            (sl, (b[0], b[1], b[2], b[3], 2)) for sl, b in plist
                        ]
                        for pg, plist in blind_by_gid.get(gid, {}).items()
                    }
                    allowed, forbidden, _ = partition_oracle_systems(
                        boxes_g, oracle_by_gid[gid], asm
                    )
                    c_sc = score_prediction(
                        asm.xml_text,
                        accepted_by_gid[gid],
                        forbidden_ref_ordinals=forbidden,
                        allowed_ref_ordinals_by_cand=allowed,
                    )
                    tc = _piece_table_from_score(
                        pm_by_gid[gid], c_sc, l1_converged_only=True
                    )
                    ta = _piece_table_from_score(
                        pm_by_gid[gid], c_sc, l1_converged_only=False
                    )
                    t_conv_list.append(
                        replace(
                            tc,
                            layer1_errors=tuple(
                                layer1_all if i in forbidden else errs
                                for i, errs in enumerate(tc.layer1_errors, 1)
                            ),
                        )
                    )
                    t_all_list.append(
                        replace(
                            ta,
                            layer1_errors=tuple(
                                layer1_all if i in forbidden else errs
                                for i, errs in enumerate(ta.layer1_errors, 1)
                            ),
                        )
                    )
                tables_conv_by_arm[arm_key] = t_conv_list
                tables_all_by_arm[arm_key] = t_all_list
                conv_r = stats.overall_rate(t_conv_list)
                all_r = stats.overall_rate(t_all_list)
                aggregate_arms[arm_key] = {
                    "emitted_systems": emit_sys,
                    "valid_systems": valid_sys,
                    "abstention_counts": dict(sorted(abs_cnt.items())),
                    "pooled_layer1_converged": conv_r,
                    "pooled_layer1_all": all_r,
                    "zero_error_l1_measures_converged": int(
                        conv_r[2] - conv_r[1]
                    ),
                    "zero_error_l1_measures_all": int(all_r[2] - all_r[1]),
                    "second_reader_converged": _evaluate_second_reader_recall(
                        gids=sorted(pm_by_gid),
                        d_list=list(draft_tables_conv.values()),
                        c_list=t_conv_list,
                        draft_scores=draft_scores_test,
                        indep_draft_counts=indep_draft_counts,
                        flags=flags_by_arm[arm_key],
                        survivor_anchors=set(),
                        survivor_spans=set(),
                    ),
                    "second_reader_all": _evaluate_second_reader_recall(
                        gids=sorted(pm_by_gid),
                        d_list=list(draft_tables_all.values()),
                        c_list=t_all_list,
                        draft_scores=draft_scores_test,
                        indep_draft_counts=indep_draft_counts,
                        flags=flags_by_arm[arm_key],
                        survivor_anchors=set(),
                        survivor_spans=set(),
                    ),
                }

            multi_test: dict[str, object] = {}
            if (
                "arma_resumed" in tables_conv_by_arm
                and "armb_resumed" in tables_conv_by_arm
            ):
                u_conv = [
                    replace(
                        ta,
                        layer1_errors=tuple(
                            ea & eb
                            for ea, eb in zip(
                                ta.layer1_errors, tb.layer1_errors, strict=True
                            )
                        ),
                    )
                    for ta, tb in zip(
                        tables_conv_by_arm["arma_resumed"],
                        tables_conv_by_arm["armb_resumed"],
                        strict=True,
                    )
                ]
                u_all = [
                    replace(
                        ta,
                        layer1_errors=tuple(
                            ea & eb
                            for ea, eb in zip(
                                ta.layer1_errors, tb.layer1_errors, strict=True
                            )
                        ),
                    )
                    for ta, tb in zip(
                        tables_all_by_arm["arma_resumed"],
                        tables_all_by_arm["armb_resumed"],
                        strict=True,
                    )
                ]
                for m_key in (
                    "multi_routed_arma_then_armb",
                    "multi_union_max_risk",
                ):
                    sr_t_conv = _evaluate_second_reader_recall(
                        gids=sorted(pm_by_gid),
                        d_list=list(draft_tables_conv.values()),
                        c_list=u_conv,
                        draft_scores=draft_scores_test,
                        indep_draft_counts=indep_draft_counts,
                        flags=flags_by_arm[m_key],
                        survivor_anchors=set(),
                        survivor_spans=set(),
                    )
                    sr_t_all = _evaluate_second_reader_recall(
                        gids=sorted(pm_by_gid),
                        d_list=list(draft_tables_all.values()),
                        c_list=u_all,
                        draft_scores=draft_scores_test,
                        indep_draft_counts=indep_draft_counts,
                        flags=flags_by_arm[m_key],
                        survivor_anchors=set(),
                        survivor_spans=set(),
                    )
                    multi_test[m_key] = {
                        "second_reader_converged": sr_t_conv,
                        "second_reader_all": sr_t_all,
                    }

            # Verify post-run private XML immutability
            for gid in sorted(pm_by_gid):
                pm = pm_by_gid[gid]
                if (
                    sha256_file(accepted_paths[gid])
                    != pm["accepted_xml_sha256"]
                    or sha256_file(draft_paths[gid])
                    != pm["initial_draft_sha256"]
                ):
                    msg = f"private TEST XML mutated during run: {gid}"
                    raise StopConditionError(msg)

            _ = req012_post_by_m
            public_summary = {
                "schema": "omr-w8-pilot-final-public-v1",
                "purpose": "W8-pilot-final",
                "pilot_touch_index": 2,
                "remaining_pilot_touches": copista.MAX_PILOT_TEST_TOUCHES - 2,
                "git_commit": src["commit"],
                "preregistration_sha256": prereg_sha,
                "frozen_flags_before_reveal_sha256": freeze_sha,
                "test_piece_count": 7,
                "aggregate_arms": aggregate_arms,
                "aggregate_multi_reader": multi_test,
                "s0_copista_second_reader_baseline": s0_second_reader,
            }
            pub_text = (
                scrub_paths(
                    json.dumps(public_summary, indent=2, sort_keys=True)
                )
                + "\n"
            )
            dyn_private = {
                *private_strings(Confinement.create(run, downloads)),
                *(str(ws) for ws in ws_map.values()),
            }
            if scan(pub_text, dyn_private):
                msg = "privacy.scan rejected W8-pilot-final public summary"
                raise StopConditionError(msg)
            write_budget.write_text_atomic(
                run / "report" / "w8-pilot-final-public.json", pub_text, run
            )
            status = "completed"
        except WorkerUnreapedError:
            worker_unreaped = True
            raise
        else:
            return public_summary
        finally:
            if not worker_unreaped:
                shutil.rmtree(scratch, ignore_errors=True)
                settle_w8_run(
                    downloads,
                    reservation_id=res_id,
                    status=status,
                    runs_parent=runs,
                )
