"""W7 carry-decoupled segment assembly, blind draft alignment and runner."""

from __future__ import annotations

import hashlib
import io
import json
import math
import os
import re
import shutil
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import asdict, replace
from fractions import Fraction
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Literal, cast

from PIL import Image

from sheet_music_omr.assembly import AssemblyStatus, assemble
from sheet_music_omr.comparison import ProtocolDefectError, ScoreParseError
from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.edition import (
    prune_segment_cut_tails,
    split_segment_around_review_markers,
)
from sheet_music_omr.evaluation import stats, w5_detectors
from sheet_music_omr.evaluation.alignment import (
    atomic_write_text,
    check_no_symlink_under,
    venv_python_path,
)
from sheet_music_omr.evaluation.cli import (
    DISCREPANCY_SCHEMA,
    _build_discrepancy_log_rows,
    _evaluate_second_reader_recall,
    _piece_table_from_score,
    _validate_discrepancy_row,
)
from sheet_music_omr.evaluation.scorer import PredictionScore, score_prediction
from sheet_music_omr.evaluation.xml_merge import (
    CandidateNormalizationError,
    SystemCropAssemblyResult,
    concat_system_predictions,
    validate_candidate_score,
)
from sheet_music_omr.harness.privacy import scrub_paths
from sheet_music_omr.harness.records import (
    check_outside_repository,
    run_git,
    source_state,
)
from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.harness.systems import system_starts
from sheet_music_omr.model import CarryState, FromOption, SystemDocument
from sheet_music_omr.musicxml_forward import (
    ReviewRequiredError,
    to_musicxml_text,
)
from sheet_music_omr.musicxml_reverse import MusicXmlError
from sheet_music_omr.parser import parse_document
from sheet_music_omr.review import review_markers
from sheet_music_omr.training.asset_locks import (
    TRAINDEV_GOLD_IDS,
    resolve_model_weight_lock,
)
from sheet_music_omr.training.copista_per_system import (
    WorkerUnreapedError,
    _oracle_partition,
    partition_oracle_systems,
    run_supervised_worker,
)
from sheet_music_omr.training.decoding import (
    TRAINDEV_FOLDS_4,
    AbstentionReason,
    CalibrationPrediction,
    Calibrator,
    SidecarConfidence,
    SystemDecodeResult,
    _fit_score_map,
    build_w7_sidecar_rows,
    emit_aligned_discrepancy_rows,
    fit_nested_calibrators,
    validate_w7_sidecar_row,
)
from sheet_music_omr.training.ledgers import (
    W6_OFFLINE_ENV,
    _discover_traindev_relpaths,
    check_w6_runs_root,
    open_verified_traindev_root,
)
from sheet_music_omr.training.slice_b_ledgers import (
    W6_SLICE_B_EVAL_PAGE_TIMEOUT_SECONDS,
)
from sheet_music_omr.training.slice_b_runner import (
    _REPO_TO_ARM_A_FAMILY,
    _estimate_page_staff_space_blind,
    _worker_python_cmd,
)
from sheet_music_omr.training.w7_ledgers import (
    W7WriteBudget,
    active_worker_lease_lock,
    reserve_w7_traindev_run,
    settle_w7_traindev_run,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

_FOLD_BY_GID: dict[str, int] = {
    gid: fold.fold for fold in TRAINDEV_FOLDS_4 for gid in fold.piece_ids
}
_PAGE_STEM_RE: Final = re.compile(r"^(gold-\d{2})-p(\d{2})$")

PINNED_W6_ARMA_DISC_SHA256: Final = (
    "88822c44150c458ee7147707636aedd25e244964fd8c58c0f1f9d021674b651f"
)
PINNED_W6_ARMB_DISC_SHA256: Final = (
    "a47884b9ca5278bbd8dcbdd5a286e466d4dd621d610100c6a9c77e9c93080846"
)
EXPECTED_TRAINDEV_BLIND_SUBSET_SHA256: Final = (
    "aed609ac1304cb5d51477f8640b8d21a141bad8a1e1117786daa02ef4aeb96c6"
)

FROZEN_W6_ARMA_OOF_CALIBRATORS: Final[dict[int, Calibrator]] = {
    0: Calibrator(
        "platt", "fit", 1215, 1262, 1.806862969028071, -3.4990564191671956
    ),
    1: Calibrator(
        "platt", "fit", 1270, 1309, 1.5702957324206048, -3.0177930655388714
    ),
    2: Calibrator(
        "platt", "fit", 1075, 1116, 2.153134270092555, -4.7101710627440125
    ),
    3: Calibrator(
        "platt", "fit", 1108, 1122, 1.1010492772700613, 3.7903270034366336
    ),
}
FROZEN_W6_ARMB_OOF_CALIBRATORS: Final[dict[int, Calibrator]] = {
    0: Calibrator("platt", "insufficient_support", 1262, 1262, None, 0.0),
    1: Calibrator("platt", "insufficient_support", 1309, 1309, None, 0.0),
    2: Calibrator("platt", "insufficient_support", 1116, 1116, None, 0.0),
    3: Calibrator("platt", "insufficient_support", 1122, 1122, None, 0.0),
}


def _verify_frozen_w6_oof_calibrators(runs_root: Path) -> None:
    """Verify pinned W6 logs reproduce the frozen OOF calibrator tables."""
    for run_name, exp_sha, expected_table in (
        (
            "w6-slice-b-eval-arma-top2b-50k",
            PINNED_W6_ARMA_DISC_SHA256,
            FROZEN_W6_ARMA_OOF_CALIBRATORS,
        ),
        (
            "w6-slice-b-eval-armb-top-50k",
            PINNED_W6_ARMB_DISC_SHA256,
            FROZEN_W6_ARMB_OOF_CALIBRATORS,
        ),
    ):
        got_table = _load_verified_w6_oof_calibrators(
            runs_root, run_name=run_name, expected_sha256=exp_sha
        )
        for f, exp_c in expected_table.items():
            got_c = got_table[f]
            same_meta = (
                got_c.status == exp_c.status
                and got_c.error_instances == exp_c.error_instances
                and got_c.fit_instances == exp_c.fit_instances
            )
            same_slope = (got_c.slope is None and exp_c.slope is None) or (
                got_c.slope is not None
                and exp_c.slope is not None
                and math.isclose(
                    got_c.slope, exp_c.slope, rel_tol=0.0, abs_tol=1e-12
                )
            )
            same_int = math.isclose(
                got_c.intercept, exp_c.intercept, rel_tol=0.0, abs_tol=1e-12
            )
            if not (same_meta and same_slope and same_int):
                msg = f"frozen W6 calibrator drift in {run_name} fold {f}"
                raise StopConditionError(msg)


def _load_verified_w6_oof_calibrators(
    runs_root: Path,
    *,
    run_name: str,
    expected_sha256: str,
) -> dict[int, Calibrator]:
    """Derive 4-fold out-of-fold Platt calibrators from SHA-256 W6 logs."""
    p = runs_root / run_name / "logs" / "discrepancy-log.jsonl"
    check_no_symlink_under(p, runs_root)
    if not p.is_file():
        msg = f"missing W6 calibrator provenance log: {run_name}"
        raise StopConditionError(msg)
    raw = p.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        msg = f"W6 calibrator provenance SHA-256 mismatch: {run_name}"
        raise StopConditionError(msg)
    l2_set = set(stats.LAYER2_CATEGORIES)
    rows_by_fold: dict[int, list[CalibrationPrediction]] = {
        f: [] for f in range(4)
    }
    for ln in raw.decode("utf-8").splitlines():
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
            CalibrationPrediction(
                score=sc, has_error=err, supervised=bool(unm or forced)
            )
        )
    return {
        f: _fit_score_map(
            [
                pred
                for other_f in range(4)
                if other_f != f
                for pred in rows_by_fold[other_f]
            ],
            "platt",
        )
        for f in range(4)
    }


def _apply_oof_calibrator(
    asm: SystemCropAssemblyResult,
    cal: Calibrator,
) -> SystemCropAssemblyResult:
    """Apply frozen out-of-fold calibrator to blind raw confidences."""
    if not asm.pred_measure_raw_conf:
        return asm
    calibrated: list[float] = []
    for rc in asm.pred_measure_raw_conf:
        clipped = max(1e-6, min(1.0 - 1e-6, float(rc)))
        lg = math.log(clipped / (1.0 - clipped))
        pred = cal.predict(lg)
        if pred is not None:
            calibrated.append(round(float(pred), 6))
        else:
            base_clean = (
                (cal.fit_instances - cal.error_instances) / cal.fit_instances
                if cal.fit_instances > 0
                else 0.0
            )
            calibrated.append(round(float(base_clean), 6))
    return replace(asm, pred_measure_raw_conf=tuple(calibrated))


