"""Scenario and contract tests for W8 flywheel, token caps, GRPO and ledgers."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

import pytest

from sheet_music_omr.evaluation import copista, stats
from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.training import asset_locks, w7_ledgers, w8_ledgers
from sheet_music_omr.training import ledgers as base_ledgers
from sheet_music_omr.training.decoding import (
    MAX_MEASURE_TOKENS,
    BeamCandidate,
    decode_piece_systems_blind,
)
from sheet_music_omr.training.models import TextScore2DomainTokenizer
from sheet_music_omr.training.w7_ledgers import (
    issue_authoritative_pilot_test_lease,
    reconcile_run_ledger,
)
from sheet_music_omr.training.w8_ledgers import (
    W8_RUN_LEDGER_NAME,
    reserve_w8_run,
    settle_w8_run,
    verify_all_ten_w1_to_w7_ledgers,
)
from sheet_music_omr.training.w8_runner import (
    _load_provenance_checked_calibrator_table,
    _rank_flags_per_fold_disjoint,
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
    from collections.abc import Sequence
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
