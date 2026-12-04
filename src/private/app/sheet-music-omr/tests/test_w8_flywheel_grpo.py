"""Scenario and contract tests for W8 flywheel, token caps, GRPO and ledgers."""

from __future__ import annotations

import hashlib
import io
import json
import threading
from typing import TYPE_CHECKING, Any

import pytest
from PIL import Image

from sheet_music_omr.edition import split_segment_around_review_markers
from sheet_music_omr.evaluation import copista, stats
from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.model import SystemDocument
from sheet_music_omr.parser import parse_document
from sheet_music_omr.semantics import validate_document
from sheet_music_omr.training import (
    asset_locks,
    w7_ledgers,
    w7_runner,
    w8_ledgers,
    w8_runner,
)
from sheet_music_omr.training import ledgers as base_ledgers
from sheet_music_omr.training.copista_per_system import (
    OracleSystem,
    WorkerOutcome,
    partition_oracle_systems,
)
from sheet_music_omr.training.decoding import (
    MAX_MEASURE_TOKENS,
    BeamCandidate,
    Calibrator,
    decode_piece_systems_blind,
    decode_system_constrained,
)
from sheet_music_omr.training.models import TextScore2DomainTokenizer
from sheet_music_omr.training.w7_ledgers import (
    issue_authoritative_pilot_test_lease,
    reconcile_run_ledger,
)
from sheet_music_omr.training.w7_runner import (
    combine_two_reader_blind_measures,
    derive_blind_draft_windows,
    rank_blind_draft_windowed,
    system_results_to_segmented_assembly,
)
from sheet_music_omr.training.w8_ledgers import (
    W8_RUN_LEDGER_NAME,
    reserve_w8_run,
    settle_w8_run,
    verify_all_ten_w1_to_w7_ledgers,
)
from sheet_music_omr.training.w8_runner import (
    PINNED_W6_ARMB_50K_FILES_SHA256,
    _build_clean_primary_blind_for_routing,
    _decode_arm_across_folds,
    _digest_worker_crops,
    _extract_blind_crops_into_scratch,
    _load_provenance_checked_calibrator_table,
    _rank_flags_per_fold_disjoint,
    _verify_reused_arm_crops,
    _write_once_json,
    write_w8_pilot_final_preregistration,
)
from sheet_music_omr.training.w8_worker import (
    W8_MAX_MEASURE_TOKENS,
    W8_MAX_SYSTEM_TOKENS,
    _build_3_to_1_schedule,
    compute_two_stage_token_cap_audit,
    compute_verifiable_system_reward,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path


def _dense_system_text(note_count: int = 64) -> str:
    # Build a valid 4/4 measure with 64 sixty-fourth notes (~384 domain tokens)
    events = " ".join("C4/64[up]" for _ in range(note_count))
    return (
        "format: text-score/2\n"
        "key: 0\n"
        "time: 4/4\n"
        "clefs: G2 F4\n"
        "carry: octave\n"
        "page: 1\n"
        "system: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 1 right=final\n"
        f"1.1: {events}\n"
        "2.1: C3/1\n"
    )


def test_w8_extension_locks_and_two_stage_token_caps(tmp_path: Path) -> None:
    """Dense measure (>192 tokens) fails W6 cap and passes W8 (768, 3072)."""
    sha = asset_locks.compute_w8_extension_lock_sha256()
    assert len(sha) == 64  # noqa: PLR2004
    assert len(asset_locks.W8_EXTRA_GPU_WHEELS) == 5  # noqa: PLR2004
    assert asset_locks.W8_CAUSAL_CONV1D_SDIST_LOCK.version == "1.7.0"

    dense_txt = _dense_system_text()
    tok = TextScore2DomainTokenizer()
    pieces = list(tok.pieces(tok.encode(dense_txt)))
    assert MAX_MEASURE_TOKENS < len(pieces) < W8_MAX_MEASURE_TOKENS

    # Default (192, 1536) caps reject with length_cap
    res_192 = decode_piece_systems_blind(
        [(1, 1)],
        lambda _i, _p, _c: [BeamCandidate(-1.0, tuple(pieces))],
        expected_systems=1,
        resume_after_gap=True,
    )
    assert not res_192.systems[0].valid
    assert res_192.systems[0].abstention_reason == "length_cap"

    # Opt-in W8 (768, 3072) caps accept cleanly
    res_768 = decode_piece_systems_blind(
        [(1, 1)],
        lambda _i, _p, _c: [BeamCandidate(-1.0, tuple(pieces))],
        expected_systems=1,
        resume_after_gap=True,
        max_measure_tokens=W8_MAX_MEASURE_TOKENS,
        max_system_tokens=W8_MAX_SYSTEM_TOKENS,
    )
    assert res_768.systems[0].valid
    assert res_768.systems[0].document is not None

    crops_jsonl = tmp_path / "crops.jsonl"
    crops_jsonl.write_text(
        json.dumps(
            {
                "variant_id": "v1",
                "system_index": 0,
                "is_final_system": True,
                "page_system_tuple": [1, 1],
                "target_text_v2": dense_txt,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    audit = compute_two_stage_token_cap_audit(
        crops_jsonl, verify_synth_val_sha256=False
    )
    assert audit["domain_tokenizer"]["two_stage_pass_rate"] == 1.0


def test_w8_verifiable_reward_and_3_to_1_schedule() -> None:
    """Reward scores exact, perturbed, duration-invalid and truncated text."""
    ref = (
        "format: text-score/2\n"
        "key: 0\n"
        "time: 4/4\n"
        "clefs: G2 F4\n"
        "carry: octave\n"
        "page: 1\n"
        "system: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 1\n"
        "1.1: C4/4 D4/4 E4/2\n"
        "2.1: C3/1\n"
    )
    exact = compute_verifiable_system_reward(
        ref, ref, expected_page_system=(1, 1), clean_eos=True
    )
    assert exact["reward"] == 1.0
    assert exact["d_norm"] == 0.0

    perturbed = compute_verifiable_system_reward(
        ref.replace("C4/4", "G4/4"),
        ref,
        expected_page_system=(1, 1),
        clean_eos=True,
    )
    assert 0.70 <= perturbed["reward"] < 1.0  # noqa: PLR2004
    assert 0.0 < perturbed["d_norm"] <= 1.0

    dur_bad = compute_verifiable_system_reward(
        ref.replace("E4/2", "E4/4"),
        ref,
        expected_page_system=(1, 1),
        clean_eos=True,
    )
    assert dur_bad["parse_valid"] == 1.0
    assert dur_bad["duration_valid"] == 0.0
    assert dur_bad["reward"] == pytest.approx(0.40)

    trunc = compute_verifiable_system_reward(
        ref[:40], ref, expected_page_system=(1, 1), clean_eos=False
    )
    assert trunc["reward"] == 0.0

    # Valid single split-measure crop scores 1.0 on exact match (not penalized)
    split_ref = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 1 to=1/2\n1.1: C4/4[up] D4/4[up]\n2.1: C3/2[up]\n"
    )
    split_exact = compute_verifiable_system_reward(
        split_ref, split_ref, expected_page_system=(1, 1), clean_eos=True
    )
    assert split_exact["duration_valid"] == 1.0
    assert split_exact["reward"] == 1.0

    # Complete bar + wrong trailing split fragment must NOT be pruned to 1.0
    mixed_ref = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 1\n1.1: C4/1\n2.1: C3/1\n"
        "m 2 to=1/2\n1.1: E4/2[up]\n2.1: G2/2[up]\n"
    )
    mixed_wrong_tail = mixed_ref.replace("E4/2[up]", "A4/2[up]")
    mixed_rep = compute_verifiable_system_reward(
        mixed_wrong_tail, mixed_ref, expected_page_system=(1, 1), clean_eos=True
    )
    assert mixed_rep["d_norm"] > 0.0
    assert mixed_rep["reward"] < 1.0

    # Continuation crop with nonzero incoming offset (from=1/2) scores 1.0
    cont_ref = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 2\n"
        'carry-in: {"measure":1,"offset":"1/2",'
        '"event_counts":{"1.1":2,"2.1":1},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 1 from=1/2 right=final\n1.1: E4/4[up] F4/4[up]\n2.1: G2/2[up]\n"
    )
    cont_exact = compute_verifiable_system_reward(
        cont_ref, cont_ref, expected_page_system=(1, 2), clean_eos=True
    )
    assert cont_exact["duration_valid"] == 1.0
    assert cont_exact["reward"] == 1.0

    synth = [{"variant_id": f"s{i}", "engine": "verovio"} for i in range(6)]
    real = [{"variant_id": f"r{i}"} for i in range(2)]
    sched = _build_3_to_1_schedule(synth, real, seed=7)
    kinds = [k for _, k in sched]
    assert kinds == [
        "synth",
        "synth",
        "synth",
        "real",
        "synth",
        "synth",
        "synth",
        "real",
    ]


def test_w8_ledgers_and_single_pilot_touch_gate(  # noqa: PLR0915
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W8 enforces 10-ledger preservation, Pilot.Issue touch 2/3, and gate."""
    base = tmp_path / "ext"
    downloads = base / "downloads"
    runs = base / "runs"
    downloads.mkdir(parents=True)
    runs.mkdir(parents=True)

    # Seed synthetic W1-W7 ledgers matching monkeypatched expected digests
    touch_lines = []
    for i in range(6):
        touch_lines.append(
            json.dumps(
                {
                    "run_id": f"s0-{i // 2}",
                    "utc": "2026-04-01T00:00:00+00:00",
                    "git_commit": "0" * 40,
                    "code_tree_sha256": "1" * 64,
                    "reader_id": (
                        "agent-build-01"
                        if i % 2 == 0
                        else "copista-28m@44464d1"
                    ),
                    "reader_sha256": "2" * 64,
                    "weights_sha256": "3" * 64,
                    "split": "TEST",
                    "piece_count": 7,
                    "command": ["s0"],
                }
            )
            + "\n"
        )
    line7 = (
        json.dumps(
            {
                "purpose": "W6-pilot-final",
                "reservation_id": "w6-res-1",
                "run_id": "w6-pilot-final-1",
                "split": "TEST",
                "pilot_touch_index": 1,
                "preregistration_sha256": "4" * 64,
                "utc": "2026-04-10T00:00:00+00:00",
            }
        )
        + "\n"
    )
    sha6 = hashlib.sha256("".join(touch_lines).encode("utf-8")).hexdigest()
    raw7 = "".join([*touch_lines, line7]).encode("utf-8")
    (downloads / "w2-touch-log.jsonl").write_bytes(raw7)
    sha7 = hashlib.sha256(raw7).hexdigest()
    monkeypatch.setattr(copista, "PRESERVED_W2_S0_TOUCH_LOG_SHA256", sha6)

    sb_rl_bytes = (
        json.dumps(
            {
                "event": "started",
                "status": "started",
                "reservation_id": "w6-res-1",
                "kind": "pilot_final_test",
                "purpose": "W6-pilot-final",
                "run_id": "w6-pilot-final-1",
                "git_commit": "a" * 40,
                "command": "run-w6-pilot-final",
            }
        )
        + "\n"
        + json.dumps(
            {
                "event": "settled",
                "reservation_id": "w6-res-1",
                "status": "completed",
            }
        )
        + "\n"
    ).encode("utf-8")
    (downloads / "w6-slice-b-run-ledger.jsonl").write_bytes(sb_rl_bytes)

    monkeypatch.setattr(
        base_ledgers, "verify_prior_campaign_ledgers", lambda _d: {}
    )
    monkeypatch.setattr(
        w8_ledgers, "verify_prior_campaign_ledgers", lambda _d: {}
    )
    monkeypatch.setattr(w7_ledgers, "PRESERVED_W2_TOUCH_LOG_7LINE_SHA256", sha7)
    monkeypatch.setattr(w8_ledgers, "PRESERVED_W2_TOUCH_LOG_7LINE_SHA256", sha7)

    for fname in (
        "w6-slice-a-download-ledger.json",
        "w6-slice-a-run-ledger.jsonl",
    ):
        b = f'{{"file":"{fname}"}}\n'.encode()
        (downloads / fname).write_bytes(b)
        monkeypatch.setitem(
            w8_ledgers.PRESERVED_SLICE_A_LEDGER_SHA256S,
            fname,
            hashlib.sha256(b).hexdigest(),
        )
    for fname, attr in (
        (
            "w6-slice-b-download-ledger.json",
            "PRESERVED_W6_SLICE_B_DOWNLOAD_LEDGER_SHA256",
        ),
        (
            "w7-traindev-run-ledger.jsonl",
            "PRESERVED_W7_TRAINDEV_RUN_LEDGER_SHA256",
        ),
    ):
        b = f'{{"file":"{fname}"}}\n'.encode()
        (downloads / fname).write_bytes(b)
        monkeypatch.setattr(w8_ledgers, attr, hashlib.sha256(b).hexdigest())
    monkeypatch.setattr(
        w8_ledgers,
        "PRESERVED_W6_SLICE_B_RUN_LEDGER_SHA256",
        hashlib.sha256(sb_rl_bytes).hexdigest(),
    )

    verified = verify_all_ten_w1_to_w7_ledgers(downloads)
    assert len(verified) == 6  # noqa: PLR2004

    res_id, idx = reserve_w8_run(
        downloads,
        runs,
        kind="setup_venv",
        run_id="w8-setup-1",
        git_commit="b" * 40,
        clean_tree=True,
        command="setup-w8-gpu-venv",
        purpose="setup_w8_gpu_venv",
    )
    assert idx == 1
    settle_w8_run(
        downloads, reservation_id=res_id, status="completed", runs_parent=runs
    )

    # Preregistration gate rejects non-qualifying eval
    bad_eval = runs / "w8-eval-bad"
    (bad_eval / "report").mkdir(parents=True)
    (bad_eval / "report" / "w8-traindev-eval.json").write_text(
        json.dumps(
            {"qualifies_for_w8_pilot_final": False, "passes_g2_all_ok": True}
        ),
        encoding="utf-8",
    )
    (bad_eval / "report" / "oof-calibrators.json").write_text(
        "{}", encoding="utf-8"
    )
    dummy_ckpt = runs / "w8-ckpt"
    dummy_ckpt.mkdir()
    (dummy_ckpt / "adapter.safetensors").write_bytes(b"ok")
    req_p = base / "req.json"
    req_p.write_text("{}", encoding="utf-8")
    with pytest.raises(StopConditionError, match="failed TRAIN_DEV/G2 gate"):
        write_w8_pilot_final_preregistration(
            base / "prereg.json",
            qualifying_eval_dir=bad_eval,
            arma_production_checkpoint=dummy_ckpt,
            armb_production_checkpoint=None,
            req012_manifest_path=req_p,
            s0_overlay_qa_path=req_p,
        )

    # Preregistration gate rejects salvage eval lacking implicit_tuplet_recovery
    stale_salvage = runs / "w8-eval-stale-salvage"
    (stale_salvage / "report").mkdir(parents=True)
    (stale_salvage / "report" / "w8-traindev-eval.json").write_text(
        json.dumps(
            {
                "qualifies_for_w8_pilot_final": True,
                "passes_g2_all_ok": True,
                "strictly_beats_w7_formal4": True,
                "salvage_measures": True,
                "lineage_verified": True,
                "evaluated_armb_checkpoint_sha256": {"a": "1"},
                "parent_comparison_gate": {
                    "passes_g2_vs_parent": True,
                    "improves_over_parent": True,
                },
            }
        ),
        encoding="utf-8",
    )
    (stale_salvage / "report" / "oof-calibrators.json").write_text(
        "{}", encoding="utf-8"
    )
    with pytest.raises(
        StopConditionError, match="requires passing parent gate"
    ):
        write_w8_pilot_final_preregistration(
            base / "prereg-stale.json",
            qualifying_eval_dir=stale_salvage,
            arma_production_checkpoint=dummy_ckpt,
            armb_production_checkpoint=None,
            req012_manifest_path=req_p,
            s0_overlay_qa_path=req_p,
        )

    # Malformed string "false" with salvage disabled is also rejected
    malformed_unsalv = runs / "w8-eval-malformed-bool"
    (malformed_unsalv / "report").mkdir(parents=True)
    (malformed_unsalv / "report" / "w8-traindev-eval.json").write_text(
        json.dumps(
            {
                "qualifies_for_w8_pilot_final": True,
                "passes_g2_all_ok": True,
                "strictly_beats_w7_formal4": True,
                "salvage_measures": "false",
            }
        ),
        encoding="utf-8",
    )
    (malformed_unsalv / "report" / "oof-calibrators.json").write_text(
        "{}", encoding="utf-8"
    )
    with pytest.raises(StopConditionError, match="non-boolean"):
        write_w8_pilot_final_preregistration(
            base / "prereg-malformed.json",
            qualifying_eval_dir=malformed_unsalv,
            arma_production_checkpoint=dummy_ckpt,
            armb_production_checkpoint=None,
            req012_manifest_path=req_p,
            s0_overlay_qa_path=req_p,
        )

    # Pilot.Issue records pilot_touch_index == 2 and blocks a 2nd start
    pilot_rid = issue_authoritative_pilot_test_lease(
        downloads,
        run_ledger_path=downloads / W8_RUN_LEDGER_NAME,
        run_id="w8-pilot-final-1",
        git_commit="c" * 40,
        code_tree_sha256="d" * 64,
        reader_id="w8-reader",
        reader_sha256="e" * 64,
        weights_sha256="f" * 64,
        command=["run-w8-pilot-final"],
        purpose="W8-pilot-final",
        preregistration_sha256="9" * 64,
        expected_spent_pilot=1,
        max_target_pilot_starts=1,
    )
    assert len(pilot_rid) == 32  # noqa: PLR2004
    line8 = json.loads(
        (downloads / "w2-touch-log.jsonl").read_text("utf-8").splitlines()[-1]
    )
    assert line8["pilot_touch_index"] == 2  # noqa: PLR2004
    assert line8["pilot_touch_cap"] == 5  # noqa: PLR2004
    # Crash recovery settles unsettled W8 pilot start with zero touch refund
    rec = reconcile_run_ledger(
        downloads, run_ledger_path=downloads / W8_RUN_LEDGER_NAME
    )
    assert rec["reconciled_aborted_reservations"] == [pilot_rid]
    assert verify_all_ten_w1_to_w7_ledgers(downloads, allow_w8_pilot_touch=True)

    with pytest.raises(StopConditionError, match="expected 1 prior pilot"):
        issue_authoritative_pilot_test_lease(
            downloads,
            run_ledger_path=downloads / W8_RUN_LEDGER_NAME,
            run_id="w8-pilot-final-2",
            git_commit="c" * 40,
            code_tree_sha256="d" * 64,
            reader_id="w8-reader",
            reader_sha256="e" * 64,
            weights_sha256="f" * 64,
            command=["run-w8-pilot-final"],
            purpose="W8-pilot-final-retry",
            preregistration_sha256="9" * 64,
            expected_spent_pilot=1,
            max_target_pilot_starts=1,
        )

    # Future waves can spend touches 3..5 / 5, while touch 6 is hard-blocked
    fut_rl = downloads / "w9-run-ledger.jsonl"
    for next_touch in (3, 4, 5):
        issue_authoritative_pilot_test_lease(
            downloads,
            run_ledger_path=fut_rl,
            run_id=f"future-pilot-{next_touch}",
            git_commit="c" * 40,
            code_tree_sha256="d" * 64,
            reader_id="future-reader",
            reader_sha256="e" * 64,
            weights_sha256="f" * 64,
            command=["run-future-pilot"],
            purpose=f"W{next_touch + 6}-pilot-final",
            preregistration_sha256="9" * 64,
            expected_spent_pilot=None,
            max_target_pilot_starts=None,
        )
        reconcile_run_ledger(downloads, run_ledger_path=fut_rl)
    assert (
        copista.verify_w2_touch_log_bytes(
            (downloads / "w2-touch-log.jsonl").read_bytes(),
            slice_b_run_ledger_path=downloads / "w6-slice-b-run-ledger.jsonl",
        )
        == copista.MAX_PILOT_TEST_TOUCHES
    )
    with pytest.raises(StopConditionError, match="5-touch pilot TEST cap"):
        issue_authoritative_pilot_test_lease(
            downloads,
            run_ledger_path=fut_rl,
            run_id="future-pilot-6",
            git_commit="c" * 40,
            code_tree_sha256="d" * 64,
            reader_id="future-reader",
            reader_sha256="e" * 64,
            weights_sha256="f" * 64,
            command=["run-future-pilot"],
            purpose="W12-pilot-final",
            preregistration_sha256="9" * 64,
            expected_spent_pilot=None,
            max_target_pilot_starts=None,
        )


def test_w8_per_fold_disjoint_ranking_and_calibrator_provenance(
    tmp_path: Path,
) -> None:
    """Fold-disjoint ranking isolates folds; adapted cals are rejected."""
    # Fold 0 (gold-07: 5 measures -> 1 slot) vs Fold 1 (gold-16: 5 -> 1 slot)
    measures = [
        *[stats.BlindDraftMeasure("gold-07", m, 1, 0.2) for m in range(1, 6)],
        *[stats.BlindDraftMeasure("gold-16", m, 9, 0.9) for m in range(1, 6)],
    ]
    disjoint = _rank_flags_per_fold_disjoint(measures)
    assert any(g == "gold-07" for g, _ in disjoint["at_20pct"])
    assert any(g == "gold-16" for g, _ in disjoint["at_20pct"])

    # Adapted-branch calibrator JSON is rejected for pre-Reveal fold calibration
    bad_cal = tmp_path / "adapted-cal.json"
    bad_cal.write_text(
        json.dumps(
            {
                "schema": "omr-w8-oof-calibrators-v1",
                "source_branch_kind": "real_train_adapted",
                "fold_calibrators": {},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(StopConditionError, match="w8_0_zero_retrain"):
        _load_provenance_checked_calibrator_table(
            bad_cal, require_w8_0_binding=True
        )
    with pytest.raises(StopConditionError, match="requires an explicit"):
        _load_provenance_checked_calibrator_table(
            None, require_w8_0_binding=True
        )

    # Atomic O_CREAT | O_EXCL write-once refuses overwrite
    wo_path = tmp_path / "write_once.json"
    _write_once_json(wo_path, {"ok": True})
    with pytest.raises(StopConditionError, match="already exists"):
        _write_once_json(wo_path, {"ok": False})

    # Split-measure carry propagation in compute_two_stage_token_cap_audit
    s1 = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 1 to=1/2\n"
        "1.1: " + " ".join("C4/64[up]" for _ in range(32)) + "\n2.1: C3/2[up]\n"
    )
    s2 = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 2\n"
        'carry-in: {"measure":1,"offset":"1/2",'
        '"event_counts":{"1.1":32,"2.1":1},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 1 from=1/2 right=final\n"
        "1.1: " + " ".join("D4/64[up]" for _ in range(32)) + "\n2.1: G2/2[up]\n"
    )
    split_crops = tmp_path / "split_crops.jsonl"
    split_crops.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "variant_id": "vsplit",
                        "system_index": 0,
                        "is_final_system": False,
                        "page_system_tuple": [1, 1],
                        "target_text_v2": s1,
                    }
                ),
                json.dumps(
                    {
                        "variant_id": "vsplit",
                        "system_index": 1,
                        "is_final_system": True,
                        "page_system_tuple": [1, 2],
                        "target_text_v2": s2,
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    # Each half ~200 tokens; combined > 380 -> fails at 250, passes at 768
    aud_250 = compute_two_stage_token_cap_audit(
        split_crops,
        max_measure_tokens=250,
        max_system_tokens=3072,
        verify_synth_val_sha256=False,
    )
    assert aud_250["domain_tokenizer"]["passed_both_stages"] == 1
    aud_768 = compute_two_stage_token_cap_audit(
        split_crops,
        max_measure_tokens=768,
        max_system_tokens=3072,
        verify_synth_val_sha256=False,
    )
    assert aud_768["domain_tokenizer"]["passed_both_stages"] == 2  # noqa: PLR2004
    # Exact EOS slot boundary: if system token cap equals exact len(pieces),
    # Stage 1 fails because 1 slot is reserved for EOS!
    tok = TextScore2DomainTokenizer()
    max_len = max(
        len(list(tok.pieces(tok.encode(s1)))),
        len(list(tok.pieces(tok.encode(s2)))),
    )
    aud_exact_no_eos = compute_two_stage_token_cap_audit(
        split_crops,
        max_measure_tokens=768,
        max_system_tokens=max_len,
        verify_synth_val_sha256=False,
    )
    assert (
        aud_exact_no_eos["domain_tokenizer"]["stage1_measure_budget_failures"]
        >= 1
    )
    aud_exact_with_eos = compute_two_stage_token_cap_audit(
        split_crops,
        max_measure_tokens=768,
        max_system_tokens=max_len + 1,
        verify_synth_val_sha256=False,
    )
    assert (
        aud_exact_with_eos["domain_tokenizer"]["stage1_measure_budget_failures"]
        == 0
    )


def test_w8_arm_a_recorded_transition_scores_without_gpu_score_stack() -> None:
    """Verify beam-reordered and early-EOS transition score lookup."""
    from sheet_music_omr.training.slice_b_worker import (  # noqa: PLC0415
        _resolve_arm_a_transition_scores,
    )

    class _Arr:
        def __init__(self, rows: list[list[int]]) -> None:
            self._rows = rows
            self.shape = (len(rows), len(rows[0]))

        def __getitem__(self, idx: tuple[int, slice]) -> _Arr:
            r, sl = idx
            return _Arr([self._rows[r][sl]])

        def cpu(self) -> _Arr:
            return self

        def tolist(self) -> list[int] | list[list[int]]:
            return self._rows[0] if len(self._rows) == 1 else self._rows

    class _Gen:
        # prompt_len=2, 3 generated steps across 2 beams
        sequences = _Arr([[90, 91, 10, 20, 99], [90, 91, 11, 21, 31]])
        # Beam 0 finished at step 1 (step 2 beam_idx == -1 -> 0.0)
        # Beam 1 switched from src beam 1 -> 0 -> 1
        beam_indices = _Arr([[0, 0, -1], [1, 0, 1]])

        def __init__(self) -> None:
            self.shape = (2, 5)

    recorded = [
        [({10: -0.25, 11: -0.9}, -0.9), ({11: -0.5, 10: -1.2}, -1.2)],
        [({20: -0.1, 21: -0.4}, -0.4), ({20: -0.8, 21: -0.9}, -0.9)],
        # Step 2 beam 1 exercises >keep_k tie fallback (tid 999 -> kth_lp -0.3)
        [({31: -0.7}, -0.7), ({30: -0.3}, -0.3)],
    ]
    resolved = _resolve_arm_a_transition_scores(
        object(),
        _Gen(),
        prompt_len=2,
        num_beams=2,
        recorded_steps=recorded,
    )
    assert resolved[0] == [-0.25, -0.1, 0.0]
    assert resolved[1] == [-0.5, -0.4, -0.3]


def test_w8_sequence_token_logprobs_chunked_gradient_parity() -> None:
    """Verify >256-token partial-chunk forward & backward parity vs fp32."""
    torch_mod = pytest.importorskip("torch")
    from types import SimpleNamespace  # noqa: PLC0415

    from sheet_music_omr.training.w8_worker import (  # noqa: PLC0415
        _sequence_token_logprobs,
    )

    torch_mod.manual_seed(7)
    # 5 prompt tokens + 300 generated tokens (>256 with partial 44-token tail)
    base_logits = torch_mod.randn(1, 305, 96, dtype=torch_mod.bfloat16)
    gen_ids = [int(t) for t in torch_mod.randint(0, 96, (300,)).tolist()]
    weights = torch_mod.randn(300, dtype=torch_mod.float32)

    x_ref = base_logits.clone().requires_grad_()
    tgt_t = torch_mod.tensor(gen_ids, dtype=torch_mod.long)
    lp_ref = (
        torch_mod.nn.functional.log_softmax(x_ref[0, 4:304, :].float(), dim=-1)
        .gather(-1, tgt_t.unsqueeze(-1))
        .squeeze(-1)
    )
    (lp_ref * weights).sum().backward()

    x_chk = base_logits.clone().requires_grad_()

    class _StubModel:
        def __call__(self, **_kwargs: object) -> object:
            return SimpleNamespace(logits=x_chk)

    p_batch = {
        "input_ids": torch_mod.zeros((1, 5), dtype=torch_mod.long),
        "attention_mask": torch_mod.ones((1, 5), dtype=torch_mod.long),
    }
    lp_chk = _sequence_token_logprobs(
        _StubModel(), p_batch, gen_ids, grad_enabled=True
    )
    (lp_chk * weights).sum().backward()

    assert torch_mod.allclose(lp_ref, lp_chk, atol=1e-6)
    assert x_ref.grad is not None
    assert x_chk.grad is not None
    assert torch_mod.allclose(
        x_ref.grad.float(), x_chk.grad.float(), atol=1e-4, rtol=1e-3
    )
    assert torch_mod.equal(
        x_chk.grad[:, :4, :], torch_mod.zeros_like(x_chk.grad[:, :4, :])
    )
    assert torch_mod.equal(
        x_chk.grad[:, 304:, :], torch_mod.zeros_like(x_chk.grad[:, 304:, :])
    )


def test_w8_irreversible_cap_prefix_and_cap_aware_stopper(  # noqa: C901, PLR0915
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise beam and sample cap-stopper LogitsProcessors end-to-end."""
    from types import SimpleNamespace  # noqa: PLC0415

    from sheet_music_omr.training import (  # noqa: PLC0415
        slice_b_worker,
        w8_worker,
    )
    from sheet_music_omr.training.models import _MeasureBudget  # noqa: PLC0415
    from sheet_music_omr.training.slice_b_ledgers import (  # noqa: PLC0415
        W6_SLICE_B_EVAL_PAGE_TIMEOUT_SECONDS,
    )
    from sheet_music_omr.training.slice_b_worker import (  # noqa: PLC0415
        _IncrementalBpeDecoder,
        _is_arm_a_prefix_irreversibly_capped,
        _make_arm_a_score_recorder,
    )
    from sheet_music_omr.training.w8_worker import (  # noqa: PLC0415
        _make_sample_cap_stopper,
    )

    assert W6_SLICE_B_EVAL_PAGE_TIMEOUT_SECONDS == 300.0  # noqa: PLR2004

    class _Tok:
        def decode(
            self, ids: list[int], *, clean_up_tokenization_spaces: bool = False
        ) -> str:
            del clean_up_tokenization_spaces
            mp = {1: "m 1\n", 2: "C4/4 ", 3: "\nm", 4: " 2\n", 5: ""}
            return "".join(mp.get(i, "x") for i in ids)

    import builtins  # noqa: PLC0415

    class _Mat:
        def __init__(self, rows: Sequence[Sequence[builtins.float]]) -> None:
            self.rows: list[list[builtins.float]] = [
                [
                    builtins.float(v) if isinstance(v, builtins.float) else v
                    for v in r
                ]
                for r in rows
            ]
            self.shape = (len(self.rows), len(self.rows[0]) if self.rows else 0)

        def float(self) -> _Mat:
            return _Mat([[builtins.float(v) for v in r] for r in self.rows])

        def clone(self) -> _Mat:
            return _Mat([list(r) for r in self.rows])

        def cpu(self) -> _Mat:
            return self

        def tolist(self) -> list[list[builtins.float]]:
            return self.rows

        def squeeze(self, _dim: int) -> SimpleNamespace:
            flat = [r[0] for r in self.rows]
            return SimpleNamespace(
                cpu=lambda: SimpleNamespace(tolist=lambda: flat)
            )

        def gather(self, _dim: int, idx: _Mat) -> _Mat:
            return _Mat(
                [
                    [self.rows[b][int(idx.rows[b][0])]]
                    for b in range(len(self.rows))
                ]
            )

        def item(self) -> builtins.float:
            return builtins.float(self.rows[0][0])

        def __getitem__(self, key: object) -> _Mat:
            if isinstance(key, tuple):
                r_k, c_k = key
                if isinstance(r_k, slice) and isinstance(c_k, slice):
                    return _Mat([r[c_k] for r in self.rows[r_k]])
                if isinstance(r_k, int) and isinstance(c_k, int):
                    return _Mat([[self.rows[r_k][c_k]]])
            msg = f"unsupported key: {key!r}"
            raise KeyError(msg)

        def __setitem__(self, key: object, val: builtins.float) -> None:
            if isinstance(key, tuple):
                r_k, c_k = key
                if isinstance(r_k, slice) and isinstance(c_k, int):
                    for r in self.rows[r_k]:
                        r[c_k] = val
                    return
                if isinstance(r_k, int) and isinstance(c_k, slice):
                    self.rows[r_k][c_k] = [val] * len(self.rows[r_k][c_k])
                    return
                if isinstance(r_k, int) and isinstance(c_k, int):
                    self.rows[r_k][c_k] = val
                    return
            msg = f"unsupported setitem: {key!r}"
            raise KeyError(msg)

    class _StubTorch:
        class nn:  # noqa: N801
            class functional:  # noqa: N801
                @staticmethod
                def log_softmax(x: _Mat, dim: int = -1) -> _Mat:
                    del dim
                    return x.clone()

        @staticmethod
        def topk(x: _Mat, k: int, dim: int = -1) -> tuple[_Mat, _Mat]:
            del dim
            v_rows: list[list[float | int]] = []
            i_rows: list[list[float | int]] = []
            for r in x.rows:
                ranked = sorted(enumerate(r), key=lambda iv: -float(iv[1]))[:k]
                i_rows.append([i for i, _ in ranked])
                v_rows.append([v for _, v in ranked])
            return _Mat(v_rows), _Mat(i_rows)

        @staticmethod
        def argmax(x: _Mat, dim: int = -1, *, keepdim: bool = False) -> _Mat:
            del dim, keepdim
            return _Mat(
                [
                    [max(range(len(r)), key=lambda i: float(r[i]))]
                    for r in x.rows
                ]
            )

        @staticmethod
        def full_like(x: _Mat, fill: float) -> _Mat:
            return _Mat([[fill] * x.shape[1] for _ in range(x.shape[0])])

    class _StubLP:
        pass

    stub_tr = SimpleNamespace(
        LogitsProcessor=_StubLP,
        LogitsProcessorList=list,
    )
    monkeypatch.setattr(
        slice_b_worker,
        "import_module",
        lambda n: stub_tr if n == "transformers" else __import__(n),
    )
    monkeypatch.setattr(
        w8_worker,
        "import_module",
        lambda n: stub_tr if n == "transformers" else __import__(n),
    )

    tok = _Tok()
    cache: dict[int, str] = {}
    assert _is_arm_a_prefix_irreversibly_capped(
        [1, 2, 2, 2, 2, 2, 2],
        tok,
        cache,
        pad_id=5,
        eos_set={5},
        carry_measure_tokens=0,
        max_measure_tokens=5,
        max_system_tokens=32,
    )
    assert not _is_arm_a_prefix_irreversibly_capped(
        [1, 2, 2, 2, 3, 4, 2, 2, 2],
        tok,
        cache,
        pad_id=5,
        eos_set={5},
        carry_measure_tokens=0,
        max_measure_tokens=5,
        max_system_tokens=32,
    )

    # 1. Beam LogitsProcessor: mixed vs all-capped at g_len == 16 (prompt_len=2)
    kw_beam, _ = _make_arm_a_score_recorder(
        _StubTorch,
        keep_k=4,
        tok=tok,
        prompt_len=2,
        pad_id=5,
        eos_list=[5],
        carry_measure_tokens=0,
        max_measure_tokens=5,
        max_system_tokens=32,
    )
    beam_proc = kw_beam["logits_processor"][0]
    capped_16 = [90, 91, 1, *([2] * 15)]
    uncapped_16 = [90, 91, 1, 2, 2, 3, 4, 2, 2, 3, 4, 2, 2, 3, 4, 2, 2, 3]
    orig_scores = _Mat([[-0.5, -0.2, -0.1, -0.8, -0.9, -2.0]] * 2)

    # Mixed beams: uncapped beam must continue without forced EOS
    mixed_out = beam_proc(_Mat([capped_16, uncapped_16]), orig_scores)
    assert mixed_out is orig_scores

    # All-capped beams: forces EOS (-1e5 vs -1e8), which is strictly below any
    # earlier completed valid EOS hypothesis (e.g. -0.4/tok) so valid wins!
    capped_out = beam_proc(_Mat([capped_16, capped_16]), orig_scores)
    assert capped_out is not orig_scores
    assert capped_out.rows[0][5] == -1e5  # noqa: PLR2004
    assert capped_out.rows[0][2] == -1e8  # noqa: PLR2004
    valid_eos_beam_score = -2.4 / 6
    forced_capped_beam_score = (-1.5 + -1e5) / 17
    assert valid_eos_beam_score > forced_capped_beam_score

    # 2. Sampling LogitsProcessor: stops ONLY capped row; preserves kept_ids
    kw_samp = _make_sample_cap_stopper(
        tok,
        prompt_len=2,
        pad_id=5,
        eos_list=[5],
        max_measure_tokens=5,
        max_system_tokens=32,
    )
    samp_proc = kw_samp["logits_processor"][0]
    done_eos_16 = [90, 91, 1, 2, 5, *([5] * 13)]
    s3 = _Mat([[-0.3, -0.2, -0.1, -0.4, -0.5, -1.5] for _ in range(3)])
    s_out = samp_proc(_Mat([capped_16, uncapped_16, done_eos_16]), s3)
    assert s_out.rows[0][5] == 0.0
    assert s_out.rows[0][2] == -1e8  # noqa: PLR2004
    assert s_out.rows[1] == s3.rows[1]
    assert s_out.rows[2] == s3.rows[2]

    # Retained training prefix stops at measure-cap break, unaffected by EOS
    def _retained_prefix(raw_seq: list[int]) -> list[int]:
        kept: list[int] = []
        dec = _IncrementalBpeDecoder(tok)
        mb = _MeasureBudget(0)
        for tid in raw_seq:
            if tid == 5:  # noqa: PLR2004
                kept.append(tid)
                break
            kept.append(tid)
            p = dec.push(tid)
            if not mb.advance(p, len(kept), 5):
                break
        return kept

    assert _retained_prefix([*capped_16[2:], 2, 2, 2]) == _retained_prefix(
        [*capped_16[2:], 5]
    )


def test_w8_measure_level_review_salvage_and_subsegment_scoring() -> None:  # noqa: PLR0915
    """Verify intra-system ?(R)[candidates] salvage, scoring & routing."""
    from sheet_music_omr.assembly import (  # noqa: PLC0415
        AssemblyStatus,
        assemble,
    )
    from sheet_music_omr.evaluation.scorer import (  # noqa: PLC0415
        score_prediction,
    )
    from sheet_music_omr.musicxml_forward import (  # noqa: PLC0415
        ReviewRequiredError,
        to_musicxml_text,
    )
    from sheet_music_omr.parser import parse_document  # noqa: PLC0415
    from sheet_music_omr.review import review_markers  # noqa: PLC0415
    from sheet_music_omr.training.decoding import (  # noqa: PLC0415
        BeamCandidate,
        build_w7_sidecar_rows,
        decode_piece_systems_blind,
        validate_w7_sidecar_row,
    )
    from sheet_music_omr.training.w7_runner import (  # noqa: PLC0415
        combine_two_reader_blind_measures,
        rank_blind_draft_windowed,
        system_results_to_segmented_assembly,
    )

    # 4-measure gold piece across 2 systems (m2 is a rest bar to verify that
    # ?(R) on m2 still incurs insbar and never gets free rest-bar credit!)
    gold_s1 = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 1\n1.1: C4/4 D4/4 E4/4 F4/4\n2.1: C3/1\n"
        "m 2\n1.1: r/1\n2.1: r/1\n"
        "m 3\n1.1: G4/2 E4/2\n2.1: G2/1\n"
    )
    gold_s2 = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 2\n"
        'carry-in: {"measure":4,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 4 right=final\n1.1: C5/1\n2.1: C3/1\n"
    )
    gold_joined = assemble([parse_document(gold_s1), parse_document(gold_s2)])  # type: ignore[list-item]
    assert gold_joined.status is AssemblyStatus.SUCCESS
    assert gold_joined.score is not None
    gold_xml = to_musicxml_text(gold_joined.score)

    # Draft has an error in m 3 (A4/2 instead of G4/2) and m 2 (D4/1 vs R!)
    draft_s1 = gold_s1.replace("1.1: r/1", "1.1: D4/1", 1).replace(
        "G4/2 E4/2", "A4/2 E4/2"
    )
    draft_joined = assemble(
        [parse_document(draft_s1), parse_document(gold_s2)]  # type: ignore[list-item]
    )
    assert draft_joined.score is not None
    draft_xml = to_musicxml_text(draft_joined.score)

    # System 1 candidates: m1 has tie into broken m2 (duration_invalid 3/4),
    # m3 has dangling tie_end from m2 yet valid notes matching gold!
    bad_s1_b0 = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 1\n1.1: C4/4 D4/4 E4/4 F4{tie@r1:start}/4\n2.1: C3/1\n"
        "m 2\n1.1: F4{tie@r1:end}/4 G4/4 A4/4\n2.1: C3/1\n"
        "m 3\n1.1: G4{tie@r2:end}/2 E4/2\n2.1: G2/1\n"
    )
    bad_s1_b1 = bad_s1_b0.replace("G4/4 A4/4", "B4/4")

    def _gen(idx: int, _prompt: object, _carry: int) -> list[BeamCandidate]:
        if idx == 0:
            return [
                BeamCandidate(-1.0, (bad_s1_b0,)),
                BeamCandidate(-2.0, (bad_s1_b1,)),
            ]
        return [BeamCandidate(-0.5, (gold_s2,))]

    # Without salvage_measures: System 1 completely abstains
    unsalvaged = decode_piece_systems_blind(
        [(1, 1), (1, 2)],
        _gen,
        resume_after_gap=True,
        salvage_measures=False,
    )
    assert not unsalvaged.systems[0].valid

    # With salvage_measures=True: m1 & m3 rescued, m2 wrapped in ?(1)[...],
    # and System 2 continues cleanly in the same segment!
    salvaged = decode_piece_systems_blind(
        [(1, 1), (1, 2)],
        _gen,
        resume_after_gap=True,
        salvage_measures=True,
    )
    assert salvaged.systems[0].valid
    assert salvaged.systems[0].needs_person
    assert salvaged.systems[1].valid
    assert salvaged.systems[1].segment_id == salvaged.systems[0].segment_id

    doc0 = salvaged.systems[0].document
    assert doc0 is not None
    mks = review_markers(doc0)
    assert {m.measure for m in mks} == {2}
    assert len(mks[0].marker.candidates) == 2  # noqa: PLR2004

    # Forward converter still refuses unresolved review markers directly
    whole = assemble([doc0, salvaged.systems[1].document])  # type: ignore[list-item]
    assert whole.status is AssemblyStatus.NEEDS_PERSON
    assert whole.score is not None
    with pytest.raises(ReviewRequiredError):
        _ = to_musicxml_text(whole.score)

    # Sub-segment MusicXML export emits m1, m3, m4 and omits ?(R) m2
    asm, _, lmap = system_results_to_segmented_assembly(
        [(1, 1), (1, 2)],
        salvaged.systems,
        allow_review_markers=True,
    )
    assert asm.parse_valid
    assert len(asm.pred_measure_crop_indices) == 3  # noqa: PLR2004
    assert (0, 1) in lmap
    assert (0, 2) not in lmap
    assert (0, 3) in lmap

    # Gold scoring: m1, m3, m4 have 0 L1 errors; m2 (even though gold is R!)
    # gets insbar error and NOT free zero-error credit!
    sc_gold = score_prediction(asm.xml_text, gold_xml)
    zero_err_ords = [
        ms.measure_ordinal for ms in sc_gold.measures if not ms.layer1_counts
    ]
    assert zero_err_ords == [1, 3, 4]
    assert sc_gold.measures[1].aligned_cand_ordinal is None
    assert bool(sc_gold.measures[1].layer1_counts)

    # Second-reader alignment: m1, m3, m4 align (catching draft error in m3!),
    # while m2 is NOT primary_aligned so complement reader covers m2!
    _, b_primary, al_primary = rank_blind_draft_windowed(
        "gold-07",
        asm,
        blind_coords=[(1, 1), (1, 2)],
        draft_xml=draft_xml,
    )
    assert al_primary == {1, 3, 4}
    assert b_primary[2].delta > 0  # m3 draft error detected!
    assert b_primary[1].delta == 0  # m2 excluded from fake rest discrepancy!

    # Complement reader (Arm B) aligns on m2 -> routed picks up m2 from Arm B!
    _, b_comp, al_comp = rank_blind_draft_windowed(
        "gold-07",
        system_results_to_segmented_assembly(
            [(1, 1), (1, 2)],
            decode_piece_systems_blind(
                [(1, 1), (1, 2)],
                lambda i, _p, _c: [
                    BeamCandidate(-0.5, (gold_s1 if i == 0 else gold_s2,))
                ],
                resume_after_gap=True,
            ).systems,
        )[0],
        blind_coords=[(1, 1), (1, 2)],
        draft_xml=draft_xml,
    )
    routed, _ = combine_two_reader_blind_measures(
        b_primary,
        b_comp,
        primary_aligned={"gold-07": al_primary},
        complement_aligned={"gold-07": al_comp},
    )
    assert routed[1].delta > 0  # m2 draft error caught via complement!
    assert routed[2].delta > 0  # m3 draft error caught via salvaged primary!

    # Sidecar schema validation passes on salvaged system with ?(R)
    sc_rows = build_w7_sidecar_rows(
        salvaged.systems[0],
        run_id="w8-test",
        sample_or_piece_id="gold-07",
        split="TRAIN_DEV",
        page_index=1,
        system_index=0,
        page_system_bbox_px=(0.0, 0.0, 100.0, 50.0),
    )
    for row in sc_rows:
        validate_w7_sidecar_row(row)