def _read_blind_traindev_inputs_only(
    traindev_root: Path,
    *,
    verify_seal: bool = True,
) -> tuple[
    list[tuple[str, int, bytes]],
    dict[str, str],
    dict[str, str],
]:
    """Authenticate 85-leaf blind subset pre-``FreezeFlags`` without oracle."""
    root = traindev_root.absolute()
    check_outside_repository(root)
    check_no_symlink_under(root, Path(root.anchor))
    try:
        gold_by_rel = _discover_traindev_relpaths(root)
    except (OSError, ValueError, StopConditionError) as exc:
        msg = "invalid TRAIN_DEV staging inventory in blind phase"
        raise StopConditionError(msg) from exc

    blind_digests: dict[str, str] = {}
    blind_leaves: list[dict[str, str]] = []
    page_items: list[tuple[str, int, bytes]] = []
    draft_by_gid: dict[str, str] = {}
    for rel in sorted(gold_by_rel):
        if rel.startswith("pages/"):
            p = root / rel
            m = _PAGE_STEM_RE.fullmatch(p.stem)
            if m is None:
                msg = f"unexpected page relpath: {rel}"
                raise StopConditionError(msg)
            raw_pg = p.read_bytes()
            sha_pg = hashlib.sha256(raw_pg).hexdigest()
            blind_digests[rel] = sha_pg
            blind_leaves.append(
                {"gold_id": gold_by_rel[rel], "relpath": rel, "sha256": sha_pg}
            )
            page_items.append((m.group(1), int(m.group(2)), raw_pg))
        elif rel.endswith("/draft.musicxml"):
            gid = gold_by_rel[rel]
            raw_d = (root / rel).read_bytes()
            sha_d = hashlib.sha256(raw_d).hexdigest()
            blind_digests[rel] = sha_d
            blind_leaves.append(
                {"gold_id": gid, "relpath": rel, "sha256": sha_d}
            )
            draft_by_gid[gid] = raw_d.decode("utf-8")

    if verify_seal:
        subset_payload = {
            "schema": "omr-w7-traindev-blind-subset-v1",
            "leaves": blind_leaves,
        }
        got_subset_sha = hashlib.sha256(
            json.dumps(
                subset_payload, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        ).hexdigest()
        if got_subset_sha != EXPECTED_TRAINDEV_BLIND_SUBSET_SHA256:
            msg = "TRAIN_DEV blind subset digest drift before FreezeFlags"
            raise StopConditionError(msg)
    return page_items, draft_by_gid, blind_digests


def _run_w7_worker_budgeted(  # noqa: PLR0913
    gpu_python: Path,
    job_cfg: Mapping[str, object],
    *,
    scratch: Path,
    run_root: Path,
    write_budget: W7WriteBudget,
    unit_count: int,
    worker_lock_fd: int,
    namespace_prefix: Sequence[str],
    pre_reserved_quota_bytes: int | None = None,
    cancel_event: Any = None,  # noqa: ANN401
) -> None:
    """Derive exact output cap after sizing ``job.json`` and pass lock FD."""
    out_p: Path | None = None
    written_job_bytes = 0
    settled_quota = False
    unreaped = False
    try:
        out_p = Path(str(job_cfg["output_json"]))
        scratch.mkdir(parents=True, exist_ok=True)
        probe_text = json.dumps(
            {**job_cfg, "max_output_bytes": 10**12}, indent=2
        )
        probe_bytes = len((probe_text + "\n").encode("utf-8"))
        if pre_reserved_quota_bytes is not None:
            max_out = pre_reserved_quota_bytes - probe_bytes - 256
        else:
            max_out = write_budget.remaining_bytes - probe_bytes - 256
        if max_out <= 0:
            msg = (
                "W7 1 GB per-run write allowance exhausted before worker launch"
            )
            raise StopConditionError(msg)
        full_cfg = {**job_cfg, "max_output_bytes": max_out}
        job_path = scratch / "heartbeat_job.json"
        job_text = json.dumps(full_cfg, indent=2) + "\n"
        job_bytes = len(job_text.encode("utf-8"))
        if pre_reserved_quota_bytes is not None:
            check_no_symlink_under(job_path, run_root)
            atomic_write_text(job_path, job_text)
            written_job_bytes = job_bytes
        else:
            write_budget.write_text_atomic(job_path, job_text, run_root)
        cmd = _worker_python_cmd(gpu_python, job_path, ("--heartbeat-stdout",))
        env = (
            os.environ
            | W6_OFFLINE_ENV
            | {
                "TMPDIR": str(scratch),
                "OMP_NUM_THREADS": "1",
                "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            }
        )
        outcome = run_supervised_worker(
            cmd,
            scratch=scratch,
            page_count=unit_count,
            page_timeout=W6_SLICE_B_EVAL_PAGE_TIMEOUT_SECONDS,
            exit_timeout=60.0,
            env=env,
            namespace_prefix=namespace_prefix,
            clean_scratch=False,
            pass_fds=(worker_lock_fd,),
            cancel_event=cancel_event,
        )
        if outcome.returncode != 0 or outcome.completed_pages != unit_count:
            msg = (
                "W7 isolated inference worker failed "
                f"(rc={outcome.returncode}, "
                f"units={outcome.completed_pages}/{unit_count})"
            )
            raise StopConditionError(msg)
        out_sz = out_p.stat().st_size
        if pre_reserved_quota_bytes is not None:
            write_budget.release_unused_reservation(
                pre_reserved_quota_bytes, written_job_bytes + out_sz
            )
            settled_quota = True
        else:
            write_budget.charge(out_sz)
    except WorkerUnreapedError:
        unreaped = True
        raise
    finally:
        if (
            pre_reserved_quota_bytes is not None
            and not settled_quota
            and not unreaped
        ):
            actual_sz = written_job_bytes + (
                out_p.stat().st_size
                if out_p is not None and out_p.is_file()
                else 0
            )
            write_budget.release_unused_reservation(
                pre_reserved_quota_bytes, actual_sz
            )


def _reconstruct_w7_system_results(
    raw_systems: Sequence[Mapping[str, object]],
) -> list[SystemDecodeResult]:
    out: list[SystemDecodeResult] = []
    for item in raw_systems:
        valid = bool(item["valid"])
        txt = cast("str | None", item.get("text"))
        doc = (
            cast("SystemDocument", parse_document(txt))
            if (valid and txt is not None)
            else None
        )
        seg_raw = item.get("segment_id")
        out.append(
            SystemDecodeResult(
                valid=valid,
                document=doc,
                text=txt,
                raw_logprob=cast("float | None", item.get("raw_logprob")),
                abstention_reason=cast(
                    "AbstentionReason | None", item.get("abstention_reason")
                ),
                needs_person=bool(item.get("needs_person", False)),
                salvaged=bool(
                    item.get("salvaged", False)
                    or (doc is not None and review_markers(doc))
                ),
                carry_out_text=cast("str | None", item.get("carry_out_text")),
                segment_id=int(seg_raw) if isinstance(seg_raw, int) else None,
                preceded_by_gap=bool(item.get("preceded_by_gap", False)),
            )
        )
    return out


def _single_doc_barline_root(
    doc: SystemDocument,
) -> tuple[SystemDocument, tuple[int, ...]] | None:
    """Trim an interior system onto its first barline-owned complete measure."""
    kept_blocks: list[Any] = []
    orig_indices: list[int] = []
    for orig_loc_i, blk in enumerate(doc.blocks, start=1):
        if not any(isinstance(o, FromOption) for o in blk.options):
            kept_blocks.append(blk)
            orig_indices.append(orig_loc_i)
    if not kept_blocks:
        return None
    first_m = kept_blocks[0].number
    cin = CarryState(first_m, Fraction(0), (), doc.carry, (), ())
    return (
        replace(doc, carry_in=cin, blocks=tuple(kept_blocks)),
        tuple(orig_indices),
    )


def _segment_to_xml_and_meta(
    seg: Sequence[tuple[int, SystemDocument]],
    coords: Sequence[tuple[int, int]],
    systems: Sequence[SystemDecodeResult],
) -> (
    tuple[
        bytes,
        list[int],
        list[int],
        list[int],
        list[float],
        list[float],
        dict[tuple[int, int], int],
    ]
    | None
):
    """Assemble one contiguous valid segment and attribute each measure."""
    docs_only = [d for _, d in seg]
    closed = prune_segment_cut_tails(docs_only)
    if not closed:
        return None
    kept_pairs = seg[: len(closed)]
    joined = assemble(closed)
    if joined.status is not AssemblyStatus.SUCCESS or joined.score is None:
        return None
    try:
        xml_txt = to_musicxml_text(joined.score)
        _ = validate_candidate_score(xml_txt)
    except (
        TextScoreError,
        ReviewRequiredError,
        ValueError,
        CandidateNormalizationError,
        ScoreParseError,
        ProtocolDefectError,
        MusicXmlError,
    ):
        return None

    base_orig_m = kept_pairs[0][1].blocks[0].number
    owner_by_orig_m: dict[int, int] = {}
    local_map: dict[tuple[int, int], int] = {}
    for c_idx, orig_doc in kept_pairs:
        for loc_i, blk in enumerate(orig_doc.blocks, start=1):
            owner_by_orig_m.setdefault(blk.number, c_idx)
            seg_ord = blk.number - base_orig_m + 1
            if 1 <= seg_ord <= len(joined.score.blocks):
                local_map[(c_idx, loc_i)] = seg_ord

    crop_ids: list[int] = []
    pages_out: list[int] = []
    sys_out: list[int] = []
    confs_out: list[float] = []
    scores_out: list[float] = []
    for m_pos in range(len(joined.score.blocks)):
        orig_m = base_orig_m + m_pos
        c_idx = owner_by_orig_m.get(orig_m, kept_pairs[-1][0])
        doc_c = systems[c_idx].document
        n_b = max(1, len(doc_c.blocks) if doc_c is not None else 1)
        sys_lp = systems[c_idx].raw_logprob
        m_lp = float(sys_lp) / n_b if sys_lp is not None else -10.0
        c_prob = float(math.exp(max(-20.0, min(0.0, m_lp / 16.0))))
        crop_ids.append(c_idx)
        pages_out.append(coords[c_idx][0])
        sys_out.append(coords[c_idx][1])
        confs_out.append(round(c_prob, 6))
        scores_out.append(round(m_lp, 6))
    return (
        xml_txt.encode("utf-8"),
        crop_ids,
        pages_out,
        sys_out,
        confs_out,
        scores_out,
        local_map,
    )


def system_results_to_segmented_assembly(  # noqa: C901, PLR0912, PLR0915
    coords: Sequence[tuple[int, int]],
    systems: Sequence[SystemDecodeResult],
    *,
    allow_review_markers: bool = False,
) -> tuple[SystemCropAssemblyResult, list[float], dict[tuple[int, int], int]]:
    """Assemble multi-segment systems while preserving ``failed_crops``."""
    if not coords:
        return (
            SystemCropAssemblyResult(
                xml_text=None,
                parse_valid=False,
                failed_crops=(),
                pred_measure_crop_indices=(),
                pred_measure_pages=(),
                pred_measure_systems=(),
                pred_measure_raw_conf=(),
                error_reasons={0: "zero predicted system crops"},
            ),
            [],
            {},
        )

    segments: list[list[tuple[int, SystemDocument]]] = []
    cur_seg: list[tuple[int, SystemDocument]] = []
    failed_crops: set[int] = set()
    error_reasons: dict[int, str] = {}
    review_slots_by_crop: dict[int, tuple[int, ...]] = {}
    crop_total_bars: dict[int, int] = {}
    seen_valid_crops: set[int] = set()
    mid_measure_crops: set[int] = set()
    salvaged_crops: set[int] = set()
    crop_seg_group: dict[int, int] = {}
    crop_seg_offset: dict[int, int] = {}
    cur_seg_grp = 0
    cur_seg_off = 0
    open_measure_owner: tuple[int, int] | None = None
    for idx, res in enumerate(systems):
        if (
            res.valid
            and res.document is not None
            and (
                allow_review_markers
                or (not res.salvaged and not review_markers(res.document))
            )
        ):
            if res.preceded_by_gap and seen_valid_crops:
                cur_seg_grp += 1
                cur_seg_off = 0
            seen_valid_crops.add(idx)
            if res.salvaged or bool(review_markers(res.document)):
                salvaged_crops.add(idx)
            is_mid = (
                idx > 0
                and not res.preceded_by_gap
                and (idx - 1) in seen_valid_crops
                and res.document.carry_in.offset > 0
            )
            mid_shift = 1 if is_mid else 0
            if is_mid:
                mid_measure_crops.add(idx)
            else:
                open_measure_owner = None
            owned_cnt = max(0, len(res.document.blocks) - mid_shift)
            crop_total_bars[idx] = owned_cnt
            crop_seg_group[idx] = cur_seg_grp
            crop_seg_offset[idx] = cur_seg_off
            cur_seg_off += owned_cnt
            incoming_owner = open_measure_owner
            if owned_cnt > 0:
                open_measure_owner = (idx, owned_cnt)
            if allow_review_markers:
                rev_m_nums = {m.measure for m in review_markers(res.document)}
                if rev_m_nums:
                    own_revs: list[int] = []
                    for loc_i, b in enumerate(res.document.blocks, start=1):
                        if b.number not in rev_m_nums:
                            continue
                        if is_mid and loc_i == 1 and incoming_owner is not None:
                            ow_c, ow_slot = incoming_owner
                            prev_existing = review_slots_by_crop.get(ow_c, ())
                            if ow_slot not in prev_existing:
                                review_slots_by_crop[ow_c] = (
                                    *prev_existing,
                                    ow_slot,
                                )
                        elif loc_i > mid_shift:
                            own_revs.append(loc_i - mid_shift)
                    if own_revs:
                        review_slots_by_crop[idx] = tuple(own_revs)
            if res.preceded_by_gap and cur_seg:
                segments.append(cur_seg)
                cur_seg = []
            cur_seg.append((idx, res.document))
        else:
            open_measure_owner = None
            cur_seg_grp += 1
            cur_seg_off = 0
            if cur_seg:
                segments.append(cur_seg)
                cur_seg = []
            failed_crops.add(idx)
            error_reasons[idx] = str(
                "review_marker_needs_person"
                if res.needs_person
                else (res.abstention_reason or "parse_invalid")
            )
    if cur_seg:
        segments.append(cur_seg)

    has_any_reviews = allow_review_markers and any(
        review_markers(doc) for seg in segments for _, doc in seg
    )
    if not failed_crops and len(segments) == 1 and not has_any_reviews:
        full_conv = _segment_to_xml_and_meta(segments[0], coords, systems)
        if full_conv is not None:
            xml_b, c_ids, pgs, syss, confs, scs, lmap = full_conv
            return (
                SystemCropAssemblyResult(
                    xml_text=xml_b.decode("utf-8"),
                    parse_valid=True,
                    failed_crops=(),
                    pred_measure_crop_indices=tuple(c_ids),
                    pred_measure_pages=tuple(pgs),
                    pred_measure_systems=tuple(syss),
                    pred_measure_raw_conf=tuple(confs),
                    error_reasons={},
                ),
                scs,
                lmap,
            )

    chunk_specs: list[tuple[int, int, bytes | None]] = []
    chunk_confs: dict[int, list[float]] = {}
    all_crop_ids: list[int] = []
    all_pages: list[int] = []
    all_syss: list[int] = []
    all_confs: list[float] = []
    all_scores: list[float] = []
    global_loc_map: dict[tuple[int, int], int] = {}
    covered_crops: set[int] = set()

    for seg in segments:
        if allow_review_markers and any(review_markers(d) for _, d in seg):
            for sub_run in split_segment_around_review_markers(seg):
                sub_pairs = [(c_i, d_i) for c_i, d_i, _ in sub_run]
                loc_lookup = {c_i: locs for c_i, _, locs in sub_run}
                sub_conv = _segment_to_xml_and_meta(sub_pairs, coords, systems)
                if sub_conv is None:
                    continue
                xml_b, c_ids, pgs, syss, confs, scs, lmap = sub_conv
                offset = len(all_crop_ids)
                s_idx = len(chunk_specs)
                chunk_specs.append((pgs[0], syss[0], xml_b))
                chunk_confs[s_idx] = confs
                for (c_i, sub_loc_i), seg_ord in lmap.items():
                    locs_c = loc_lookup.get(c_i, ())
                    if 1 <= sub_loc_i <= len(locs_c):
                        orig_i = locs_c[sub_loc_i - 1]
                        global_loc_map[(c_i, orig_i)] = offset + seg_ord
                all_crop_ids.extend(c_ids)
                all_pages.extend(pgs)
                all_syss.extend(syss)
                all_confs.extend(confs)
                all_scores.extend(scs)
                covered_crops.update(c_ids)
            continue

        conv = _segment_to_xml_and_meta(seg, coords, systems)
        if conv is not None:
            xml_b, c_ids, pgs, syss, confs, scs, lmap = conv
            offset = len(all_crop_ids)
            s_idx = len(chunk_specs)
            chunk_specs.append((pgs[0], syss[0], xml_b))
            chunk_confs[s_idx] = confs
            for k_pair, seg_ord in lmap.items():
                global_loc_map[k_pair] = offset + seg_ord
            all_crop_ids.extend(c_ids)
            all_pages.extend(pgs)
            all_syss.extend(syss)
            all_confs.extend(confs)
            all_scores.extend(scs)
            covered_crops.update(c_ids)
            continue
        for c_idx, doc in seg:
            trimmed_pair = _single_doc_barline_root(doc)
            if trimmed_pair is None:
                continue
            trimmed, orig_loc_indices = trimmed_pair
            single_conv = _segment_to_xml_and_meta(
                [(c_idx, trimmed)], coords, systems
            )
            if single_conv is not None:
                xml_b, c_ids, pgs, syss, confs, scs, lmap = single_conv
                offset = len(all_crop_ids)
                s_idx = len(chunk_specs)
                chunk_specs.append((pgs[0], syss[0], xml_b))
                chunk_confs[s_idx] = confs
                for (_, trim_loc_i), seg_ord in lmap.items():
                    orig_i = orig_loc_indices[trim_loc_i - 1]
                    global_loc_map[(c_idx, orig_i)] = offset + seg_ord
                all_crop_ids.extend(c_ids)
                all_pages.extend(pgs)
                all_syss.extend(syss)
                all_confs.extend(confs)
                all_scores.extend(scs)
                covered_crops.update(c_ids)

    for idx in range(len(coords)):
        if idx not in covered_crops and idx not in failed_crops:
            failed_crops.add(idx)
            error_reasons[idx] = "unconvertible_segment_tail"

    if not chunk_specs:
        return (
            SystemCropAssemblyResult(
                xml_text=None,
                parse_valid=False,
                failed_crops=tuple(sorted(failed_crops)),
                pred_measure_crop_indices=(),
                pred_measure_pages=(),
                pred_measure_systems=(),
                pred_measure_raw_conf=(),
                error_reasons=error_reasons,
                review_slots_by_crop=review_slots_by_crop,
                crop_total_bars=crop_total_bars,
                crop_starts_mid_measure=frozenset(mid_measure_crops),
            ),
            [],
            {},
        )

    concat = concat_system_predictions(chunk_specs, crop_raw_confs=chunk_confs)
    if not concat.parse_valid or len(concat.pred_measure_raw_conf) != len(
        all_crop_ids
    ):
        return (
            SystemCropAssemblyResult(
                xml_text=None,
                parse_valid=False,
                failed_crops=tuple(range(len(coords))),
                pred_measure_crop_indices=(),
                pred_measure_pages=(),
                pred_measure_systems=(),
                pred_measure_raw_conf=(),
                error_reasons={
                    **error_reasons,
                    0: "concat_system_predictions measure mismatch",
                },
            ),
            [],
            {},
        )
    inv_loc: dict[int, tuple[int, int]] = {}
    salvaged_m_ords: set[int] = set()
    for (c_i, orig_i), g_ord in global_loc_map.items():
        inv_loc.setdefault(g_ord, (c_i, orig_i))
        if c_i in salvaged_crops:
            salvaged_m_ords.add(g_ord)
    for ord_1, c_id in enumerate(all_crop_ids, start=1):
        if c_id in salvaged_crops:
            salvaged_m_ords.add(ord_1)
    local_idx_pairs = tuple(
        (
            max(
                1,
                inv_loc[ord_1][1]
                - (1 if inv_loc[ord_1][0] in mid_measure_crops else 0),
            ),
            max(1, crop_total_bars.get(inv_loc[ord_1][0], 1)),
        )
        if ord_1 in inv_loc
        else (1, max(1, crop_total_bars.get(c_id, 1)))
        for ord_1, c_id in enumerate(all_crop_ids, start=1)
    )
    rev_seg_groups = {
        crop_seg_group[c_r]
        for c_r in review_slots_by_crop
        if c_r in crop_seg_group
    }
    rev_abs_by_grp: dict[int, list[int]] = {}
    for c_r, r_slots in review_slots_by_crop.items():
        if c_r in crop_seg_group:
            g_r = crop_seg_group[c_r]
            off_r = crop_seg_offset.get(c_r, 0)
            rev_abs_by_grp.setdefault(g_r, []).extend(
                off_r + s for s in r_slots
            )
    seg_slot_pairs = tuple(
        (
            grp_id,
            sum(
                1
                for r_pos in rev_abs_by_grp.get(grp_id, ())
                if r_pos
                < crop_seg_offset.get(
                    inv_loc[ord_1][0] if ord_1 in inv_loc else c_id, 0
                )
                + local_idx_pairs[ord_1 - 1][0]
            ),
        )
        if (
            grp_id := crop_seg_group.get(
                inv_loc[ord_1][0] if ord_1 in inv_loc else c_id, -1
            )
        )
        in rev_seg_groups
        else (-1, 0)
        for ord_1, c_id in enumerate(all_crop_ids, start=1)
    )
    return (
        SystemCropAssemblyResult(
            xml_text=concat.xml_text,
            parse_valid=True,
            failed_crops=tuple(sorted(failed_crops)),
            pred_measure_crop_indices=tuple(all_crop_ids),
            pred_measure_pages=tuple(all_pages),
            pred_measure_systems=tuple(all_syss),
            pred_measure_raw_conf=tuple(all_confs),
            error_reasons=error_reasons,
            pred_measure_local_indices=local_idx_pairs,
            review_slots_by_crop=review_slots_by_crop,
            crop_total_bars=crop_total_bars,
            crop_starts_mid_measure=frozenset(mid_measure_crops),
            salvaged_crops=frozenset(salvaged_crops),
            salvaged_measure_ordinals=frozenset(salvaged_m_ords),
            pred_measure_seg_slots=seg_slot_pairs,
        ),
        all_scores,
        global_loc_map,
    )


def derive_blind_draft_windows(  # noqa: C901, PLR0912, PLR0915
    prediction: SystemCropAssemblyResult,
    *,
    blind_coords: Sequence[tuple[int, int]],
    draft_xml: str,
    draft_measure_count: int,
) -> dict[int, frozenset[int]]:
    """Derive system-level draft measure windows from blind ``P0`` & ``D``."""
    if draft_measure_count <= 0 or not prediction.pred_measure_crop_indices:
        return {}
    blind_pages = sorted({pg for pg, _ in blind_coords})
    blind_sys_count_by_page: Counter[int] = Counter(
        pg for pg, _ in blind_coords
    )
    draft_sys_by_page: dict[int, list[int]] = {}
    sys_ranges_d: list[tuple[int, int]] = []
    try:
        lay = system_starts(draft_xml.encode("utf-8"))
        starts_1 = [s.ordinal + 1 for s in lay.starts]
        xml_pages = [s.page for s in lay.starts]
        has_print_breaks = len(starts_1) > 1 or len(blind_coords) <= 1
        if starts_1 and has_print_breaks and set(xml_pages) == set(blind_pages):
            for idx_s, pg in enumerate(xml_pages):
                fo = starts_1[idx_s]
                lo = (
                    starts_1[idx_s + 1] - 1
                    if idx_s + 1 < len(starts_1)
                    else draft_measure_count
                )
                sys_ranges_d.append((fo, lo))
                draft_sys_by_page.setdefault(pg, []).append(idx_s)
    except Exception:  # noqa: BLE001
        draft_sys_by_page = {}

    total_crops = max(1, len(blind_coords))
    loc_pairs = prediction.pred_measure_local_indices
    has_locs = len(loc_pairs) == len(prediction.pred_measure_crop_indices)
    crop_tot_map: dict[int, int] = dict(prediction.crop_total_bars)
    if has_locs:
        for c_i, (_, tb) in zip(
            prediction.pred_measure_crop_indices, loc_pairs, strict=True
        ):
            crop_tot_map.setdefault(c_i, tb)
    contig_offsets: dict[int, int] = {}
    run_off = 0
    for c_i in range(len(blind_coords)):
        if c_i not in crop_tot_map:
            break
        contig_offsets[c_i] = run_off
        run_off += crop_tot_map[c_i]

    contig_corroborated = (
        len(contig_offsets) == len(blind_coords)
        and run_off == draft_measure_count
    )

    # Pin exact ?(R) draft ordinals when the crop's layout or piece-wide bar
    # count is corroborated; on noisy Audiveris drafts with mismatched system
    # or bar counts, retain local spatial windows and enforce intra-crop review
    # step gaps inside _align_grand_staff_bars instead of wiping clean bars.
    global_rev_excl: set[int] = set()
    if has_locs or prediction.review_slots_by_crop:
        for c_i, rev_s in prediction.review_slots_by_crop.items():
            if not rev_s or c_i >= len(blind_coords):
                continue
            pg_c, sy_c = blind_coords[c_i]
            tb_c = crop_tot_map.get(c_i, 0)
            pinned_layout = False
            if pg_c in draft_sys_by_page and sys_ranges_d:
                d_list_c = draft_sys_by_page[pg_c]
                nb_c = max(1, blind_sys_count_by_page[pg_c])
                if len(d_list_c) == nb_c:
                    d_fo_c, d_lo_c = sys_ranges_d[d_list_c[sy_c - 1]]
                    start_ok = (
                        c_i not in contig_offsets
                        or d_fo_c == contig_offsets[c_i] + 1
                    )
                    if start_ok and tb_c > 0 and (d_lo_c - d_fo_c + 1) == tb_c:
                        global_rev_excl.update(
                            d_fo_c + r_i - 1 for r_i in rev_s
                        )
                        pinned_layout = True
            if (
                not pinned_layout
                and contig_corroborated
                and c_i in contig_offsets
                and tb_c > 0
            ):
                global_rev_excl.update(
                    contig_offsets[c_i] + r_i
                    for r_i in rev_s
                    if 1 <= contig_offsets[c_i] + r_i <= draft_measure_count
                )

    has_any_rev = bool(prediction.review_slots_by_crop)
    allowed: dict[int, frozenset[int]] = {}
    for cand_ord, (c_idx, pg, sy) in enumerate(
        zip(
            prediction.pred_measure_crop_indices,
            prediction.pred_measure_pages,
            prediction.pred_measure_systems,
            strict=True,
        ),
        start=1,
    ):
        rev_slots = prediction.review_slots_by_crop.get(c_idx, ())
        if pg in draft_sys_by_page and sys_ranges_d:
            d_sys_list = draft_sys_by_page[pg]
            n_b = max(1, blind_sys_count_by_page[pg])
            rel_pos = min(
                len(d_sys_list) - 1,
                max(
                    0,
                    round(((sy - 1) / max(1, n_b - 1)) * (len(d_sys_list) - 1)),
                )
                if n_b > 1 and len(d_sys_list) > 1
                else 0,
            )
            center_s = d_sys_list[rel_pos]
            d_fo, d_lo = sys_ranges_d[center_s]
            start_ok_c = (
                c_idx not in contig_offsets or d_fo == contig_offsets[c_idx] + 1
            )
            if (
                has_locs
                and (rev_slots or has_any_rev)
                and start_ok_c
                and len(d_sys_list) == n_b
                and (d_lo - d_fo + 1) == loc_pairs[cand_ord - 1][1]
            ):
                loc_i, _ = loc_pairs[cand_ord - 1]
                allowed[cand_ord] = (
                    frozenset({d_fo + loc_i - 1}) - global_rev_excl
                )
                continue
            if (
                has_locs
                and (rev_slots or has_any_rev)
                and contig_corroborated
                and c_idx in contig_offsets
            ):
                loc_i, _ = loc_pairs[cand_ord - 1]
                allowed[cand_ord] = (
                    frozenset({contig_offsets[c_idx] + loc_i}) - global_rev_excl
                )
                continue
            lo_s = max(0, center_s - 1)
            hi_s = min(len(sys_ranges_d) - 1, center_s + 1)
            lo_m = max(1, sys_ranges_d[lo_s][0] - 1)
            hi_m = min(draft_measure_count, sys_ranges_d[hi_s][1] + 1)
        else:
            if (
                has_locs
                and (rev_slots or has_any_rev)
                and contig_corroborated
                and c_idx in contig_offsets
            ):
                loc_i, _ = loc_pairs[cand_ord - 1]
                allowed[cand_ord] = (
                    frozenset({contig_offsets[c_idx] + loc_i}) - global_rev_excl
                )
                continue
            center = ((c_idx + 0.5) / total_crops) * draft_measure_count
            half_w = max(8, math.ceil(0.18 * draft_measure_count))
            lo_m = max(1, math.floor(center - half_w))
            hi_m = min(draft_measure_count, math.ceil(center + half_w))
        allowed[cand_ord] = frozenset(range(lo_m, hi_m + 1)) - global_rev_excl
    return allowed


def _inspect_draft_xml_text(draft_xml: str) -> tuple[bool, int]:
    """Validate and count ``draft_xml`` string without consulting ``Y_gold``."""
    try:
        ann = validate_candidate_score(draft_xml)
        return True, max(1, len(ann.xml.measure_lengths))
    except Exception:  # noqa: BLE001
        try:
            root = ET.fromstring(draft_xml)  # noqa: S314
            part = root.find("part")
            cnt = len(part.findall("measure")) if part is not None else 1
            return False, max(1, cnt)
        except Exception:  # noqa: BLE001
            return False, 1


def rank_blind_draft_windowed(
    gid: str,
    calibrated_prediction: SystemCropAssemblyResult,
    *,
    blind_coords: Sequence[tuple[int, int]],
    draft_xml: str,
    include_layer1_disagreements: bool = False,
) -> tuple[PredictionScore, list[stats.BlindDraftMeasure], set[int]]:
    """Rank draft suspicion using calibrated confidences and system windows."""
    d_valid, d_cnt = _inspect_draft_xml_text(draft_xml)
    if (
        not d_valid
        or not calibrated_prediction.parse_valid
        or calibrated_prediction.xml_text is None
    ):
        sc = score_prediction(None, draft_xml)
        return (
            sc,
            [
                stats.BlindDraftMeasure(gid, m, 0, 0.0)
                for m in range(1, d_cnt + 1)
            ],
            set(),
        )
    windows = derive_blind_draft_windows(
        calibrated_prediction,
        blind_coords=blind_coords,
        draft_xml=draft_xml,
        draft_measure_count=d_cnt,
    )
    loc_p = calibrated_prediction.pred_measure_local_indices
    seg_p = calibrated_prediction.pred_measure_seg_slots
    n_cands = len(calibrated_prediction.pred_measure_crop_indices)
    crop_slots: dict[int, tuple[int, int]] | None = None
    if calibrated_prediction.review_slots_by_crop:
        if len(seg_p) == n_cands:
            crop_slots = {
                c_ord: grp_pair
                for c_ord, grp_pair in enumerate(seg_p, start=1)
                if grp_pair[0] >= 0
            }
        elif len(loc_p) == n_cands:
            crop_slots = {
                c_ord: (
                    c_i,
                    sum(
                        1
                        for r_s in calibrated_prediction.review_slots_by_crop[
                            c_i
                        ]
                        if r_s < loc_i
                    ),
                )
                for c_ord, (c_i, (loc_i, _)) in enumerate(
                    zip(
                        calibrated_prediction.pred_measure_crop_indices,
                        loc_p,
                        strict=True,
                    ),
                    start=1,
                )
                if c_i in calibrated_prediction.review_slots_by_crop
            }
    score = score_prediction(
        calibrated_prediction.xml_text,
        draft_xml,
        allowed_ref_ordinals_by_cand=windows if windows else None,
        cand_crop_slots=crop_slots if crop_slots else None,
    )
    measures_out: list[stats.BlindDraftMeasure] = []
    aligned_draft_ords: set[int] = set()
    confs = calibrated_prediction.pred_measure_raw_conf
    crop_ids = calibrated_prediction.pred_measure_crop_indices
    salv_crops = calibrated_prediction.salvaged_crops
    salv_m_ords = calibrated_prediction.salvaged_measure_ordinals
    for ms in score.measures:
        m_ord = ms.measure_ordinal
        c_ord = ms.aligned_cand_ordinal
        if score.parse_valid and c_ord is not None and 1 <= c_ord <= len(confs):
            aligned_draft_ords.add(m_ord)
            dis = sum(
                (
                    ms.layer1_counts
                    if include_layer1_disagreements
                    else ms.layer2_counts
                ).values()
            )
            unc = round(1.0 - float(confs[c_ord - 1]), 6)
            is_salv = c_ord in salv_m_ords or (
                crop_ids[c_ord - 1] in salv_crops
                if c_ord <= len(crop_ids)
                else False
            )
            measures_out.append(
                stats.BlindDraftMeasure(
                    gid, m_ord, dis, unc, salvaged_only=is_salv
                )
            )
        else:
            measures_out.append(stats.BlindDraftMeasure(gid, m_ord, 0, 0.0))
    return score, measures_out, aligned_draft_ords


def combine_two_reader_blind_measures(
    primary: Sequence[stats.BlindDraftMeasure],
    complement: Sequence[stats.BlindDraftMeasure],
    *,
    primary_aligned: Mapping[str, set[int]],
    complement_aligned: Mapping[str, set[int]],
) -> tuple[list[stats.BlindDraftMeasure], list[stats.BlindDraftMeasure]]:
    """Combine two blind readers (clean-first routed and max-union)."""
    comp_map = {(m.gold_id, m.draft_ordinal): m for m in complement}
    routed: list[stats.BlindDraftMeasure] = []
    union_max: list[stats.BlindDraftMeasure] = []
    for p_m in primary:
        key = (p_m.gold_id, p_m.draft_ordinal)
        c_m = comp_map[key]
        p_al = p_m.draft_ordinal in primary_aligned.get(p_m.gold_id, set())
        c_al = c_m.draft_ordinal in complement_aligned.get(p_m.gold_id, set())
        p_clean = p_al and not p_m.salvaged_only
        c_clean = c_al and not c_m.salvaged_only
        both_disc = p_al and c_al and p_m.delta > 0 and c_m.delta > 0
        both_clean_disc = p_clean and c_clean and both_disc
        if p_clean:
            routed_delta = (
                max(p_m.delta, c_m.delta) + 1 if both_clean_disc else p_m.delta
            )
            routed.append(
                stats.BlindDraftMeasure(
                    p_m.gold_id,
                    p_m.draft_ordinal,
                    routed_delta,
                    max(p_m.uncertainty, c_m.uncertainty)
                    if c_clean
                    else p_m.uncertainty,
                    salvaged_only=False,
                )
            )
        elif c_clean:
            routed.append(
                stats.BlindDraftMeasure(
                    c_m.gold_id,
                    c_m.draft_ordinal,
                    c_m.delta,
                    c_m.uncertainty,
                    salvaged_only=False,
                )
            )
        elif both_disc:
            routed.append(
                stats.BlindDraftMeasure(
                    p_m.gold_id,
                    p_m.draft_ordinal,
                    max(p_m.delta, c_m.delta) + 1,
                    max(p_m.uncertainty, c_m.uncertainty),
                    salvaged_only=False,
                )
            )
        elif c_al and (not p_al or c_m.delta > 0):
            routed.append(
                stats.BlindDraftMeasure(
                    c_m.gold_id,
                    c_m.draft_ordinal,
                    c_m.delta,
                    c_m.uncertainty,
                    salvaged_only=True,
                )
            )
        elif p_al:
            routed.append(
                stats.BlindDraftMeasure(
                    p_m.gold_id,
                    p_m.draft_ordinal,
                    p_m.delta,
                    p_m.uncertainty,
                    salvaged_only=True,
                )
            )
        else:
            routed.append(
                stats.BlindDraftMeasure(p_m.gold_id, p_m.draft_ordinal, 0, 0.0)
            )
        u_disc_clean = (
            (p_clean and p_m.delta > 0)
            or (c_clean and c_m.delta > 0)
            or both_disc
        )
        u_has_disc = (p_al and p_m.delta > 0) or (c_al and c_m.delta > 0)
        u_salv = (
            (not u_disc_clean)
            if u_has_disc
            else (not (p_clean or c_clean) and (p_al or c_al))
        )
        union_max.append(
            stats.BlindDraftMeasure(
                p_m.gold_id,
                p_m.draft_ordinal,
                max(p_m.delta, c_m.delta),
                max(
                    p_m.uncertainty if not p_m.salvaged_only else 0.0,
                    c_m.uncertainty if not c_m.salvaged_only else 0.0,
                )
                if (p_clean or c_clean) and not u_salv
                else max(p_m.uncertainty, c_m.uncertainty),
                salvaged_only=u_salv,
            )
        )
    return routed, union_max


def _simulate_legacy_prefix_cut(
    systems: Sequence[SystemDecodeResult],
) -> list[SystemDecodeResult]:
    """Derive legacy W6 prefix-only cascade from identical pre-gap outputs."""
    out: list[SystemDecodeResult] = []
    broken = False
    for res in systems:
        if broken:
            out.append(
                SystemDecodeResult(
                    valid=False, abstention_reason="upstream_carry_gap"
                )
            )
        else:
            out.append(replace(res, segment_id=None, preceded_by_gap=False))
            if not res.valid:
                broken = True
    return out


def _emit_w7_sidecar_and_discrepancy_logs(  # noqa: C901, PLR0913
    *,
    run: Path,
    write_budget: W7WriteBudget,
    reader_id: str,
    pm_by_gid: Mapping[str, Mapping[str, Any]],
    assemblies: Mapping[str, SystemCropAssemblyResult],
    loc_maps: Mapping[str, Mapping[tuple[int, int], int]],
    sys_results_by_gid: Mapping[str, Sequence[SystemDecodeResult]],
    coords_by_gid: Mapping[str, Sequence[tuple[int, int]]],
    crop_boxes_by_gid: Mapping[
        str, Sequence[tuple[float, float, float, float]]
    ],
    blind_scores: Mapping[str, PredictionScore],
    cand_scores: Mapping[str, PredictionScore],
    draft_scores: Mapping[str, PredictionScore],
    indep_draft_counts: Mapping[str, int],
    raw_conf_by_gm: Mapping[tuple[str, int], float],
    cal_conf_by_gm: Mapping[tuple[str, int], float],
    blind_lookup: Mapping[tuple[str, int], stats.BlindDraftMeasure],
    frozen_flags: Mapping[str, set[tuple[str, int]]],
) -> tuple[int, int]:
    """Emit and schema-validate ``w7-sidecar.jsonl`` & ``discrepancy-log``."""
    logs_dir = run / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    f20 = frozen_flags["at_20pct"]
    sidecar_rows: list[dict[str, object]] = []
    for gid in sorted(pm_by_gid):
        b_sc = blind_scores[gid]
        c_sc = cand_scores[gid]
        cand_to_draft = {
            d_ms.aligned_cand_ordinal: d_ms.measure_ordinal
            for d_ms in b_sc.measures
            if d_ms.aligned_cand_ordinal is not None
        }
        cand_to_gold = {
            g_ms.aligned_cand_ordinal: g_ms.measure_ordinal
            for g_ms in c_sc.measures
            if g_ms.aligned_cand_ordinal is not None
        }
        budget_map = {
            (gid, d_ord): ((gid, d_ord) in f20)
            for d_ord in range(1, indep_draft_counts[gid] + 1)
        }
        loc_map = loc_maps[gid]
        for s_idx, (coords_pair, sys_res, sys_box) in enumerate(
            zip(
                coords_by_gid[gid],
                sys_results_by_gid[gid],
                crop_boxes_by_gid[gid],
                strict=True,
            )
        ):
            l_to_d: dict[int, int] = {}
            l_to_g: dict[int, int] = {}
            conf_by_ms: dict[tuple[int, int], SidecarConfidence] = {}
            if sys_res.valid and sys_res.document is not None:
                for loc_m in range(1, len(sys_res.document.blocks) + 1):
                    gc = loc_map.get((s_idx, loc_m))
                    if gc is not None and gc in cand_to_draft:
                        l_to_d[loc_m] = cand_to_draft[gc]
                    if gc is not None and gc in cand_to_gold:
                        g_ord = cand_to_gold[gc]
                        l_to_g[loc_m] = g_ord
                        cc = cal_conf_by_gm.get((gid, g_ord))
                    else:
                        cc = None
                    for st in (1, 2):
                        conf_by_ms[(loc_m, st)] = SidecarConfidence(
                            calibrated_confidence=cc
                        )
            sidecar_rows.extend(
                build_w7_sidecar_rows(
                    sys_res,
                    run_id=run.name,
                    sample_or_piece_id=gid,
                    split="TRAIN_DEV",
                    page_index=coords_pair[0],
                    system_index=s_idx,
                    page_system_bbox_px=sys_box,
                    confidences=conf_by_ms,
                    pred_to_draft_ordinal=l_to_d,
                    pred_to_gold_ordinal=l_to_g,
                    budgeted_draft_flags=budget_map,
                )
            )
    for s_row in sidecar_rows:
        validate_w7_sidecar_row(s_row)
    write_budget.write_text_atomic(
        logs_dir / "w7-sidecar.jsonl",
        "".join(
            json.dumps(r, separators=(",", ":")) + "\n" for r in sidecar_rows
        ),
        run,
    )

    disc_rows = _build_discrepancy_log_rows(
        run_id=run.name,
        copista_reader_id=reader_id,
        pieces_meta=[pm_by_gid[g] for g in sorted(pm_by_gid)],
        draft_scores=draft_scores,
        copista_scores=cand_scores,
        raw_conf_by_gm=raw_conf_by_gm,
        cal_conf_by_gm=cal_conf_by_gm,
        blind_lookup=blind_lookup,
        flags_by_split={"TRAIN_DEV": frozen_flags},
        t01_join={"per_measure_rounds": {}, "unlocated_rounds": {}},
        req012_post_by_m={},
        candidate_excluded_categories=(),
    )
    for d_row in disc_rows:
        _validate_discrepancy_row(d_row)
    for gid in sorted(pm_by_gid):
        emit_aligned_discrepancy_rows(
            [r for r in disc_rows if r["gold_id"] == gid],
            split="TRAIN_DEV",
            sample_or_piece_id=gid,
        )
    write_budget.write_text_atomic(
        logs_dir / "omr-discrepancy-log-v1.schema.json",
        json.dumps(DISCREPANCY_SCHEMA, indent=2) + "\n",
        run,
    )
    write_budget.write_text_atomic(
        logs_dir / "discrepancy-log.jsonl",
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in disc_rows),
        run,
    )
    _ = assemblies
    return len(sidecar_rows), len(disc_rows)


def _score_arm_post_freeze(  # noqa: PLR0913, PLR0915
    *,
    label: str,
    assemblies: Mapping[str, SystemCropAssemblyResult],
    cal_assemblies: Mapping[str, SystemCropAssemblyResult],
    raw_scores_by_gid: Mapping[str, Sequence[float]],
    sys_results_by_gid: Mapping[str, Sequence[SystemDecodeResult]],
    frozen_flags: Mapping[str, set[tuple[str, int]]],
    aligned_draft_by_gid: Mapping[str, set[int]],
    blind_by_gid: Mapping[
        str, Mapping[int, list[tuple[int, tuple[float, float, float, float]]]]
    ],
    pm_by_gid: Mapping[str, Mapping[str, Any]],
    oracle_by_gid: Mapping[str, Mapping[int, Sequence[Any]]],
    accepted_by_gid: Mapping[str, str],
    draft_scores_all: Mapping[str, PredictionScore],
    indep_draft_counts: Mapping[str, int],
) -> tuple[
    dict[str, object],
    dict[str, PredictionScore],
    dict[tuple[str, int], float],
    dict[tuple[str, int], float],
]:
    l2_set = frozenset(stats.LAYER2_CATEGORIES)
    layer1_all = frozenset(stats.LAYER1_CATEGORIES)
    cand_tables_all: dict[str, stats.PieceMeasureTable] = {}
    cand_tables_conv: dict[str, stats.PieceMeasureTable] = {}
    cand_tables_w6_unmasked: dict[str, stats.PieceMeasureTable] = {}
    draft_tables_all: dict[str, stats.PieceMeasureTable] = {}
    draft_tables_conv: dict[str, stats.PieceMeasureTable] = {}
    cand_scores: dict[str, PredictionScore] = {}
    raw_conf_by_gm: dict[tuple[str, int], float] = {}
    cal_conf_by_gm: dict[tuple[str, int], float] = {}
    cal_by_fold: dict[int, list[CalibrationPrediction]] = {
        f: [] for f in range(4)
    }
    abstention_counts: Counter[str] = Counter()
    valid_systems = 0
    salvaged_review_systems = 0
    review_marked_measures = 0
    emitted_systems = 0
    parsed_pieces = 0
    forced_unmatched_measures = 0
    aligned_draft_measures = 0
    matched_reports: list[w5_detectors.PageMatchReport] = []

    for gid in sorted(pm_by_gid):
        pm = pm_by_gid[gid]
        fold_id = _FOLD_BY_GID[gid]
        asm = assemblies[gid]
        cal_asm = cal_assemblies[gid]
        if asm.parse_valid:
            parsed_pieces += 1
        aligned_draft_measures += len(aligned_draft_by_gid.get(gid, set()))
        for sr in sys_results_by_gid[gid]:
            emitted_systems += 1
            if sr.valid:
                valid_systems += 1
                rev_m_cnt = (
                    len({m.measure for m in review_markers(sr.document)})
                    if sr.document is not None
                    else 0
                )
                if sr.salvaged or rev_m_cnt > 0:
                    salvaged_review_systems += 1
                    review_marked_measures += rev_m_cnt
            elif sr.abstention_reason:
                abstention_counts[sr.abstention_reason] += 1

        boxes_g = {
            pg: [(sl, (b[0], b[1], b[2], b[3], 2)) for sl, b in plist]
            for pg, plist in blind_by_gid.get(gid, {}).items()
        }
        allowed, forbidden, p_reps = partition_oracle_systems(
            boxes_g, oracle_by_gid[gid], asm
        )
        forced_unmatched_measures += len(forbidden)
        matched_reports.extend(p_reps)
        c_sc = score_prediction(
            asm.xml_text,
            accepted_by_gid[gid],
            forbidden_ref_ordinals=forbidden,
            allowed_ref_ordinals_by_cand=allowed,
        )
        cand_scores[gid] = c_sc
        tb_all = _piece_table_from_score(pm, c_sc, l1_converged_only=False)
        tb_conv = _piece_table_from_score(pm, c_sc, l1_converged_only=True)
        cand_tables_all[gid] = replace(
            tb_all,
            layer1_errors=tuple(
                layer1_all if i in forbidden else errs
                for i, errs in enumerate(tb_all.layer1_errors, 1)
            ),
        )
        cand_tables_conv[gid] = replace(
            tb_conv,
            layer1_errors=tuple(
                layer1_all if i in forbidden else errs
                for i, errs in enumerate(tb_conv.layer1_errors, 1)
            ),
        )
        cand_tables_w6_unmasked[gid] = replace(
            tb_conv,
            layer1_errors=tuple(
                layer1_all if i in forbidden else errs
                for i, errs in enumerate(tb_conv.layer1_errors, 1)
            ),
            masked_categories=tuple(
                frozenset() if i in forbidden else masks
                for i, masks in enumerate(tb_conv.masked_categories, 1)
            ),
        )
        draft_tables_all[gid] = _piece_table_from_score(
            pm, draft_scores_all[gid], l1_converged_only=False
        )
        draft_tables_conv[gid] = _piece_table_from_score(
            pm, draft_scores_all[gid], l1_converged_only=True
        )

        m_masks: dict[int, set[str]] = {
            m: set() for m in range(1, int(pm["measure_count"]) + 1)
        }
        for ent in pm.get("open_reading_masks", []):
            m_masks[int(ent["measure_ordinal"])].update(
                str(c) for c in ent["categories"]
            )
        r_scores = raw_scores_by_gid[gid]
        for ms in c_sc.measures:
            m_o = ms.measure_ordinal
            c_o = ms.aligned_cand_ordinal
            if (
                c_sc.parse_valid
                and c_o is not None
                and 1 <= c_o <= len(asm.pred_measure_raw_conf)
            ):
                rc = float(asm.pred_measure_raw_conf[c_o - 1])
                cc = float(cal_asm.pred_measure_raw_conf[c_o - 1])
                rs = float(r_scores[c_o - 1])
            else:
                rc = 0.0
                cc = 0.0
                rs = -20.0
            raw_conf_by_gm[(gid, m_o)] = rc
            cal_conf_by_gm[(gid, m_o)] = cc
            unm = l2_set - m_masks[m_o]
            err = bool(
                m_o in forbidden
                or c_o is None
                or (set(ms.layer2_counts.keys()) & unm)
            )
            cal_by_fold[fold_id].append(
                CalibrationPrediction(
                    score=rs,
                    has_error=err,
                    supervised=bool(unm),
                )
            )

    platt_cal = fit_nested_calibrators(cal_by_fold, method="platt")
    sr_conv = _evaluate_second_reader_recall(
        gids=sorted(pm_by_gid),
        d_list=list(draft_tables_conv.values()),
        c_list=list(cand_tables_conv.values()),
        draft_scores=draft_scores_all,
        indep_draft_counts=indep_draft_counts,
        flags=frozen_flags,
        survivor_anchors=set(),
        survivor_spans=set(),
    )
    sr_all = _evaluate_second_reader_recall(
        gids=sorted(pm_by_gid),
        d_list=list(draft_tables_all.values()),
        c_list=list(cand_tables_all.values()),
        draft_scores=draft_scores_all,
        indep_draft_counts=indep_draft_counts,
        flags=frozen_flags,
        survivor_anchors=set(),
        survivor_spans=set(),
    )
    all_rate = stats.overall_rate(list(cand_tables_all.values()))
    conv_rate = stats.overall_rate(list(cand_tables_conv.values()))
    w6_conv_rate = stats.overall_rate(list(cand_tables_w6_unmasked.values()))
    boot_vs_draft_all = stats.cluster_bootstrap_paired(
        list(cand_tables_all.values()),
        list(draft_tables_all.values()),
        stats.overall_rate,
    )
    boot_vs_draft_conv = stats.cluster_bootstrap_paired(
        list(cand_tables_conv.values()),
        list(draft_tables_conv.values()),
        stats.overall_rate,
    )
    summary: dict[str, object] = {
        "arm_label": label,
        "emitted_systems": emitted_systems,
        "valid_systems": valid_systems,
        "fully_clean_systems": valid_systems - salvaged_review_systems,
        "salvaged_review_systems": salvaged_review_systems,
        "review_marked_measures": review_marked_measures,
        "mandatory_abstention_systems": emitted_systems - valid_systems,
        "forced_unmatched_measures": forced_unmatched_measures,
        "parsed_pieces": parsed_pieces,
        "aligned_draft_measures": aligned_draft_measures,
        "abstention_counts": dict(sorted(abstention_counts.items())),
        "oracle_box_matching": asdict(
            w5_detectors.summarize_page_matches(matched_reports)
        ),
        "pooled_layer1_all": all_rate,
        "pooled_layer1_converged": conv_rate,
        "pooled_layer1_converged_w6_forced_unmasked": w6_conv_rate,
        "zero_error_l1_measures_all": int(all_rate[2] - all_rate[1]),
        "zero_error_l1_measures_converged": int(conv_rate[2] - conv_rate[1]),
        "paired_vs_draft_all": boot_vs_draft_all,
        "paired_vs_draft_converged": boot_vs_draft_conv,
        "oof_platt_calibration": platt_cal.metrics_by_category.get(
            "overall", {"auroc": None, "ece": None, "aurc": None}
        ),
        "second_reader_converged": sr_conv,
        "second_reader_all": sr_all,
    }
    return summary, cand_scores, raw_conf_by_gm, cal_conf_by_gm


def run_w7_traindev_eval(  # noqa: C901, PLR0912, PLR0913, PLR0915
    downloads_dir: Path,
    run_dir: Path,
    *,
    traindev_root: Path,
    arma_checkpoint: Path,
    armb_checkpoint: Path,
    mode: Literal["both", "arma", "armb"] = "both",
    max_new_tokens: int = 1536,
    num_beams: int = 3,
    formal: bool = True,
    tiny_fixture: bool = False,
    python_override: Path | None = None,
    namespace_prefix: Sequence[str] = ("unshare", "-rn", "--"),
) -> dict[str, object]:
    """Run offline W7 carry-decoupled evaluation strictly on TRAIN_DEV."""
    downloads = downloads_dir.absolute()
    run = run_dir.absolute()
    check_outside_repository(downloads, run, traindev_root)
    runs = check_w6_runs_root(downloads, run.parent)
    if not run.name.startswith("w7-"):
        msg = "W7 run directory name must start with 'w7-'"
        raise StopConditionError(msg)
    if run.exists():
        msg = f"W7 run directory already exists: {run.name}"
        raise StopConditionError(msg)
    src = source_state(run_git)
    if formal and not tiny_fixture and src["dirty"]:
        msg = "formal W7 TRAIN_DEV run requires a clean git tree"
        raise StopConditionError(msg)
    cal_arma = (
        {f: Calibrator("platt", "fit", 0, 1, 1.0, 0.0) for f in range(4)}
        if tiny_fixture
        else FROZEN_W6_ARMA_OOF_CALIBRATORS
    )
    cal_armb = (
        {f: Calibrator("platt", "fit", 0, 1, 1.0, 0.0) for f in range(4)}
        if tiny_fixture
        else FROZEN_W6_ARMB_OOF_CALIBRATORS
    )

    with active_worker_lease_lock(downloads) as worker_lock_fd:
        res_id, write_budget, env_info = reserve_w7_traindev_run(
            downloads,
            run_id=run.name,
            git_commit=str(src["commit"]),
            clean_tree=not bool(src["dirty"]),
            command=f"run-w7-traindev:{mode}",
            arma_checkpoint=(
                arma_checkpoint if mode in {"both", "arma"} else None
            ),
            armb_checkpoint=(
                armb_checkpoint if mode in {"both", "armb"} else None
            ),
            tiny_fixture=tiny_fixture,
            runs_parent=runs,
        )
        status: Literal["completed", "failed", "aborted"] = "failed"
        actual_pages = 0
        unreaped_worker = False
        scratch = run / "scratch"
        try:
            run.mkdir(parents=True, exist_ok=False)
            write_budget.write_text_atomic(
                run / "environment.json",
                scrub_paths(
                    json.dumps(
                        {
                            "run_id": run.name,
                            "git_commit": src["commit"],
                            "clean_tree": not bool(src["dirty"]),
                            "environment": env_info,
                        },
                        indent=2,
                        sort_keys=True,
                    )
                )
                + "\n",
                run,
            )
            page_items, draft_xml_by_gid, blind_digests = (
                _read_blind_traindev_inputs_only(
                    traindev_root, verify_seal=not tiny_fixture
                )
            )
            actual_pages = len(page_items)

            crops_dir = scratch / "blind_crops"
            crops_dir.mkdir(parents=True, exist_ok=True)
            blind_by_gid: dict[
                str,
                dict[int, list[tuple[int, tuple[float, float, float, float]]]],
            ] = {g: {} for g in draft_xml_by_gid}
            coords_by_gid: dict[str, list[tuple[int, int]]] = {
                g: [] for g in draft_xml_by_gid
            }
            crop_boxes_by_gid: dict[
                str, list[tuple[float, float, float, float]]
            ] = {g: [] for g in draft_xml_by_gid}
            worker_pieces: list[dict[str, object]] = []
            pages_by_gid: dict[str, set[int]] = {
                g: set() for g in draft_xml_by_gid
            }
            for gid, pg_idx, raw_png in sorted(page_items):
                pages_by_gid.setdefault(gid, set()).add(pg_idx)
                with Image.open(io.BytesIO(raw_png)) as im:
                    gray = im.convert("L")
                    est_sp = _estimate_page_staff_space_blind(gray)
                    boxes = w5_detectors.detect_grand_staff_systems_blind(gray)
                    scale = 14.0 / est_sp
                    for s_i, (x0, y0, x1, y1, _) in enumerate(boxes, start=1):
                        slot = len(coords_by_gid.setdefault(gid, []))
                        coords_by_gid[gid].append((pg_idx, s_i))
                        crop_boxes_by_gid.setdefault(gid, []).append(
                            (x0, y0, x1, y1)
                        )
                        blind_by_gid.setdefault(gid, {}).setdefault(
                            pg_idx, []
                        ).append((slot, (x0, y0, x1, y1)))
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
                        res_im = crop_im.resize(
                            (rw, rh), Image.Resampling.BICUBIC
                        )
                        buf = io.BytesIO()
                        res_im.save(buf, format="PNG")
                        c_path = (
                            crops_dir / f"{gid}-p{pg_idx:02d}-s{s_i:02d}.png"
                        )
                        write_budget.write_bytes(c_path, buf.getvalue(), run)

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
                                    crops_dir
                                    / f"{gid}-p{pg_i:02d}-s{s_i:02d}.png"
                                ),
                            }
                            for pg_i, s_i in p_coords
                        ],
                    }
                )

            worker_units = max(
                1,
                sum(
                    max(1, len(cast("list[Any]", p["crops"])))
                    for p in worker_pieces
                ),
            )
            gpu_py = (
                python_override
                if python_override is not None
                else venv_python_path(downloads / "w6-gpu-venv")
            )
            raw_sys_by_arm: dict[str, dict[str, list[SystemDecodeResult]]] = {}
            if mode in {"both", "arma"}:
                lock_a = resolve_model_weight_lock("Qwen/Qwen3.5-2B")
                w_dir_a = downloads / "w6-model-weights" / lock_a.slug
                out_a = scratch / "arma_preds.json"
                _run_w7_worker_budgeted(
                    gpu_py,
                    {
                        "task": "infer_recognizer",
                        "arm": "arm-a",
                        "arm_a_family": _REPO_TO_ARM_A_FAMILY[lock_a.repo_id],
                        "weights_dir": (
                            str(w_dir_a) if w_dir_a.is_dir() else None
                        ),
                        "checkpoint_dir": str(arma_checkpoint.absolute()),
                        "lora": True,
                        "zero_shot_e0": False,
                        "resume_after_gap": True,
                        "heartbeat_per_system": True,
                        "max_new_tokens": max_new_tokens,
                        "num_beams": num_beams,
                        "pieces": worker_pieces,
                        "output_json": str(out_a),
                        "tiny_fixture": tiny_fixture,
                    },
                    scratch=scratch / "arma_work",
                    run_root=run,
                    write_budget=write_budget,
                    unit_count=worker_units,
                    worker_lock_fd=worker_lock_fd,
                    namespace_prefix=namespace_prefix,
                )
                dec_a = json.loads(out_a.read_text("utf-8"))["pieces"]
                raw_sys_by_arm["arma_resumed"] = {
                    g: _reconstruct_w7_system_results(dec_a[g]["systems"])
                    for g in sorted(pages_by_gid)
                }
                raw_sys_by_arm["arma_legacy_prefix"] = {
                    g: _simulate_legacy_prefix_cut(
                        raw_sys_by_arm["arma_resumed"][g]
                    )
                    for g in sorted(pages_by_gid)
                }

            if mode in {"both", "armb"}:
                out_b = scratch / "armb_preds.json"
                _run_w7_worker_budgeted(
                    gpu_py,
                    {
                        "task": "infer_recognizer",
                        "arm": "arm-b",
                        "checkpoint_dir": str(armb_checkpoint.absolute()),
                        "zero_shot_e0": False,
                        "resume_after_gap": True,
                        "heartbeat_per_system": True,
                        "max_new_tokens": max_new_tokens,
                        "num_beams": num_beams,
                        "pieces": worker_pieces,
                        "output_json": str(out_b),
                        "tiny_fixture": tiny_fixture,
                    },
                    scratch=scratch / "armb_work",
                    run_root=run,
                    write_budget=write_budget,
                    unit_count=worker_units,
                    worker_lock_fd=worker_lock_fd,
                    namespace_prefix=namespace_prefix,
                )
                dec_b = json.loads(out_b.read_text("utf-8"))["pieces"]
                raw_sys_by_arm["armb_resumed"] = {
                    g: _reconstruct_w7_system_results(dec_b[g]["systems"])
                    for g in sorted(pages_by_gid)
                }
                raw_sys_by_arm["armb_legacy_prefix"] = {
                    g: _simulate_legacy_prefix_cut(
                        raw_sys_by_arm["armb_resumed"][g]
                    )
                    for g in sorted(pages_by_gid)
                }

            raw_export: dict[str, object] = {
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
                    for g in sorted(pages_by_gid)
                }
                for ak, smap in sorted(raw_sys_by_arm.items())
                if ak.endswith("_resumed")
            }
            (run / "logs").mkdir(parents=True, exist_ok=True)
            write_budget.write_text_atomic(
                run / "logs" / "raw-system-predictions.json",
                json.dumps(raw_export, sort_keys=True, separators=(",", ":"))
                + "\n",
                run,
            )

            indep_draft_counts = {
                gid: _inspect_draft_xml_text(draft_xml_by_gid[gid])[1]
                for gid in sorted(pages_by_gid)
            }
            asm_by_arm: dict[str, dict[str, SystemCropAssemblyResult]] = {}
            cal_asm_by_arm: dict[str, dict[str, SystemCropAssemblyResult]] = {}
            loc_maps_by_arm: dict[
                str, dict[str, dict[tuple[int, int], int]]
            ] = {}
            rscores_by_arm: dict[str, dict[str, list[float]]] = {}
            bscores_by_arm: dict[str, dict[str, PredictionScore]] = {}
            bmeasures_by_arm: dict[str, list[stats.BlindDraftMeasure]] = {}
            blookup_by_arm: dict[
                str, dict[tuple[str, int], stats.BlindDraftMeasure]
            ] = {}
            aligned_d_by_arm: dict[str, dict[str, set[int]]] = {}
            frozen_flags_by_arm: dict[str, dict[str, set[tuple[str, int]]]] = {}

            for arm_key, sys_map in raw_sys_by_arm.items():
                cal_table = cal_arma if arm_key.startswith("arma") else cal_armb
                asm_by_arm[arm_key] = {}
                cal_asm_by_arm[arm_key] = {}
                loc_maps_by_arm[arm_key] = {}
                rscores_by_arm[arm_key] = {}
                bscores_by_arm[arm_key] = {}
                aligned_d_by_arm[arm_key] = {}
                blookup_by_arm[arm_key] = {}
                b_list: list[stats.BlindDraftMeasure] = []
                for gid in sorted(pages_by_gid):
                    asm, r_sc, lmap = system_results_to_segmented_assembly(
                        coords_by_gid.get(gid, []), sys_map[gid]
                    )
                    cal_asm = _apply_oof_calibrator(
                        asm, cal_table[_FOLD_BY_GID[gid]]
                    )
                    asm_by_arm[arm_key][gid] = asm
                    cal_asm_by_arm[arm_key][gid] = cal_asm
                    loc_maps_by_arm[arm_key][gid] = lmap
                    rscores_by_arm[arm_key][gid] = r_sc
                    b_sc, b_ms, al_set = rank_blind_draft_windowed(
                        gid,
                        cal_asm,
                        blind_coords=coords_by_gid.get(gid, []),
                        draft_xml=draft_xml_by_gid[gid],
                    )
                    bscores_by_arm[arm_key][gid] = b_sc
                    aligned_d_by_arm[arm_key][gid] = al_set
                    b_list.extend(b_ms)
                    for bm in b_ms:
                        blookup_by_arm[arm_key][(gid, bm.draft_ordinal)] = bm
                bmeasures_by_arm[arm_key] = b_list
                frozen_flags_by_arm[arm_key] = stats.rank_second_reader_flags(
                    b_list
                )

            if (
                "arma_resumed" in bmeasures_by_arm
                and "armb_resumed" in bmeasures_by_arm
            ):
                routed_ms, union_ms = combine_two_reader_blind_measures(
                    bmeasures_by_arm["arma_resumed"],
                    bmeasures_by_arm["armb_resumed"],
                    primary_aligned=aligned_d_by_arm["arma_resumed"],
                    complement_aligned=aligned_d_by_arm["armb_resumed"],
                )
                frozen_flags_by_arm["multi_routed_arma_then_armb"] = (
                    stats.rank_second_reader_flags(routed_ms)
                )
                frozen_flags_by_arm["multi_union_max_arma_armb"] = (
                    stats.rank_second_reader_flags(union_ms)
                )

            frozen_serializable = {
                ak: {
                    bk: sorted(f"{g}:{m}" for g, m in fset)
                    for bk, fset in fmap.items()
                }
                for ak, fmap in sorted(frozen_flags_by_arm.items())
            }
            frozen_bytes = json.dumps(
                frozen_serializable, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
            frozen_flags_sha256 = hashlib.sha256(frozen_bytes).hexdigest()

            if not tiny_fixture:
                _verify_frozen_w6_oof_calibrators(runs)
            td_root = open_verified_traindev_root(traindev_root)
            for rel, blind_sha in blind_digests.items():
                verified_bytes = td_root.read_verified_leaf_bytes(rel)
                if hashlib.sha256(verified_bytes).hexdigest() != blind_sha:
                    msg = f"blind-phase digest mismatch on {rel}"
                    raise StopConditionError(msg)

            manifest = json.loads(
                td_root.read_verified_leaf_bytes("traindev-manifest.json")
            )
            pieces_meta: list[dict[str, Any]] = manifest["pieces"]
            if {str(p["gold_id"]) for p in pieces_meta} != TRAINDEV_GOLD_IDS:
                msg = "traindev-manifest.json piece set mismatch"
                raise StopConditionError(msg)
            pm_by_gid = {str(p["gold_id"]): dict(p) for p in pieces_meta}
            for pm in pm_by_gid.values():
                pm.setdefault("split", "TRAIN_DEV")
                pm.setdefault("book_cohort", "book1")
            oracle_by_gid = {
                gid: _oracle_partition(
                    pm, {int(s["page_index"]) for s in pm["systems"]}
                )
                for gid, pm in pm_by_gid.items()
            }
            accepted_by_gid = {
                gid: td_root.read_verified_leaf_bytes(
                    f"gold/{gid}/accepted.musicxml"
                ).decode("utf-8")
                for gid in sorted(pm_by_gid)
            }
            draft_scores_all = {
                gid: score_prediction(
                    draft_xml_by_gid[gid], accepted_by_gid[gid]
                )
                for gid in sorted(pm_by_gid)
            }

            arm_summaries: dict[str, object] = {}
            cscores_by_arm: dict[str, dict[str, PredictionScore]] = {}
            raw_gm_by_arm: dict[str, dict[tuple[str, int], float]] = {}
            cal_gm_by_arm: dict[str, dict[tuple[str, int], float]] = {}
            for arm_key in sorted(raw_sys_by_arm):
                s_out, c_scs, r_gm, c_gm = _score_arm_post_freeze(
                    label=arm_key,
                    assemblies=asm_by_arm[arm_key],
                    cal_assemblies=cal_asm_by_arm[arm_key],
                    raw_scores_by_gid=rscores_by_arm[arm_key],
                    sys_results_by_gid=raw_sys_by_arm[arm_key],
                    frozen_flags=frozen_flags_by_arm[arm_key],
                    aligned_draft_by_gid=aligned_d_by_arm[arm_key],
                    blind_by_gid=blind_by_gid,
                    pm_by_gid=pm_by_gid,
                    oracle_by_gid=oracle_by_gid,
                    accepted_by_gid=accepted_by_gid,
                    draft_scores_all=draft_scores_all,
                    indep_draft_counts=indep_draft_counts,
                )
                arm_summaries[arm_key] = s_out
                cscores_by_arm[arm_key] = c_scs
                raw_gm_by_arm[arm_key] = r_gm
                cal_gm_by_arm[arm_key] = c_gm

            primary_key = (
                "arma_resumed"
                if "arma_resumed" in raw_sys_by_arm
                else "armb_resumed"
            )
            reader_id = (
                "w7-resumed-Qwen--Qwen3.5-2B@15852e8c16"
                if primary_key == "arma_resumed"
                else "w7-resumed-MonkeyOCRv2-S@8efa4f856a"
            )
            n_sidecar, n_disc = _emit_w7_sidecar_and_discrepancy_logs(
                run=run,
                write_budget=write_budget,
                reader_id=reader_id,
                pm_by_gid=pm_by_gid,
                assemblies=asm_by_arm[primary_key],
                loc_maps=loc_maps_by_arm[primary_key],
                sys_results_by_gid=raw_sys_by_arm[primary_key],
                coords_by_gid=coords_by_gid,
                crop_boxes_by_gid=crop_boxes_by_gid,
                blind_scores=bscores_by_arm[primary_key],
                cand_scores=cscores_by_arm[primary_key],
                draft_scores=draft_scores_all,
                indep_draft_counts=indep_draft_counts,
                raw_conf_by_gm=raw_gm_by_arm[primary_key],
                cal_conf_by_gm=cal_gm_by_arm[primary_key],
                blind_lookup=blookup_by_arm[primary_key],
                frozen_flags=frozen_flags_by_arm[primary_key],
            )

            multi_summaries: dict[str, object] = {}
            if "arma_resumed" in raw_sys_by_arm:
                d_tabs_conv = [
                    _piece_table_from_score(
                        pm_by_gid[g],
                        draft_scores_all[g],
                        l1_converged_only=True,
                    )
                    for g in sorted(pm_by_gid)
                ]
                d_tabs_all = [
                    _piece_table_from_score(
                        pm_by_gid[g],
                        draft_scores_all[g],
                        l1_converged_only=False,
                    )
                    for g in sorted(pm_by_gid)
                ]
                for m_key in (
                    "multi_routed_arma_then_armb",
                    "multi_union_max_arma_armb",
                ):
                    if m_key not in frozen_flags_by_arm:
                        continue
                    sr_c = _evaluate_second_reader_recall(
                        gids=sorted(pm_by_gid),
                        d_list=d_tabs_conv,
                        c_list=d_tabs_conv,
                        draft_scores=draft_scores_all,
                        indep_draft_counts=indep_draft_counts,
                        flags=frozen_flags_by_arm[m_key],
                        survivor_anchors=set(),
                        survivor_spans=set(),
                    )
                    sr_a = _evaluate_second_reader_recall(
                        gids=sorted(pm_by_gid),
                        d_list=d_tabs_all,
                        c_list=d_tabs_all,
                        draft_scores=draft_scores_all,
                        indep_draft_counts=indep_draft_counts,
                        flags=frozen_flags_by_arm[m_key],
                        survivor_anchors=set(),
                        survivor_spans=set(),
                    )
                    multi_summaries[m_key] = {
                        "second_reader_converged": {
                            k: v
                            for k, v in sr_c.items()
                            if not k.startswith("c_prime_")
                        },
                        "second_reader_all": {
                            k: v
                            for k, v in sr_a.items()
                            if not k.startswith("c_prime_")
                        },
                        "union_aligned_draft_measures": sum(
                            len(
                                aligned_d_by_arm["arma_resumed"].get(g, set())
                                | aligned_d_by_arm["armb_resumed"].get(g, set())
                            )
                            for g in sorted(pm_by_gid)
                        ),
                    }

            d_tabs_all_ref = [
                _piece_table_from_score(
                    pm_by_gid[g], draft_scores_all[g], l1_converged_only=False
                )
                for g in sorted(pm_by_gid)
            ]
            d_tabs_conv_ref = [
                _piece_table_from_score(
                    pm_by_gid[g], draft_scores_all[g], l1_converged_only=True
                )
                for g in sorted(pm_by_gid)
            ]
            report = {
                "schema": "omr-w7-traindev-eval-v1",
                "evidence_role": "traindev_development_ablation",
                "run_id": run.name,
                "git_commit": src["commit"],
                "clean_tree": not bool(src["dirty"]),
                "split": "TRAIN_DEV",
                "test_touches": 0,
                "pieces": len(pm_by_gid),
                "pages": actual_pages,
                "sidecar_rows": n_sidecar,
                "discrepancy_rows": n_disc,
                "frozen_flags_before_reveal_sha256": frozen_flags_sha256,
                "draft_baseline_layer1_all": stats.overall_rate(d_tabs_all_ref),
                "draft_baseline_layer1_converged": stats.overall_rate(
                    d_tabs_conv_ref
                ),
                "arms": arm_summaries,
                "multi_reader": multi_summaries,
            }
            sanitized = (
                scrub_paths(json.dumps(report, indent=2, sort_keys=True)) + "\n"
            )
            write_budget.write_text_atomic(
                run / "report" / "w7-traindev-eval.json", sanitized, run
            )
            status = "completed"
            return json.loads(sanitized)
        except WorkerUnreapedError:
            unreaped_worker = True
            raise
        except KeyboardInterrupt:
            status = "aborted"
            raise
        finally:
            if not unreaped_worker:
                shutil.rmtree(scratch, ignore_errors=True)
                settle_w7_traindev_run(
                    downloads,
                    res_id,
                    status=status,
                    actual_pages=actual_pages,
                    write_budget=write_budget,
                    runs_parent=runs,
                )