def test_w8_salvage_slot_pinning_caps_crossbar_beams_and_lineage(  # noqa: PLR0915
    tmp_path: Path,
) -> None:
    """Verify slot pinning, token caps, cross-bar beams, headings & gates."""
    from sheet_music_omr.assembly import assemble  # noqa: PLC0415
    from sheet_music_omr.musicxml_forward import (  # noqa: PLC0415
        to_musicxml_text,
    )
    from sheet_music_omr.parser import parse_document  # noqa: PLC0415
    from sheet_music_omr.review import review_markers  # noqa: PLC0415
    from sheet_music_omr.training.copista_per_system import (  # noqa: PLC0415
        OracleSystem,
        score_oracle_partitioned_prediction,
    )
    from sheet_music_omr.training.decoding import (  # noqa: PLC0415
        BeamCandidate,
        decode_piece_systems_blind,
        decode_system_constrained,
    )
    from sheet_music_omr.training.w7_runner import (  # noqa: PLC0415
        rank_blind_draft_windowed,
        system_results_to_segmented_assembly,
    )
    from sheet_music_omr.training.w8_runner import (  # noqa: PLC0415
        PINNED_W6_ARMA_50K_FILES_SHA256,
        PINNED_W6_ARMB_50K_FILES_SHA256,
        _verify_eval_lineage,
    )

    # 1. Three identical bars with heading on m1 and broken m3 -> slot 3 pinned!
    ident_gold = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        'heading: "Allegro"\n'
        "m 1\n1.1: C4/1\n2.1: C3/1\n"
        "m 2\n1.1: C4/1\n2.1: C3/1\n"
        "m 3 right=final\n1.1: C4/1\n2.1: C3/1\n"
    )
    g_score = assemble([parse_document(ident_gold)]).score  # type: ignore[list-item]
    assert g_score is not None
    ident_xml = to_musicxml_text(g_score)

    broken_m3 = ident_gold.replace(
        "m 3 right=final\n1.1: C4/1", "m 3 right=final\n1.1: C4/2"
    )
    dec_ident = decode_piece_systems_blind(
        [(1, 1)],
        lambda _i, _p, _c: [BeamCandidate(-1.0, (broken_m3,))],
        resume_after_gap=True,
        salvage_measures=True,
    )
    asm_i, _, _ = system_results_to_segmented_assembly(
        [(1, 1)], dec_ident.systems, allow_review_markers=True
    )
    assert asm_i.xml_text is not None
    assert "Allegro" in asm_i.xml_text
    sc_oracle = score_oracle_partitioned_prediction(
        asm_i,
        ident_xml,
        {1: [(0, (0.0, 0.0, 100.0, 50.0, 2))]},
        {1: [OracleSystem((0.0, 0.0, 100.0, 50.0), 1, 3)]},
    )
    # Bars 1 & 2 align with 0 errors (including Allegro heading!), bar 3 insbar!
    assert not sc_oracle.measures[0].layer1_counts
    assert not sc_oracle.measures[1].layer1_counts
    assert sc_oracle.measures[2].aligned_cand_ordinal is None
    assert bool(sc_oracle.measures[2].layer1_counts)

    _, _, blind_al = rank_blind_draft_windowed(
        "gold-07", asm_i, blind_coords=[(1, 1)], draft_xml=ident_xml
    )
    assert blind_al == {1, 2}

    # 2. Legal cross-bar beam across m1 -> m2 survives when m3 is broken
    cross_beam = (
        "format: text-score/2\nkey: 0\ntime: 2/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 1\n1.1: C4/4 D4/8[beam1=start] E4/8[beam1=continue]\n2.1: C3/2\n"
        "m 2\n1.1: F4/8[beam1=end] r/8 r/4\n2.1: C3/2\n"
        "m 3 right=final\n1.1: G4/4\n2.1: C3/2\n"
    )
    res_cb = decode_system_constrained(
        [BeamCandidate(-1.0, (cross_beam,))],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert res_cb.valid
    assert res_cb.document is not None
    assert res_cb.text is not None
    assert "beam1=start" in res_cb.text
    assert "beam1=end" in res_cb.text
    assert {m.measure for m in review_markers(res_cb.document)} == {3}

    # 3. Over-cap measure cannot be salvaged as clean
    hdr_cap = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "page: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
    )
    toks_over = (
        hdr_cap,
        "m 1\n",
        "1.1: C4/1\n2.1: C3/1\n",
        "m 2 right=final\n",
        "1.1: ",
        *tuple("C4/16 " for _ in range(15)),
        "C4/16\n2.1: C3/1\n",
    )
    res_cap = decode_system_constrained(
        [BeamCandidate(-1.0, toks_over)],
        expected_page_system=(1, 1),
        is_final_system=True,
        max_measure_tokens=6,
        max_system_tokens=64,
        salvage_measures=True,
    )
    assert res_cap.valid
    assert res_cap.document is not None
    assert {m.measure for m in review_markers(res_cap.document)} == {2}

    # 4. Lineage rejects salvage on w8_0_zero_retrain and mismatched parent
    with pytest.raises(StopConditionError, match="cannot enable"):
        _verify_eval_lineage(
            purpose="w8_0_zero_retrain",
            eval_ckpt_shas=dict.fromkeys(
                ("0", "1", "2", "3"), PINNED_W6_ARMA_50K_FILES_SHA256
            ),
            armb_eval_sha=PINNED_W6_ARMB_50K_FILES_SHA256,
            parent_eval_dir=None,
            train_run_dirs=None,
            salvage_measures=True,
        )
    p_dir = tmp_path / "parent-ev"
    (p_dir / "report").mkdir(parents=True)
    (p_dir / "report" / "w8-traindev-eval.json").write_text(
        json.dumps(
            {
                "evaluated_arma_checkpoints_sha256": dict.fromkeys(
                    ("0", "1", "2", "3"), PINNED_W6_ARMA_50K_FILES_SHA256
                ),
                "evaluated_armb_checkpoint_sha256": (
                    PINNED_W6_ARMB_50K_FILES_SHA256
                ),
                "max_measure_tokens": 768,
                "max_system_tokens": 3072,
                "num_beams": 2,  # mismatch vs num_beams=3!
                "salvage_measures": False,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(StopConditionError, match="1:1 matched unsalvaged"):
        _verify_eval_lineage(
            purpose="w8_salvage_ablation",
            eval_ckpt_shas=dict.fromkeys(
                ("0", "1", "2", "3"), PINNED_W6_ARMA_50K_FILES_SHA256
            ),
            armb_eval_sha=PINNED_W6_ARMB_50K_FILES_SHA256,
            parent_eval_dir=p_dir,
            train_run_dirs=None,
            salvage_measures=True,
            max_measure_tokens=768,
            max_system_tokens=3072,
            num_beams=3,
        )

    # Absent Arm B on both parent and candidate is rejected
    no_armb_dir = tmp_path / "parent-no-armb"
    (no_armb_dir / "report").mkdir(parents=True)
    (no_armb_dir / "report" / "w8-traindev-eval.json").write_text(
        json.dumps(
            {
                "evaluated_arma_checkpoints_sha256": dict.fromkeys(
                    ("0", "1", "2", "3"), PINNED_W6_ARMA_50K_FILES_SHA256
                ),
                "evaluated_armb_checkpoint_sha256": None,
                "lineage_verified": True,
                "max_measure_tokens": 768,
                "max_system_tokens": 3072,
                "num_beams": 3,
                "salvage_measures": False,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(StopConditionError, match="non-empty Arm A & Arm B"):
        _verify_eval_lineage(
            purpose="w8_salvage_ablation",
            eval_ckpt_shas=dict.fromkeys(
                ("0", "1", "2", "3"), PINNED_W6_ARMA_50K_FILES_SHA256
            ),
            armb_eval_sha=None,
            parent_eval_dir=no_armb_dir,
            train_run_dirs=None,
            salvage_measures=True,
            max_measure_tokens=768,
            max_system_tokens=3072,
            num_beams=3,
        )

    # Matching Arm A & Arm B hashes with omitted parent lineage_verified fails
    omitted_lv_dir = tmp_path / "parent-omitted-lv"
    (omitted_lv_dir / "report").mkdir(parents=True)
    (omitted_lv_dir / "report" / "w8-traindev-eval.json").write_text(
        json.dumps(
            {
                "evaluated_arma_checkpoints_sha256": dict.fromkeys(
                    ("0", "1", "2", "3"), PINNED_W6_ARMA_50K_FILES_SHA256
                ),
                "evaluated_armb_checkpoint_sha256": (
                    PINNED_W6_ARMB_50K_FILES_SHA256
                ),
                "max_measure_tokens": 768,
                "max_system_tokens": 3072,
                "num_beams": 3,
                "salvage_measures": False,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(StopConditionError, match="verified lineage"):
        _verify_eval_lineage(
            purpose="w8_salvage_ablation",
            eval_ckpt_shas=dict.fromkeys(
                ("0", "1", "2", "3"), PINNED_W6_ARMA_50K_FILES_SHA256
            ),
            armb_eval_sha=PINNED_W6_ARMB_50K_FILES_SHA256,
            parent_eval_dir=omitted_lv_dir,
            train_run_dirs=None,
            salvage_measures=True,
            max_measure_tokens=768,
            max_system_tokens=3072,
            num_beams=3,
        )

    # Preregistration rejects salvage report whose lineage_verified is False
    unver_eval = tmp_path / "unverified-salvage-eval"
    (unver_eval / "report").mkdir(parents=True)
    (unver_eval / "report" / "oof-calibrators.json").write_text(
        '{"production_oof_calibrator":{}}', encoding="utf-8"
    )
    (unver_eval / "report" / "w8-traindev-eval.json").write_text(
        json.dumps(
            {
                "run_id": "w8-eval-salv",
                "qualifies_for_w8_pilot_final": True,
                "passes_g2_all_ok": True,
                "strictly_beats_w7_formal4": True,
                "salvage_measures": True,
                "lineage_verified": False,
                "evaluated_arma_checkpoints_sha256": dict.fromkeys(
                    ("0", "1", "2", "3"), PINNED_W6_ARMA_50K_FILES_SHA256
                ),
                "evaluated_armb_checkpoint_sha256": (
                    PINNED_W6_ARMB_50K_FILES_SHA256
                ),
                "parent_comparison_gate": {
                    "passes_g2_vs_parent": True,
                    "improves_over_parent": True,
                },
            }
        ),
        encoding="utf-8",
    )
    d_ckpt = tmp_path / "dckpt"
    d_ckpt.mkdir()
    (d_ckpt / "f.safetensors").write_bytes(b"1")
    d_req = tmp_path / "req.json"
    d_req.write_text("{}", encoding="utf-8")
    with pytest.raises(StopConditionError, match="requires passing parent"):
        write_w8_pilot_final_preregistration(
            tmp_path / "prereg_unver.json",
            qualifying_eval_dir=unver_eval,
            arma_production_checkpoint=d_ckpt,
            armb_production_checkpoint=d_ckpt,
            req012_manifest_path=d_req,
            s0_overlay_qa_path=d_req,
        )


def test_salvage_stream_cutoff_split_bars_and_alt_multibar_beams() -> None:  # noqa: PLR0915
    """Verify salvage boundary, split-measure, slur, and multibar beam cases."""
    hdr = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
    )
    cap_two = 2
    per_call_yields: list[int] = []

    def _stream(_max_s: int, cb: object) -> Iterator[str]:
        tok_fn = cb  # type: ignore[assignment]
        seq = [
            hdr,
            "m 1\n1.1: C4/1\n2.1: C3/1\n",
            *["m 2\n1.1: D4/1\n2.1: D3/1\n" for _ in range(62)],
        ]
        cnt = 0
        try:
            for tk in seq:
                tok_fn(tk)  # type: ignore[operator]
                cnt += 1
                yield tk
        finally:
            per_call_yields.append(cnt)

    res_cap = decode_system_constrained(
        [BeamCandidate(-1.0, _stream)],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        carry_measure_tokens=0,
        max_measure_tokens=16,
        max_system_tokens=cap_two,
        salvage_measures=True,
    )
    assert per_call_yields == [cap_two, cap_two]
    assert res_cap.valid
    assert res_cap.needs_person
    assert "?(1)" in (res_cap.text or "")
    assert res_cap.document is not None
    expected_pair = 2
    assert len(res_cap.document.blocks) == expected_pair

    # Plain single-use iterator replay + r2 slur compaction after pruned r1
    iter_slur_txt = (
        hdr
        + "m 1\n1.1: C4/1[rel=slur@r1:start]\n2.1: C3/1\n"
        + "m 2\n1.1: D4/2\n2.1: D3/1\n"
        + "m 3\n1.1: E4/1[rel=slur@r2:start]\n2.1: E3/1\n"
        + "m 4\n1.1: F4/1[rel=slur@r2:end]\n2.1: F3/1\n"
    )
    res_iter = decode_system_constrained(
        [BeamCandidate(-0.5, iter([iter_slur_txt]))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        carry_measure_tokens=0,
        salvage_measures=True,
    )
    assert res_iter.valid
    assert res_iter.needs_person
    assert "rel=slur@r1:start" in (res_iter.text or "")
    assert "rel=slur@r1:end" in (res_iter.text or "")

    # Alternate-beam 3-bar cross-barline beam survives when both beams fail m 4
    bad_b0 = (
        hdr
        + "m 1\n1.1: C4/2\n2.1: C3/1\n"
        + "m 2\n1.1: D4/2\n2.1: D3/1\n"
        + "m 3\n1.1: E4/2\n2.1: E3/1\n"
        + "m 4\n1.1: F4/2\n2.1: F3/1\n"
    )
    good_b1 = (
        hdr
        + "m 1\n1.1: r/2 r/4 r/8 C4/8[beam1=start]\n2.1: C3/1\n"
        + "m 2\n1.1: "
        + " ".join("D4/8[beam1=continue]" for _ in range(8))
        + "\n2.1: D3/1\n"
        + "m 3\n1.1: E4/8[beam1=end] r/8 r/4 r/2\n2.1: E3/1\n"
        + "m 4\n1.1: F4/2\n2.1: F3/1\n"
    )
    res_alt = decode_system_constrained(
        [BeamCandidate(-0.5, (bad_b0,)), BeamCandidate(-1.5, (good_b1,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        carry_measure_tokens=0,
        salvage_measures=True,
    )
    assert res_alt.valid
    assert res_alt.needs_person
    assert "beam1=start" in (res_alt.text or "")
    assert "?(1)" in (res_alt.text or "")

    # Upper-staff beamed rests + slur crossing reviewed bar 2 keep bars 1, 3, 4
    beam_slur_doc = parse_document(
        hdr
        + "m 1\n1.1: G4/2[rel=slur@r1:start] r/4 r/8[beam1=start]"
        + " C4/8[beam1=continue]\n2.1: C3/1\n"
        + "m 2\n1.1: "
        + " ".join("D4/8[beam1=continue]" for _ in range(8))
        + '\n2.1: ?(1)["bad"]\n'
        + "m 3\n1.1: E4/8[beam1=continue] r/8[beam1=end] r/4 r/2\n2.1: E3/1\n"
        + "m 4\n1.1: F4/1[rel=slur@r1:end]\n2.1: F3/1\n"
    )
    assert isinstance(beam_slur_doc, SystemDocument)
    subs = split_segment_around_review_markers([(0, beam_slur_doc)])
    assert len(subs) == expected_pair
    assert len(subs[0][0][1].blocks) == 1
    assert len(subs[1][0][1].blocks) == expected_pair

    # Resumed review crop after abstained crop 0 aligns clean bars 4 & 6 while
    # enforcing intra-crop review gap so reviewed bar 5 stays unaligned!
    res_abst = decode_system_constrained(
        [BeamCandidate(-5.0, ("bad",))],
        [],
        expected_page_system=(1, 1),
        salvage_measures=True,
    )
    bar_16 = " ".join("G4/16" for _ in range(16))
    amb_txt = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 2\n"
        'carry-in: {"measure":4,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        f"m 4\n1.1: {bar_16}\n2.1: C3/1\n"
        'm 5\n1.1: ?(1)["x"]\n2.1: ?(1)\n'
        f"m 6\n1.1: {bar_16}\n2.1: C3/1\n"
    )
    res_amb = decode_system_constrained(
        [BeamCandidate(-0.5, (amb_txt,))],
        [],
        expected_page_system=(1, 2),
        is_final_system=True,
        salvage_measures=True,
    )
    asm_amb, _, _ = system_results_to_segmented_assembly(
        [(1, 1), (1, 2)], [res_abst, res_amb], allow_review_markers=True
    )
    full_6_txt = (
        hdr
        + "m 1\n1.1: C4/1\n2.1: C3/1\n"
        + "m 2\n1.1: D4/1\n2.1: C3/1\n"
        + "m 3\n1.1: E4/1\n2.1: C3/1\n"
        + f"m 4\n1.1: {bar_16}\n2.1: C3/1\n"
        + f"m 5\n1.1: {bar_16}\n2.1: C3/1\n"
        + f"m 6\n1.1: {bar_16}\n2.1: C3/1\n"
    )
    res_full_6 = decode_system_constrained(
        [BeamCandidate(-0.1, (full_6_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
    )
    asm_draft_6, _, _ = system_results_to_segmented_assembly(
        [(1, 1)], [res_full_6]
    )
    assert asm_draft_6.xml_text is not None
    _, b_amb, al_amb = rank_blind_draft_windowed(
        "gold-07",
        asm_amb,
        blind_coords=[(1, 1), (1, 2)],
        draft_xml=asm_draft_6.xml_text,
    )
    assert al_amb == {4, 6}
    assert all(m.salvaged_only for m in b_amb if m.draft_ordinal in al_amb)

    # Split measure across crops 0 & 1 does not shift draft exclusions on crop 2
    c0_txt = hdr + "m 1 to=1/2\n1.1: C4/2\n2.1: C3/2\n"
    c1_txt = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 2\n"
        'carry-in: {"measure":1,"offset":"1/2",'
        '"event_counts":{"1.1":1,"2.1":1},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        'm 1 from=1/2\n1.1: D4/2\n2.1: D3/2\nm 2\n1.1: ?(1)["x"]\n2.1: ?(1)\n'
    )
    c2_txt = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 3\n"
        'carry-in: {"measure":3,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        "m 3\n1.1: G4/1\n2.1: G3/1\n"
    )
    s_list = []
    prior_d = []
    total_sys = 3
    for si, stxt in enumerate([c0_txt, c1_txt, c2_txt], start=1):
        r_s = decode_system_constrained(
            [BeamCandidate(-0.5, (stxt,))],
            prior_d,
            expected_page_system=(1, si),
            is_final_system=(si == total_sys),
            carry_measure_tokens=0,
            salvage_measures=True,
        )
        assert r_s.valid
        assert r_s.document is not None
        prior_d.append(r_s.document)
        s_list.append(r_s)
    asm_sp, _, _ = system_results_to_segmented_assembly(
        [(1, 1), (1, 2), (1, 3)], s_list, allow_review_markers=True
    )
    assert asm_sp.parse_valid
    wins = derive_blind_draft_windows(
        asm_sp,
        blind_coords=[(1, 1), (1, 2), (1, 3)],
        draft_xml="<score-partwise/>",
        draft_measure_count=total_sys,
    )
    assert total_sys in wins[expected_pair]
    assert expected_pair not in wins[expected_pair]

    # Marker-free cleanup rejected; salvaged flag local; mid-measure slots
    marker_free_orphan = hdr + "m 1\n1.1: C4{tie@r1:end}/1\n2.1: C3/1\n"
    res_mf = decode_system_constrained(
        [BeamCandidate(-1.0, (marker_free_orphan,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert not res_mf.valid

    c1_three_blk = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 2\n"
        'carry-in: {"measure":1,"offset":"1/2",'
        '"event_counts":{"1.1":1,"2.1":1},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        'm 1 from=1/2\n1.1: D4/2\n2.1: D3/2\nm 2\n1.1: ?(1)["x"]\n2.1: ?(1)\n'
        "m 3\n1.1: G4/1\n2.1: G3/1\n"
    )
    # Feed c0 clean + c1 with broken m2 so c1 is salvaged, then check salvaged
    c1_broken_m2 = c1_three_blk.replace(
        '1.1: ?(1)["x"]\n2.1: ?(1)', "1.1: E4/2\n2.1: E3/1"
    )
    piece_2 = decode_piece_systems_blind(
        [(1, 1), (1, 2), (1, 3)],
        lambda idx, _p, _c: [
            BeamCandidate(
                -0.5,
                (
                    c0_txt
                    if idx == 0
                    else (
                        c1_broken_m2
                        if idx == 1
                        else c2_txt.replace(
                            '"measure":3', '"measure":4'
                        ).replace("m 3", "m 4")
                    ),
                ),
            )
        ],
        resume_after_gap=True,
        salvage_measures=True,
    )
    assert piece_2.systems[0].valid
    assert not piece_2.systems[0].salvaged
    assert piece_2.systems[1].valid
    assert piece_2.systems[1].salvaged
    assert piece_2.systems[2].valid
    assert piece_2.systems[2].needs_person
    assert not piece_2.systems[2].salvaged
    asm_norm, _, _ = system_results_to_segmented_assembly(
        [(1, 1), (1, 2)], piece_2.systems[:2], allow_review_markers=True
    )
    al_orc, fb_orc, _ = partition_oracle_systems(
        {
            1: [
                (0, (0.0, 0.0, 100.0, 40.0, 2)),
                (1, (0.0, 50.0, 100.0, 90.0, 2)),
            ]
        },
        {
            1: [
                OracleSystem((0.0, 0.0, 100.0, 40.0), 1, 1),
                OracleSystem((0.0, 50.0, 100.0, 90.0), 2, 3),
            ]
        },
        asm_norm,
    )
    assert fb_orc == frozenset({expected_pair})
    assert al_orc[expected_pair] == frozenset({total_sys})

    # Incoming tie across system boundary + failed trailing to=1/2 fragment
    s0_tie = hdr + "m 1\n1.1: C4{tie@r1:start}/1\n2.1: C3/1\n"

    def _tie_gen(idx: int, prompt: object, _carry: int) -> list[BeamCandidate]:
        cin_t = getattr(prompt, "carry_in_text", "")
        if idx == 0:
            return [BeamCandidate(-0.5, (s0_tie,))]
        if idx == 1:
            txt1 = (
                "format: text-score/2\nkey: 0\ntime: 4/4\n"
                "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 2\n"
                f"carry-in: {cin_t}\n"
                "m 2\n1.1: C4{tie@r1:end}/1\n2.1: C3/1\n"
                "m 3 to=1/2\n1.1: D4/4\n2.1: D3/2\n"
            )
            return [BeamCandidate(-0.5, (txt1,))]
        txt2 = (
            "format: text-score/2\nkey: 0\ntime: 4/4\n"
            "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 3\n"
            f"carry-in: {cin_t}\n"
            "m 3 from=1/2\n1.1: E4/2\n2.1: E3/2\n"
        )
        return [BeamCandidate(-0.5, (txt2,))]

    tie_piece = decode_piece_systems_blind(
        [(1, 1), (1, 2), (1, 3)],
        _tie_gen,
        resume_after_gap=True,
        salvage_measures=True,
    )
    assert tie_piece.systems[1].valid
    assert tie_piece.systems[1].salvaged
    assert "m 3 to=1/2\n1.1: ?(1/2)" in (tie_piece.systems[1].text or "")
    assert tie_piece.systems[2].valid
    assert not tie_piece.systems[2].salvaged


def test_clean_first_and_corroborated_salvage_flag_selection() -> None:
    """Verify 5-measure 20% flags prioritize clean and corroborated bars."""
    gid = "gold-07"
    clean_bar = 2
    corr_bar = 3
    # 1. Clean low-delta (m=2, delta=1) beats salvaged high-delta (m=1, delta=9)
    #    with clean reader in primary or complement, across routed and max-union
    r_salv_hi = [
        stats.BlindDraftMeasure(
            gid,
            m,
            9 if m == 1 else 0,
            0.9 if m == 1 else 0.1,
            salvaged_only=True,
        )
        for m in range(1, 6)
    ]
    r_clean_lo = [
        stats.BlindDraftMeasure(
            gid, m, 1 if m == clean_bar else 0, 0.2, salvaged_only=False
        )
        for m in range(1, 6)
    ]
    al_all = {gid: {1, 2, 3, 4, 5}}
    for pri, comp in ((r_clean_lo, r_salv_hi), (r_salv_hi, r_clean_lo)):
        routed, union_m = combine_two_reader_blind_measures(
            pri, comp, primary_aligned=al_all, complement_aligned=al_all
        )
        assert stats.rank_second_reader_flags(routed)["at_20pct"] == {
            (gid, clean_bar)
        }
        assert stats.rank_second_reader_flags(union_m)["at_20pct"] == {
            (gid, clean_bar)
        }

    # 2. Two salvaged readers corroborating m=3 beat uncorroborated salvaged m=1
    s_a = [
        stats.BlindDraftMeasure(
            gid,
            m,
            9 if m == 1 else (1 if m == corr_bar else 0),
            0.8,
            salvaged_only=True,
        )
        for m in range(1, 6)
    ]
    s_b = [
        stats.BlindDraftMeasure(
            gid, m, 1 if m == corr_bar else 0, 0.3, salvaged_only=True
        )
        for m in range(1, 6)
    ]
    routed_c, union_c = combine_two_reader_blind_measures(
        s_a, s_b, primary_aligned=al_all, complement_aligned=al_all
    )
    assert stats.rank_second_reader_flags(routed_c)["at_20pct"] == {
        (gid, corr_bar)
    }
    assert stats.rank_second_reader_flags(union_c)["at_20pct"] == {
        (gid, corr_bar)
    }

    # 3. Same-bar disagreement: clean+salvaged keeps exact clean delta (no +1),
    #    whereas clean+clean corroboration is monotonic (max(p, c) + 1)
    clean_2 = [stats.BlindDraftMeasure(gid, 1, 2, 0.2, salvaged_only=False)]
    salv_5 = [stats.BlindDraftMeasure(gid, 1, 5, 0.8, salvaged_only=True)]
    clean_5 = [stats.BlindDraftMeasure(gid, 1, 5, 0.3, salvaged_only=False)]
    unaligned_a: dict[str, set[int]] = {gid: set()}
    al_1 = {gid: {1}}
    r_cs, _ = combine_two_reader_blind_measures(
        clean_2, salv_5, primary_aligned=al_1, complement_aligned=al_1
    )
    r_sc, _ = combine_two_reader_blind_measures(
        salv_5, clean_2, primary_aligned=al_1, complement_aligned=al_1
    )
    r_cc, _ = combine_two_reader_blind_measures(
        clean_2, clean_5, primary_aligned=al_1, complement_aligned=al_1
    )
    r_b_only, _ = combine_two_reader_blind_measures(
        clean_2, clean_5, primary_aligned=unaligned_a, complement_aligned=al_1
    )
    assert r_cs[0].delta == 2  # noqa: PLR2004
    assert r_sc[0].delta == 2  # noqa: PLR2004
    assert r_cc[0].delta == 6  # noqa: PLR2004
    assert r_cc[0].delta > r_b_only[0].delta


def test_unique_implicit_tuplet_recovery_and_five_touch_cap() -> None:
    """Verify unique beamed tuplet inference, simile context, and 5-cap."""
    hdr4 = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
    )
    # 1. Whole-system recovery of unnumbered 3:2, 5:4, and 7:4 beamed groups
    whole_tup_txt = (
        hdr4
        + "m 1\n1.1: F4/8[beam1=start,up] E4/8[beam1=continue,up]"
        + " D4/8[beam1=end,up] C5/2[down] G4/4[up]\n2.1: A3+C4/2[down]"
        + " G3+C4/2[down]\n"
        + "m 2\n1.1: "
        + "C4/16[beam1=start,beam2=start,up] "
        + " ".join("D4/16[beam1=continue,beam2=continue,up]" for _ in range(3))
        + " E4/16[beam1=end,beam2=end,up] "
        + "F4/16[beam1=start,beam2=start,up] "
        + " ".join("G4/16[beam1=continue,beam2=continue,up]" for _ in range(5))
        + " A4/16[beam1=end,beam2=end,up] C5/2[down]\n2.1: C3/1\n"
    )
    res_whole = decode_system_constrained(
        [BeamCandidate(-0.5, (whole_tup_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert res_whole.valid
    assert not res_whole.salvaged
    assert not res_whole.needs_person
    assert "3:2{" in (res_whole.text or "")
    assert "5:4{" in (res_whole.text or "")
    assert "7:4{" in (res_whole.text or "")

    # 2. Compound 6/8 two-pair duplets (2:3) recover cleanly
    hdr68 = hdr4.replace("time: 4/4", "time: 6/8")
    dup_txt = (
        hdr68
        + "m 1\n1.1: E4/8[beam1=start,up] F4/8[beam1=end,up] "
        + "G4/8[beam1=start,up] A4/8[beam1=end,up]\n"
        + "2.1: C3/4.[up] G2/4.[up]\n"
    )
    res_dup = decode_system_constrained(
        [BeamCandidate(-0.5, (dup_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert res_dup.valid
    assert "2:3{" in (res_dup.text or "")

    # 3. Ambiguous 2-group choice without context fails closed to ?(R), while
    #    two dotted eighths (n_rhy=2 in 4/4) are NOT misclassified as 3:2
    ambig_txt = (
        hdr4
        + "m 1\n1.1: C4/1\n2.1: C3/1\n"
        + "m 2\n1.1: C4/8[beam1=start,up] D4/8[beam1=continue,up] "
        + "E4/8[beam1=end,up] r/8 F4/8[beam1=start,up] "
        + "G4/8[beam1=continue,up] A4/8[beam1=end,up] B4/4[up]\n2.1: C3/1\n"
        + "m 3\n1.1: C4/4 D4/8.[beam1=start,up] E4/8.[beam1=end,up] "
        + "F4/2\n2.1: C3/1\n"
    )
    res_ambig = decode_system_constrained(
        [BeamCandidate(-0.5, (ambig_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert res_ambig.valid
    assert res_ambig.salvaged
    assert (res_ambig.text or "").count("?(1)") == 4  # noqa: PLR2004

    # 4. Prior-measure simile context disambiguates beat-1 3:2 uniquely!
    sim_txt = ambig_txt.replace(
        "m 1\n1.1: C4/1",
        "m 1\n1.1: 3:2{C4/8[beam1=start,up] D4/8[beam1=continue,up]"
        " E4/8[beam1=end,up]} F4/2.[up]",
    )
    res_sim = decode_system_constrained(
        [BeamCandidate(-0.5, (sim_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert res_sim.valid
    assert res_sim.salvaged
    # m 2 is disambiguated into 3:2 on beat 1; only m 3 remains ?(1)!
    assert (res_sim.text or "").count("?(1)") == 2  # noqa: PLR2004
    assert copista.MAX_PILOT_TEST_TOUCHES == 5  # noqa: PLR2004

    # 5. Edge-case invariants: mrest voice, off-beat 1/8..3/8 rejection,
    #    conflicting len= rejection, cross-beam repair marker retention,
    #    and local relation retiming order update
    mrest_txt = (
        hdr4
        + "m 1\n1.1: C4/8[beam1=start,up] D4/8[beam1=continue,up]"
        + " E4/8[beam1=end,up] F4/2.[up]\n2.1: mrest\n"
    )
    assert decode_system_constrained(
        [BeamCandidate(-0.5, (mrest_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    ).valid

    offbeat_txt = (
        hdr4
        + "m 1\n1.1: r/8 C4/8[beam1=start,up] D4/8[beam1=continue,up]"
        + " E4/8[beam1=end,up] r/8 r/2\n2.1: C3/1\n"
    )
    assert not decode_system_constrained(
        [BeamCandidate(-0.5, (offbeat_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    ).valid

    dup_len_txt = (
        hdr4
        + "m 1 len=7/8 len=1\n1.1: C4/8[beam1=start,up] D4/8[beam1=continue,up]"
        + " E4/8[beam1=end,up] F4/2.[up]\n2.1: C3/1\n"
    )
    assert not decode_system_constrained(
        [BeamCandidate(-0.5, (dup_len_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    ).valid

    # Cross-beam repair retains ?(1) on first broken spine slot
    beam_a = (
        hdr4
        + "m 1\n1.1: C4/1\n2.1: C3/1\n"
        + "m 2\n1.1: C4/4\n2.1: C3/1\n"
        + "m 3\n1.1: C4/4\n2.1: C3/1\n"
    )
    beam_b = (
        hdr4
        + "m 1\n1.1: C4/4\n2.1: C3/1\n"
        + "m 2\n1.1: C4/8[beam1=start,up] D4/8[beam1=continue,up]"
        + " E4/8[beam1=end,up] F4/2.[up]\n2.1: C3/1\n"
        + "m 3\n1.1: G4/1\n2.1: G2/1\n"
    )
    res_xb = decode_system_constrained(
        [BeamCandidate(-0.5, (beam_a,)), BeamCandidate(-0.8, (beam_b,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert res_xb.valid
    assert res_xb.salvaged
    assert "?(1)" in (res_xb.text or "")

    # Unequal-unit beam, 6/8 cross-beat 1/4..1/2, and 4/4 multi-beat 0..1/2
    unequal_txt = (
        hdr4
        + "m 1\n1.1: C4/16[beam1=start,beam2=hook-forward,up]"
        + " D4/8[beam1=continue,up] E4/8.[beam1=end,up] F4/2.[up]\n2.1: C3/1\n"
    )
    assert [d.code for d in validate_document(parse_document(unequal_txt))] == [
        "semantic/measure_fill"
    ]
    assert not decode_system_constrained(
        [BeamCandidate(-0.5, (unequal_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    ).valid
    multibeat_txt = (
        hdr4
        + "m 1\n1.1: C4/8[beam1=start,up] "
        + " ".join("D4/8[beam1=continue,up]" for _ in range(4))
        + " E4/8[beam1=end,up] F4/2[up]\n2.1: C3/1\n"
    )
    assert [
        d.code for d in validate_document(parse_document(multibeat_txt))
    ] == ["semantic/measure_fill"]
    assert not decode_system_constrained(
        [BeamCandidate(-0.5, (multibeat_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    ).valid
    cross68_txt = (
        hdr68
        + "m 1\n1.1: r/4 C4/8[beam1=start,up] D4/8[beam1=continue,up]"
        + " E4/8[beam1=end,up] r/4\n2.1: C3/4.[up] G2/4.[up]\n"
    )
    assert not decode_system_constrained(
        [BeamCandidate(-0.5, (cross68_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    ).valid
    # Trailing zero-duration direction (<p>) at frame.end does NOT bias tie
    trail_dir_txt = (
        hdr4
        + "m 1\n1.1: C4/8[beam1=start,up] D4/8[beam1=continue,up]"
        + " E4/8[beam1=end,up] r/4. F4/8[beam1=start,up]"
        + " G4/8[beam1=continue,up] A4/8[beam1=end,up]\n2.1: C3/1 <p>\n"
    )
    assert not decode_system_constrained(
        [BeamCandidate(-0.5, (trail_dir_txt,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    ).valid


def test_w8_arma_eval_reuse_and_crop_provenance(  # noqa: PLR0915
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify --reuse-arma-eval-dir accepts valid cache and rejects drift."""
    dl = tmp_path / "downloads"
    runs = tmp_path / "runs"
    td = tmp_path / "td"
    ckpt_a = tmp_path / "ckpt-a"
    dl.mkdir()
    runs.mkdir()
    td.mkdir()
    ckpt_a.mkdir()
    (ckpt_a / "adapter.safetensors").write_bytes(b"weights-v1")

    gid = "gold-07"
    sample_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<score-partwise version="4.0"><part-list>'
        '<score-part id="P1"><part-name>P</part-name></score-part>'
        '</part-list><part id="P1"><measure number="1">'
        "<attributes><divisions>1</divisions><key><fifths>0</fifths></key>"
        "<time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>"
        '<clef number="1"><sign>G</sign><line>2</line></clef>'
        '<clef number="2"><sign>F</sign><line>4</line></clef></attributes>'
        "<note><pitch><step>C</step><octave>4</octave></pitch>"
        "<duration>4</duration><voice>1</voice><type>whole</type>"
        "<staff>1</staff></note><backup><duration>4</duration></backup>"
        "<note><pitch><step>C</step><octave>3</octave></pitch>"
        "<duration>4</duration><voice>5</voice><type>whole</type>"
        "<staff>2</staff></note></measure></part></score-partwise>"
    )
    pm = {
        "gold_id": gid,
        "group": "G5",
        "measure_count": 1,
        "converged_aspects": ["pitch", "rhythm"],
        "open_reading_masks": [],
        "systems": [
            {
                "page_index": 1,
                "system_index": 1,
                "facsimile_box_px": [4.0, 4.0, 60.0, 30.0],
                "ordinal_range": [1, 1],
            }
        ],
    }
    draft_xml = sample_xml.replace(
        "<step>C</step><octave>4", "<step>D</step><octave>4"
    )
    (td / "gold" / gid).mkdir(parents=True)
    (td / "gold" / gid / "draft.musicxml").write_text(draft_xml, "utf-8")
    (td / "gold" / gid / "accepted.musicxml").write_text(sample_xml, "utf-8")
    (td / "traindev-manifest.json").write_text(
        json.dumps({"pieces": [pm]}), "utf-8"
    )
    digests = {
        rel: hashlib.sha256((td / rel).read_bytes()).hexdigest()
        for rel in (
            "traindev-manifest.json",
            f"gold/{gid}/draft.musicxml",
            f"gold/{gid}/accepted.musicxml",
        )
    }

    def fake_blind_inputs(*_a: object, **_kw: object) -> tuple[Any, ...]:
        return ([(gid, 1, b"png")], {gid: draft_xml}, None)

    def fake_extract(
        _items: object, crops_dir: Path, wb: Any, run_root: Path
    ) -> tuple[Any, ...]:
        crops_dir.mkdir(parents=True, exist_ok=True)
        cp = crops_dir / f"{gid}-p01-s01.png"
        wb.write_bytes(cp, b"crop-bytes-1", run_root)
        return (
            {gid: {1: [(0, (4.0, 4.0, 60.0, 30.0))]}},
            {gid: [(1, 1)]},
            {gid: [(4.0, 4.0, 60.0, 30.0)]},
            [
                {
                    "gold_id": gid,
                    "expected_pages": [1],
                    "crops": [
                        {
                            "page_index": 1,
                            "page_system_index": 1,
                            "crop_path": str(cp),
                        }
                    ],
                }
            ],
        )

    decode_calls = [0]

    def fake_decode(**_kw: object) -> dict[str, list[Any]]:
        decode_calls[0] += 1
        return {
            gid: [
                w8_runner.SystemDecodeResult(
                    valid=False, abstention_reason="parse_invalid"
                )
            ]
        }

    monkeypatch.setattr(
        w8_ledgers, "verify_all_ten_w1_to_w7_ledgers", lambda *_a, **_k: {}
    )
    monkeypatch.setattr(
        w8_runner, "_read_blind_traindev_inputs_only", fake_blind_inputs
    )
    monkeypatch.setattr(
        w8_runner, "_extract_blind_crops_into_scratch", fake_extract
    )
    monkeypatch.setattr(w8_runner, "_decode_arm_across_folds", fake_decode)
    monkeypatch.setattr(
        w8_runner,
        "open_verified_traindev_root",
        lambda _p: base_ledgers.VerifiedTrainDevRoot(td, digests),
    )
    monkeypatch.setattr(
        w8_runner, "_reconstruct_eval_piece_tables", lambda *_a, **_k: []
    )

    src_dir = runs / "w8-src"
    src_rep = w8_runner.run_w8_traindev_eval(
        dl,
        src_dir,
        traindev_root=td,
        arma_checkpoint=ckpt_a,
        formal=False,
        tiny_fixture=True,
        namespace_prefix=(),
    )
    assert decode_calls[0] == 1
    assert isinstance(src_rep["arma_blind_crops_sha256"], str)

    # 1. Exact reuse succeeds without calling _decode_arm_across_folds
    reuse_rep = w8_runner.run_w8_traindev_eval(
        dl,
        runs / "w8-reuse-ok",
        traindev_root=td,
        arma_checkpoint=ckpt_a,
        reuse_arma_eval_dir=src_dir,
        formal=False,
        tiny_fixture=True,
        namespace_prefix=(),
    )
    assert decode_calls[0] == 1
    assert (
        reuse_rep["arma_blind_crops_sha256"]
        == src_rep["arma_blind_crops_sha256"]
    )

    # 2. Decode-setting mismatch and checkpoint mismatch reject
    with pytest.raises(StopConditionError, match="different settings"):
        w8_runner.run_w8_traindev_eval(
            dl,
            runs / "w8-bad-flag",
            traindev_root=td,
            arma_checkpoint=ckpt_a,
            reuse_arma_eval_dir=src_dir,
            salvage_measures=True,
            formal=False,
            tiny_fixture=True,
            namespace_prefix=(),
        )
    other_ckpt = tmp_path / "ckpt-other"
    other_ckpt.mkdir()
    (other_ckpt / "adapter.safetensors").write_bytes(b"weights-v2")
    with pytest.raises(StopConditionError, match="different settings"):
        w8_runner.run_w8_traindev_eval(
            dl,
            runs / "w8-bad-ckpt",
            traindev_root=td,
            arma_checkpoint=other_ckpt,
            reuse_arma_eval_dir=src_dir,
            formal=False,
            tiny_fixture=True,
            namespace_prefix=(),
        )

    # 3. Legacy report (no arma_blind_crops_sha256) verifies via sidecar &
    #    preserves None provenance; tampered sidecar bbox or raw hash rejects
    leg_ev_p = src_dir / "report" / "w8-traindev-eval.json"
    leg_ev = json.loads(leg_ev_p.read_text("utf-8"))
    orig_crops_sha = leg_ev.pop("arma_blind_crops_sha256")
    leg_ev_p.write_text(json.dumps(leg_ev), "utf-8")
    leg_rep = w8_runner.run_w8_traindev_eval(
        dl,
        runs / "w8-reuse-legacy",
        traindev_root=td,
        arma_checkpoint=ckpt_a,
        reuse_arma_eval_dir=src_dir,
        formal=False,
        tiny_fixture=True,
        namespace_prefix=(),
    )
    assert leg_rep["arma_blind_crops_sha256"] is None

    leg_ev["arma_blind_crops_sha256"] = "0" * 64
    leg_ev_p.write_text(json.dumps(leg_ev), "utf-8")
    with pytest.raises(StopConditionError, match="blind_crops_sha256 mismatch"):
        w8_runner.run_w8_traindev_eval(
            dl,
            runs / "w8-bad-digest",
            traindev_root=td,
            arma_checkpoint=ckpt_a,
            reuse_arma_eval_dir=src_dir,
            formal=False,
            tiny_fixture=True,
            namespace_prefix=(),
        )

    leg_ev.pop("arma_blind_crops_sha256")
    leg_ev_p.write_text(json.dumps(leg_ev), "utf-8")
    sc_p = src_dir / "logs" / "w7-sidecar.jsonl"
    sc_orig = sc_p.read_text("utf-8")
    sc_row = json.loads(sc_orig.splitlines()[0])
    sc_row["page_system_bbox_px"] = [4, 4, 61, 30]
    sc_p.write_text(json.dumps(sc_row) + "\n", "utf-8")
    with pytest.raises(StopConditionError, match=r"w7-sidecar\.jsonl"):
        w8_runner.run_w8_traindev_eval(
            dl,
            runs / "w8-bad-bbox",
            traindev_root=td,
            arma_checkpoint=ckpt_a,
            reuse_arma_eval_dir=src_dir,
            formal=False,
            tiny_fixture=True,
            namespace_prefix=(),
        )
    sc_p.write_text(sc_orig, "utf-8")
    leg_ev["arma_blind_crops_sha256"] = orig_crops_sha
    leg_ev["raw_system_predictions_sha256"] = "f" * 64
    leg_ev_p.write_text(json.dumps(leg_ev), "utf-8")
    with pytest.raises(StopConditionError, match="drifted"):
        w8_runner.run_w8_traindev_eval(
            dl,
            runs / "w8-bad-raw",
            traindev_root=td,
            arma_checkpoint=ckpt_a,
            reuse_arma_eval_dir=src_dir,
            formal=False,
            tiny_fixture=True,
            namespace_prefix=(),
        )


def test_consensus_unprinted_meter_recovery_on_segment_roots() -> None:
    """Verify unprinted 3/4, 6/8, 2/4, 3/8 root meter recovery & fail-closed."""
    hdr44 = (
        "format: text-score/2\nkey: -1\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
    )
    # 1. Whole-system 3/4 recovery via distinguishing simple-beat [8 8] beam
    txt_34 = (
        hdr44
        + "m 1\n1.1: C4/8[beam1=start,up] D4/8[beam1=end,up] E4/4[up]"
        + " F4/4[up]\n2.1: F3/2[down] C3/4[up]\n"
        + "m 2\n1.1: F4/2[up] A4/4[up]\n2.1: F2/2.[up]\n"
    )
    r34 = decode_system_constrained(
        [BeamCandidate(-0.5, (txt_34,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert r34.valid
    assert not r34.salvaged
    assert "time: 3/4" in (r34.text or "")

    # 1b. Beam-free or conflicting 3/4-vs-6/8 evidence abstains fail-closed,
    #     and first-system clean m 5..m 6 does NOT wrap valid m 6 in ?(R)
    txt_beamless_34_68 = (
        hdr44
        + "m 1\n1.1: C4/4[up] D4/4[up] E4/4[up]\n2.1: F3/2[down] C3/4[up]\n"
        + "m 2\n1.1: F4/2[up] A4/4[up]\n2.1: F2/2.[up]\n"
    )
    assert not decode_system_constrained(
        [BeamCandidate(-0.5, (txt_beamless_34_68,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    ).valid
    txt_conflict_34_68 = (
        hdr44
        + "m 1\n1.1: C4/8[beam1=start,up] D4/8[beam1=end,up] E4/4[up]"
        + " F4/4[up]\n2.1: C3/8[beam1=start,up] D3/8[beam1=continue,up]"
        + " E3/8[beam1=end,up] G2/4.[up]\n"
        + "m 2\n1.1: B4/4.[down] G4/4.[up]\n2.1: G2/4.[up] C3/4.[up]\n"
    )
    assert not decode_system_constrained(
        [BeamCandidate(-0.5, (txt_conflict_34_68,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    ).valid
    txt_m5_first = (
        hdr44.replace('"measure":1', '"measure":5')
        + "m 5\n1.1: C4/1\n2.1: C3/1\n"
        + "m 6\n1.1: D4/1\n2.1: D3/1\n"
    )
    assert not decode_system_constrained(
        [BeamCandidate(-0.5, (txt_m5_first,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    ).valid

    # 2. Compound 6/8 disambiguated from 3/4 by dotted-quarter 3-eighth beams
    txt_68 = (
        hdr44
        + "m 1\n1.1: C4/8[beam1=start,up] D4/8[beam1=continue,up]"
        + " E4/8[beam1=end,up] F4/8[beam1=start,up] G4/8[beam1=continue,up]"
        + " A4/8[beam1=end,up]\n2.1: C3/4.[up] G2/4.[up]\n"
        + "m 2\n1.1: B4/4.[down] G4/4.[up]\n2.1: G2/4.[up] C3/4.[up]\n"
    )
    r68 = decode_system_constrained(
        [BeamCandidate(-0.5, (txt_68,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert r68.valid
    assert "time: 6/8" in (r68.text or "")

    # 3. Salvage fallback recovers 3/4 when 2 bars are 3/4 and 1 bar is broken
    txt_salv34 = txt_34 + "m 3\n1.1: C4/8\n2.1: C3/4\n"
    rs34 = decode_system_constrained(
        [BeamCandidate(-0.5, (txt_salv34,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert rs34.valid
    assert rs34.salvaged
    assert "time: 3/4" in (rs34.text or "")
    assert "?(3/4)" in (rs34.text or "")

    # 4. Non-root system (prior_systems non-empty) NEVER overrides carried meter
    prior_doc = parse_document(
        hdr44.replace("is_final", "") + "m 1\n1.1: C4/1\n2.1: C3/1\n"
    )
    assert isinstance(prior_doc, SystemDocument)
    txt_nonroot = (
        hdr44.replace("system: 1", "system: 2").replace(
            '"measure":1', '"measure":2'
        )
        + "m 2\n1.1: C4/4[up] D4/4[up] E4/4[up]\n2.1: F3/2[down] C3/4[up]\n"
        + "m 3\n1.1: F4/2[up] A4/4[up]\n2.1: F2/2.[up]\n"
    )
    assert not decode_system_constrained(
        [BeamCandidate(-0.5, (txt_nonroot,))],
        [prior_doc],
        expected_page_system=(1, 2),
        is_final_system=True,
        salvage_measures=True,
    ).valid

    # 5. Bars after explicit time=3/4 do NOT vote on m 1 root meter
    txt_post_time = (
        hdr44
        + "m 1\n1.1: C4/4[up] D4/4[up] E4/4[up]\n2.1: F3/2[down] C3/4[up]\n"
        + "m 2 time=3/4\n1.1: F4/2[up] A4/4[up]\n2.1: F2/2.[up]\n"
        + "m 3\n1.1: C4/4[up] D4/4[up] E4/4[up]\n2.1: F2/2.[up]\n"
    )
    res_pt = decode_system_constrained(
        [BeamCandidate(-0.5, (txt_post_time,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert res_pt.salvaged
    assert "time: 4/4" in (res_pt.text or "")

    # 6. Salvage prefers consensus 3/4 (3 good bars) over 4/4 (1 good bar)
    txt_prefer34 = (
        hdr44
        + "m 1\n1.1: C4/8[beam1=start,up] D4/8[beam1=end,up] E4/4[up]"
        + " F4/4[up]\n2.1: F3/2[down] C3/4[up]\n"
        + "m 2\n1.1: F4/2[up] A4/4[up]\n2.1: F2/2.[up]\n"
        + "m 3\n1.1: G4/2[up] E4/4[up]\n2.1: C3/2.[up]\n"
        + "m 4\n1.1: C4/1\n2.1: C3/1\n"
        + "m 5\n1.1: C4/8\n2.1: C3/8\n"
    )
    res_pref = decode_system_constrained(
        [BeamCandidate(-0.5, (txt_prefer34,))],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
        salvage_measures=True,
    )
    assert res_pref.valid
    assert res_pref.salvaged
    assert "time: 3/4" in (res_pref.text or "")


def test_routing_clean_after_salvage_and_concurrent_shard_lifecycle(  # noqa: PLR0915
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify post-salvage clean Tier-2 routing, 0-crop cache, & shard pool."""
    # 1. Clean whole system after salvaged system keeps salvaged_only=False
    #    while ?(R)-pinned slot stays excluded
    hdr = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
    )
    bar_16 = " ".join("G4/16" for _ in range(16))
    s0_salv = decode_system_constrained(
        [
            BeamCandidate(
                -0.5,
                (
                    hdr
                    + f"m 1\n1.1: {bar_16}\n2.1: C3/1\n"
                    + "m 2\n1.1: D4/2\n2.1: C3/1\n",
                ),
            )
        ],
        [],
        expected_page_system=(1, 1),
        salvage_measures=True,
    )
    assert s0_salv.valid
    assert s0_salv.salvaged
    s1_clean_txt = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 2\n"
        'carry-in: {"measure":3,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        f"m 3\n1.1: {bar_16}\n2.1: C3/1\n"
        f"m 4\n1.1: {bar_16}\n2.1: C3/1\n"
    )
    s1_clean = decode_system_constrained(
        [BeamCandidate(-0.3, (s1_clean_txt,))],
        [s0_salv.document] if s0_salv.document is not None else [],
        expected_page_system=(1, 2),
        is_final_system=True,
        salvage_measures=True,
    )
    assert s1_clean.valid
    assert not s1_clean.salvaged
    draft_4 = decode_system_constrained(
        [
            BeamCandidate(
                -0.1,
                (
                    hdr
                    + "".join(
                        f"m {m}\n1.1: C4/1\n2.1: C3/1\n" for m in range(1, 5)
                    ),
                ),
            )
        ],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
    )
    draft_asm, _, _ = system_results_to_segmented_assembly([(1, 1)], [draft_4])
    assert draft_asm.xml_text is not None
    coords = [(1, 1), (1, 2)]
    salv_asm, _, _ = system_results_to_segmented_assembly(
        coords, [s0_salv, s1_clean], allow_review_markers=True
    )
    cal_id = Calibrator("temperature", "insufficient_support", 0, 0, None)
    _, salv_ms, salv_ords = rank_blind_draft_windowed(
        "gold-07", salv_asm, blind_coords=coords, draft_xml=draft_asm.xml_text
    )
    routed_ms, routed_ords = _build_clean_primary_blind_for_routing(
        {"gold-07": [s0_salv, s1_clean]},
        salvage_assemblies={"gold-07": salv_asm},
        coords_by_gid={"gold-07": coords},
        draft_xml_by_gid={"gold-07": draft_asm.xml_text},
        cal_by_gid={"gold-07": cal_id},
        salvage_blind_measures=salv_ms,
        salvage_aligned={"gold-07": salv_ords},
    )
    by_ord = {m.draft_ordinal: m for m in routed_ms}
    assert routed_ords["gold-07"] == {1, 3, 4}
    assert 2 not in routed_ords["gold-07"]  # noqa: PLR2004
    assert by_ord[1].salvaged_only is True
    assert by_ord[3].salvaged_only is False
    assert by_ord[4].salvaged_only is False

    # 1b. Layer-1-only (fingering) discrepancy is counted for full-vocabulary
    #     Arm A (include_layer1_disagreements=True) and ignored for Arm B
    fng_sys = decode_system_constrained(
        [
            BeamCandidate(
                -0.1,
                (
                    hdr
                    + "m 1\n1.1: C4f1/1\n2.1: C3/1\n"
                    + "".join(
                        f"m {m}\n1.1: C4/1\n2.1: C3/1\n" for m in range(2, 5)
                    ),
                ),
            )
        ],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
    )
    assert fng_sys.valid
    fng_asm, _, _ = system_results_to_segmented_assembly([(1, 1)], [fng_sys])
    _, fng_l2, _ = rank_blind_draft_windowed(
        "gold-07",
        fng_asm,
        blind_coords=[(1, 1)],
        draft_xml=draft_asm.xml_text,
        include_layer1_disagreements=False,
    )
    _, fng_l1, _ = rank_blind_draft_windowed(
        "gold-07",
        fng_asm,
        blind_coords=[(1, 1)],
        draft_xml=draft_asm.xml_text,
        include_layer1_disagreements=True,
    )
    assert fng_l2[0].delta == 0
    assert fng_l1[0].delta > 0

    # 1c. Clean crop 0 -> salvaged crop 1 -> clean crop 2: crop 2 keeps
    #     salvaged_only=False even though clean_asm cannot bridge m 1 -> m 4
    c0_ok = decode_system_constrained(
        [BeamCandidate(-0.2, (hdr + f"m 1\n1.1: {bar_16}\n2.1: C3/1\n",))],
        [],
        expected_page_system=(1, 1),
        salvage_measures=True,
    )
    c1_salv_txt = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 2\n"
        'carry-in: {"measure":2,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        f"m 2\n1.1: {bar_16}\n2.1: C3/1\n"
        "m 3\n1.1: D4/2\n2.1: C3/1\n"
    )
    c1_salv = decode_system_constrained(
        [BeamCandidate(-0.4, (c1_salv_txt,))],
        [c0_ok.document] if c0_ok.document is not None else [],
        expected_page_system=(1, 2),
        salvage_measures=True,
    )
    c2_ok_txt = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 3\n"
        'carry-in: {"measure":4,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        f"m 4\n1.1: {bar_16}\n2.1: C3/1\n"
    )
    c2_ok = decode_system_constrained(
        [BeamCandidate(-0.2, (c2_ok_txt,))],
        [d for d in (c0_ok.document, c1_salv.document) if d is not None],
        expected_page_system=(1, 3),
        is_final_system=True,
        salvage_measures=True,
    )
    coords3 = [(1, 1), (1, 2), (1, 3)]
    salv3, _, _ = system_results_to_segmented_assembly(
        coords3, [c0_ok, c1_salv, c2_ok], allow_review_markers=True
    )
    _, sm3, so3 = rank_blind_draft_windowed(
        "gold-07",
        salv3,
        blind_coords=coords3,
        draft_xml=draft_asm.xml_text,
        include_layer1_disagreements=True,
    )
    rm3, ro3 = _build_clean_primary_blind_for_routing(
        {"gold-07": [c0_ok, c1_salv, c2_ok]},
        salvage_assemblies={"gold-07": salv3},
        coords_by_gid={"gold-07": coords3},
        draft_xml_by_gid={"gold-07": draft_asm.xml_text},
        cal_by_gid={"gold-07": cal_id},
        salvage_blind_measures=sm3,
        salvage_aligned={"gold-07": so3},
    )
    by_ord3 = {m.draft_ordinal: m for m in rm3}
    assert ro3["gold-07"] == {1, 2, 4}
    assert by_ord3[1].salvaged_only is False
    assert by_ord3[2].salvaged_only is True
    assert by_ord3[4].salvaged_only is False

    # 1d. _verify_eval_lineage rejects unverified legacy parent across BOTH
    #     salvage and non-salvage GRPO paths on valid synthetic GRPO ancestry
    stale_rank_parent = tmp_path / "parent-stale-rank"
    (stale_rank_parent / "report").mkdir(parents=True)
    (stale_rank_parent / "report" / "w8-traindev-eval.json").write_text(
        json.dumps(
            {
                "evaluated_arma_checkpoints_sha256": dict.fromkeys(
                    ("0", "1", "2", "3"),
                    w8_runner.PINNED_W6_ARMA_50K_FILES_SHA256,
                ),
                "evaluated_armb_checkpoint_sha256": (
                    PINNED_W6_ARMB_50K_FILES_SHA256
                ),
                "is_synthetic_only": True,
                "lineage_verified": True,
                "max_measure_tokens": 768,
                "max_system_tokens": 3072,
                "num_beams": 3,
                "salvage_measures": False,
            }
        ),
        encoding="utf-8",
    )
    grpo_d = tmp_path / "grpo-tr"
    grpo_d.mkdir()
    (grpo_d / "grpo-summary.json").write_text(
        json.dumps(
            {
                "best_checkpoint_files_sha256": (
                    w8_runner.PINNED_W6_ARMA_50K_FILES_SHA256
                ),
                "parent_checkpoint_files_sha256": (
                    w8_runner.PINNED_W6_ARMA_50K_FILES_SHA256
                ),
            }
        ),
        encoding="utf-8",
    )
    for salv_flag in (False, True):
        with pytest.raises(StopConditionError, match="matching ranking"):
            w8_runner._verify_eval_lineage(  # noqa: SLF001
                purpose="w8_grpo",
                eval_ckpt_shas=dict.fromkeys(
                    ("0", "1", "2", "3"),
                    w8_runner.PINNED_W6_ARMA_50K_FILES_SHA256,
                ),
                armb_eval_sha=PINNED_W6_ARMB_50K_FILES_SHA256,
                parent_eval_dir=stale_rank_parent,
                train_run_dirs=[grpo_d],
                salvage_measures=salv_flag,
                max_measure_tokens=768,
                max_system_tokens=3072,
                num_beams=3,
            )

    # 2. Zero-system piece extraction initializes [] & formal Arm B reuse
    #    rejects missing armb_blind_crops_sha256 or lineage_verified=False
    wb0 = w7_ledgers.W7WriteBudget(allowance_bytes=10_000_000)
    monkeypatch.setattr(
        w8_runner.w5_detectors,
        "detect_grand_staff_systems_blind",
        lambda _im: [],
    )
    im_buf = io.BytesIO()
    Image.new("L", (64, 64), color=255).save(im_buf, format="PNG")
    _, coords_0, boxes_0, wp_0 = _extract_blind_crops_into_scratch(
        [("gold-07", 1, im_buf.getvalue())],
        tmp_path / "zero_crops",
        wb0,
        tmp_path,
    )
    assert coords_0 == {"gold-07": []}
    assert boxes_0 == {"gold-07": []}
    cur_0_sha = _digest_worker_crops(wp_0, boxes_0)
    _verify_reused_arm_crops(
        {"gold-07": []},
        reuse_dir=tmp_path,
        expected_crops_sha=cur_0_sha,
        cur_crops_sha=cur_0_sha,
        coords_by_gid=coords_0,
        crop_boxes_by_gid=boxes_0,
    )

    dl_b = tmp_path / "downloads"
    runs_b = tmp_path / "runs"
    td_b = tmp_path / "td-b"
    dl_b.mkdir()
    runs_b.mkdir()
    td_b.mkdir()
    monkeypatch.setattr(
        w8_runner,
        "source_state",
        lambda *_a, **_k: {"commit": "a" * 40, "dirty": False},
    )
    monkeypatch.setattr(
        w8_runner, "verify_w8_gpu_venv_ready", lambda *_a, **_k: {}
    )
    monkeypatch.setattr(
        w8_ledgers, "verify_all_ten_w1_to_w7_ledgers", lambda *_a, **_k: {}
    )
    leg_b_dir = tmp_path / "leg-armb"
    (leg_b_dir / "report").mkdir(parents=True)
    (leg_b_dir / "logs").mkdir(parents=True)
    raw_b_bytes = json.dumps({"armb_resumed": {"gold-07": []}}).encode("utf-8")
    (leg_b_dir / "logs" / "raw-system-predictions.json").write_bytes(
        raw_b_bytes
    )
    base_b_ev: dict[str, Any] = {
        "raw_system_predictions_sha256": hashlib.sha256(
            raw_b_bytes
        ).hexdigest(),
        "max_measure_tokens": 768,
        "max_system_tokens": 3072,
        "num_beams": 3,
        "salvage_measures": False,
        "lineage_verified": True,
        "evaluated_armb_checkpoint_sha256": PINNED_W6_ARMB_50K_FILES_SHA256,
    }
    (leg_b_dir / "report" / "w8-traindev-eval.json").write_text(
        json.dumps(base_b_ev), encoding="utf-8"
    )
    ckpt_dummy = tmp_path / "ckpt-d"
    ckpt_dummy.mkdir()
    (ckpt_dummy / "a.safetensors").write_bytes(b"1")
    ckpt_dummy2 = tmp_path / "ckpt-d2"
    ckpt_dummy2.mkdir()
    (ckpt_dummy2 / "a.safetensors").write_bytes(b"2")
    with pytest.raises(StopConditionError, match="reused Arm B predictions"):
        w8_runner.run_w8_traindev_eval(
            dl_b,
            runs_b / "w8-eval-miss-sha",
            traindev_root=td_b,
            arma_checkpoint=ckpt_dummy,
            reuse_armb_eval_dir=leg_b_dir,
            formal=True,
            tiny_fixture=False,
            namespace_prefix=(),
        )
    (leg_b_dir / "report" / "w8-traindev-eval.json").write_text(
        json.dumps(
            {
                **base_b_ev,
                "armb_blind_crops_sha256": "b" * 64,
                "lineage_verified": False,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(StopConditionError, match="reused Arm B predictions"):
        w8_runner.run_w8_traindev_eval(
            dl_b,
            runs_b / "w8-eval-unver-b",
            traindev_root=td_b,
            arma_checkpoint=ckpt_dummy,
            reuse_armb_eval_dir=leg_b_dir,
            formal=True,
            tiny_fixture=False,
            namespace_prefix=(),
        )

    # 3. Concurrent _decode_arm_across_folds via _run_w7_worker_budgeted:
    #    merged multi-shard results, sibling failure + quota refund, SIGTERM
    #    cancellation, and WorkerUnreapedError preserving scratch & reservation
    fake_py = tmp_path / "py"
    monkeypatch.setattr(
        w8_runner, "_optimal_gpu_infer_workers", lambda *_a, **_k: 2
    )
    monkeypatch.setattr(w8_runner, "_SHARD_STAGGER_SECONDS", 0.0)
    fold_ckpts = {0: ckpt_dummy, 1: ckpt_dummy2, 2: ckpt_dummy, 3: ckpt_dummy2}
    crop_f = tmp_path / "crop_stub.png"
    crop_f.write_bytes(b"stub-png")
    crop_entry = {
        "page_index": 1,
        "page_system_index": 1,
        "crop_path": str(crop_f),
    }
    pieces_2 = [
        {
            "gold_id": "gold-07",
            "expected_pages": [1],
            "crops": [crop_entry, crop_entry],
        },
        {"gold_id": "gold-13", "expected_pages": [1], "crops": [crop_entry]},
    ]

    def _sup_ok(_cmd: Sequence[str], **kw: Any) -> WorkerOutcome:
        sc_dir = kw["scratch"]
        cfg_j = json.loads((sc_dir / "heartbeat_job.json").read_text("utf-8"))
        out_j = tmp_path / cfg_j["output_json"]
        out_j.write_text(
            json.dumps(
                {
                    "pieces": {
                        str(p["gold_id"]): {"systems": []}
                        for p in cfg_j["pieces"]
                    }
                }
            ),
            encoding="utf-8",
        )
        return WorkerOutcome(
            returncode=0,
            completed_pages=int(kw["page_count"]),
        )

    monkeypatch.setattr(w7_runner, "run_supervised_worker", _sup_ok)
    wb_ok = w7_ledgers.W7WriteBudget(allowance_bytes=5_000_000)
    merged = _decode_arm_across_folds(
        arm="arm-b",
        fold_checkpoints=fold_ckpts,
        worker_pieces=pieces_2,
        gpu_py=fake_py,
        downloads=dl_b,
        scratch=tmp_path / "sh_ok",
        run_root=tmp_path,
        write_budget=wb_ok,
        worker_lock_fd=0,
        max_measure_tokens=768,
        max_system_tokens=3072,
        num_beams=3,
        tiny_fixture=False,
        namespace_prefix=(),
    )
    assert set(merged) == {"gold-07", "gold-13"}
    assert 0 < wb_ok.used_bytes < 50_000  # noqa: PLR2004

    def _sup_fail(_cmd: Sequence[str], **kw: Any) -> WorkerOutcome:
        sc_dir = kw["scratch"]
        cfg_j = json.loads((sc_dir / "heartbeat_job.json").read_text("utf-8"))
        if str(cfg_j["pieces"][0]["gold_id"]) == "gold-13":
            return WorkerOutcome(returncode=1, completed_pages=0)
        tmp_path.joinpath(cfg_j["output_json"]).write_text(
            json.dumps({"pieces": {"gold-07": {"systems": []}}}),
            encoding="utf-8",
        )
        return WorkerOutcome(
            returncode=0,
            completed_pages=int(kw["page_count"]),
        )

    monkeypatch.setattr(w7_runner, "run_supervised_worker", _sup_fail)
    wb_fail = w7_ledgers.W7WriteBudget(allowance_bytes=5_000_000)
    with pytest.raises(StopConditionError, match="isolated inference worker"):
        _decode_arm_across_folds(
            arm="arm-b",
            fold_checkpoints=fold_ckpts,
            worker_pieces=pieces_2,
            gpu_py=fake_py,
            downloads=dl_b,
            scratch=tmp_path / "sh_fail",
            run_root=tmp_path,
            write_budget=wb_fail,
            worker_lock_fd=0,
            max_measure_tokens=768,
            max_system_tokens=3072,
            num_beams=3,
            tiny_fixture=False,
            namespace_prefix=(),
        )
    assert wb_fail.used_bytes < 50_000  # noqa: PLR2004

    def _sup_sigterm(_cmd: Sequence[str], **kw: Any) -> WorkerOutcome:
        sc_dir = kw["scratch"]
        cfg_j = json.loads((sc_dir / "heartbeat_job.json").read_text("utf-8"))
        ce = kw["cancel_event"]
        assert ce is not None
        ce.set_from_signal()
        tmp_path.joinpath(cfg_j["output_json"]).write_text(
            json.dumps(
                {
                    "pieces": {
                        str(p["gold_id"]): {"systems": []}
                        for p in cfg_j["pieces"]
                    }
                }
            ),
            encoding="utf-8",
        )
        return WorkerOutcome(
            returncode=0,
            completed_pages=int(kw["page_count"]),
        )

    monkeypatch.setattr(w7_runner, "run_supervised_worker", _sup_sigterm)
    wb_sig = w7_ledgers.W7WriteBudget(allowance_bytes=5_000_000)
    with pytest.raises(StopConditionError, match="SIGTERM"):
        _decode_arm_across_folds(
            arm="arm-b",
            fold_checkpoints=fold_ckpts,
            worker_pieces=pieces_2,
            gpu_py=fake_py,
            downloads=dl_b,
            scratch=tmp_path / "sh_sig",
            run_root=tmp_path,
            write_budget=wb_sig,
            worker_lock_fd=0,
            max_measure_tokens=768,
            max_system_tokens=3072,
            num_beams=3,
            tiny_fixture=False,
            namespace_prefix=(),
        )
    assert wb_sig.used_bytes < 50_000  # noqa: PLR2004

    both_started = threading.Barrier(2)
    sib_written = [0]

    def _sup_unreaped(_cmd: Sequence[str], **kw: Any) -> WorkerOutcome:
        both_started.wait(timeout=5.0)
        sc_dir = kw["scratch"]
        job_p = sc_dir / "heartbeat_job.json"
        cfg_j = json.loads(job_p.read_text("utf-8"))
        if str(cfg_j["pieces"][0]["gold_id"]) == "gold-07":
            msg = "still alive after SIGKILL"
            raise w8_runner.WorkerUnreapedError(msg)
        out_f = tmp_path.joinpath(cfg_j["output_json"])
        out_f.write_text(
            json.dumps(
                {
                    "pieces": {
                        str(p["gold_id"]): {"systems": []}
                        for p in cfg_j["pieces"]
                    }
                }
            ),
            encoding="utf-8",
        )
        sib_written[0] = job_p.stat().st_size + out_f.stat().st_size
        return WorkerOutcome(
            returncode=0,
            completed_pages=int(kw["page_count"]),
        )

    monkeypatch.setattr(w7_runner, "run_supervised_worker", _sup_unreaped)
    wb_unreaped = w7_ledgers.W7WriteBudget(allowance_bytes=5_000_000)
    expected_shard_cap = (5_000_000 - w8_runner._MIN_SHARD_QUOTA_BYTES) // 2  # noqa: SLF001
    with pytest.raises(w8_runner.WorkerUnreapedError, match="SIGKILL"):
        _decode_arm_across_folds(
            arm="arm-b",
            fold_checkpoints=fold_ckpts,
            worker_pieces=pieces_2,
            gpu_py=fake_py,
            downloads=dl_b,
            scratch=tmp_path / "sh_unreaped",
            run_root=tmp_path,
            write_budget=wb_unreaped,
            worker_lock_fd=0,
            max_measure_tokens=768,
            max_system_tokens=3072,
            num_beams=3,
            tiny_fixture=False,
            namespace_prefix=(),
        )
    assert wb_unreaped.used_bytes == expected_shard_cap + sib_written[0]

    def _sup_unreaped_single(_cmd: Sequence[str], **_kw: Any) -> WorkerOutcome:
        msg = "still alive after SIGKILL"
        raise w8_runner.WorkerUnreapedError(msg)

    monkeypatch.setattr(
        w7_runner, "run_supervised_worker", _sup_unreaped_single
    )
    monkeypatch.setattr(
        w8_runner,
        "_read_blind_traindev_inputs_only",
        lambda *_a, **_k: (
            [("gold-07", 1, im_buf.getvalue())],
            {"gold-07": draft_asm.xml_text},
            {},
        ),
    )
    monkeypatch.setattr(
        w8_runner,
        "_extract_blind_crops_into_scratch",
        lambda _items, c_dir, wb, r_root: (
            c_dir.mkdir(parents=True, exist_ok=True)
            or wb.write_bytes(c_dir / "c.png", b"1", r_root)
            or (
                {"gold-07": {1: [(0, (0.0, 0.0, 10.0, 10.0))]}},
                {"gold-07": [(1, 1), (1, 1)]},
                {
                    "gold-07": [
                        (0.0, 0.0, 10.0, 10.0),
                        (0.0, 0.0, 10.0, 10.0),
                    ]
                },
                [pieces_2[0]],
            )
        ),
    )
    unreaped_run = runs_b / "w8-unreaped-eval"
    with pytest.raises(w8_runner.WorkerUnreapedError, match="SIGKILL"):
        w8_runner.run_w8_traindev_eval(
            dl_b,
            unreaped_run,
            traindev_root=td_b,
            arma_checkpoint=ckpt_dummy,
            formal=False,
            tiny_fixture=True,
            namespace_prefix=(),
        )
    assert (unreaped_run / "scratch").is_dir()
    l_rows = [
        json.loads(line)
        for line in (dl_b / W8_RUN_LEDGER_NAME).read_text("utf-8").splitlines()
        if line.strip()
    ]
    assert len(l_rows) == 1
    assert l_rows[0]["event"] == "started"


def test_legacy_parent_phase2_replay_blocks_stale_recall_qualification(  # noqa: PLR0915
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify legacy parent replay seals Phase 2 flags & blocks stale recall."""
    dl = tmp_path / "downloads"
    runs = tmp_path / "runs"
    td = tmp_path / "td"
    ckpt_a = tmp_path / "ckpt-a"
    dl.mkdir()
    runs.mkdir()
    td.mkdir()
    ckpt_a.mkdir()
    (ckpt_a / "adapter.safetensors").write_bytes(b"weights-v1")

    gid = "gold-07"
    hdr = (
        "format: text-score/2\nkey: 0\ntime: 4/4\n"
        "clefs: G2 F4\ncarry: octave\npage: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
    )
    gold_sys = decode_system_constrained(
        [
            BeamCandidate(
                -0.1,
                (
                    hdr
                    + "".join(
                        f"m {m}\n1.1: C4/1\n2.1: C3/1\n" for m in range(1, 6)
                    ),
                ),
            )
        ],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
    )
    draft_sys = decode_system_constrained(
        [
            BeamCandidate(
                -0.1,
                (
                    hdr
                    + "m 1\n1.1: D4/1\n2.1: C3/1\n"
                    + "".join(
                        f"m {m}\n1.1: C4/1\n2.1: C3/1\n" for m in range(2, 6)
                    ),
                ),
            )
        ],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
    )
    cand_bad_flag_sys = decode_system_constrained(
        [
            BeamCandidate(
                -0.1,
                (
                    hdr
                    + "m 1\n1.1: D4/1\n2.1: C3/1\n"
                    + "m 2\n1.1: E4/1\n2.1: C3/1\n"
                    + "".join(
                        f"m {m}\n1.1: C4/1\n2.1: C3/1\n" for m in range(3, 6)
                    ),
                ),
            )
        ],
        [],
        expected_page_system=(1, 1),
        is_final_system=True,
    )
    gold_asm, _, _ = system_results_to_segmented_assembly([(1, 1)], [gold_sys])
    draft_asm, _, _ = system_results_to_segmented_assembly(
        [(1, 1)], [draft_sys]
    )
    assert gold_asm.xml_text is not None
    assert draft_asm.xml_text is not None

    pm = {
        "gold_id": gid,
        "group": "G5",
        "measure_count": 5,
        "converged_aspects": ["pitch", "rhythm"],
        "open_reading_masks": [],
        "systems": [
            {
                "page_index": 1,
                "system_index": 1,
                "facsimile_box_px": [4.0, 4.0, 60.0, 30.0],
                "ordinal_range": [1, 5],
            }
        ],
    }
    (td / "gold" / gid).mkdir(parents=True)
    (td / "gold" / gid / "draft.musicxml").write_text(
        draft_asm.xml_text, "utf-8"
    )
    (td / "gold" / gid / "accepted.musicxml").write_text(
        gold_asm.xml_text, "utf-8"
    )
    (td / "traindev-manifest.json").write_text(
        json.dumps({"pieces": [pm]}), "utf-8"
    )
    digests = {
        rel: hashlib.sha256((td / rel).read_bytes()).hexdigest()
        for rel in (
            "traindev-manifest.json",
            f"gold/{gid}/draft.musicxml",
            f"gold/{gid}/accepted.musicxml",
        )
    }
    crop_bytes = [b"crop-bytes-1"]

    def fake_extract(
        _items: object, crops_dir: Path, wb: Any, run_root: Path
    ) -> tuple[Any, ...]:
        crops_dir.mkdir(parents=True, exist_ok=True)
        cp = crops_dir / f"{gid}-p01-s01.png"
        wb.write_bytes(cp, crop_bytes[0], run_root)
        return (
            {gid: {1: [(0, (4.0, 4.0, 60.0, 30.0))]}},
            {gid: [(1, 1)]},
            {gid: [(4.0, 4.0, 60.0, 30.0)]},
            [
                {
                    "gold_id": gid,
                    "expected_pages": [1],
                    "crops": [
                        {
                            "page_index": 1,
                            "page_system_index": 1,
                            "crop_path": str(cp),
                        }
                    ],
                }
            ],
        )

    cur_sys = [gold_sys]
    monkeypatch.setattr(w8_runner, "W7_BASELINE_CONVERGED_ZERO_ERR", 2)
    monkeypatch.setattr(w8_runner, "W7_BASELINE_CONVERGED_SR20_RECALL", 0.0)
    monkeypatch.setattr(
        w8_ledgers, "verify_all_ten_w1_to_w7_ledgers", lambda *_a, **_k: {}
    )
    monkeypatch.setattr(
        w8_runner,
        "_read_blind_traindev_inputs_only",
        lambda *_a, **_k: ([(gid, 1, b"png")], {gid: draft_asm.xml_text}, None),
    )
    monkeypatch.setattr(
        w8_runner, "_extract_blind_crops_into_scratch", fake_extract
    )
    monkeypatch.setattr(
        w8_runner,
        "_decode_arm_across_folds",
        lambda **_kw: {gid: [cur_sys[0]]},
    )
    monkeypatch.setattr(
        w8_runner,
        "open_verified_traindev_root",
        lambda _p: base_ledgers.VerifiedTrainDevRoot(td, digests),
    )
    base_tbl = w8_runner._piece_table_from_score(  # noqa: SLF001
        {**pm, "split": "TRAIN_DEV", "book_cohort": "book1"},
        w8_runner.score_prediction(gold_asm.xml_text, gold_asm.xml_text),
        l1_converged_only=True,
    )
    monkeypatch.setattr(
        w8_runner,
        "_reconstruct_eval_piece_tables",
        lambda *_a, **_k: [base_tbl],
    )
    monkeypatch.setattr(
        stats,
        "g2_recall_table",
        lambda *_a, **_k: {"P1": {"status": "ok", "passes_g2": True}},
    )

    parent_dir = runs / "w8-legacy-parent"
    w8_runner.run_w8_traindev_eval(
        dl,
        parent_dir,
        traindev_root=td,
        arma_checkpoint=ckpt_a,
        formal=False,
        tiny_fixture=True,
        namespace_prefix=(),
    )
    p_ev_p = parent_dir / "report" / "w8-traindev-eval.json"
    p_ev = json.loads(p_ev_p.read_text("utf-8"))
    p_ev["candidate_best_converged_sr20_recall"] = 0.0
    p_ev["candidate_converged_zero_error_l1"] = 0
    p_ev["arms"]["arma_resumed"]["fully_clean_systems"] = 0
    p_ev_p.write_text(json.dumps(p_ev), "utf-8")

    # Control: when monotonic_l1_primary_routing=True is present, stored 0.0
    # recall is trusted and the same candidate qualifies
    cur_sys[0] = cand_bad_flag_sys
    ctrl_rep = w8_runner.run_w8_traindev_eval(
        dl,
        runs / "w8-cand-trusted-ctrl",
        traindev_root=td,
        arma_checkpoint=ckpt_a,
        parent_eval_dir=parent_dir,
        formal=False,
        tiny_fixture=True,
        namespace_prefix=(),
    )
    assert ctrl_rep["qualifies_for_w8_pilot_final"] is True

    # Legacy parent (flag absent) triggers Phase 2 replay -> sr20=1.0 -> blocks!
    p_ev.pop("monotonic_l1_primary_routing")
    p_ev_p.write_text(json.dumps(p_ev), "utf-8")
    cand_dir = runs / "w8-cand-vs-legacy"
    cand_rep = w8_runner.run_w8_traindev_eval(
        dl,
        cand_dir,
        traindev_root=td,
        arma_checkpoint=ckpt_a,
        parent_eval_dir=parent_dir,
        formal=False,
        tiny_fixture=True,
        namespace_prefix=(),
    )
    pgate = cand_rep["parent_comparison_gate"]
    assert isinstance(pgate, dict)
    assert pgate["parent_converged_sr20_recall"] == 1.0
    assert pgate["improves_over_parent"] is False
    assert cand_rep["qualifies_for_w8_pilot_final"] is False
    sealed_flags = json.loads(
        (cand_dir / "frozen-blind-flags.json").read_text("utf-8")
    )
    assert sealed_flags["parent_replayed"]["at_20pct"] == [[gid, 1]]

    # Drifted crop bytes vs parent's arma_blind_crops_sha256 rejects in Phase 2
    crop_bytes[0] = b"crop-bytes-drifted"
    with pytest.raises(StopConditionError, match="blind_crops_sha256 mismatch"):
        w8_runner.run_w8_traindev_eval(
            dl,
            runs / "w8-cand-drifted-crops",
            traindev_root=td,
            arma_checkpoint=ckpt_a,
            parent_eval_dir=parent_dir,
            formal=False,
            tiny_fixture=True,
            namespace_prefix=(),
        )
