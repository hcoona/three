"""Scenario and invariant tests for OMR-REQ-032 (W7 Route 1 and Issue #1986)."""

from __future__ import annotations

import copy
import hashlib
import json
import os
from functools import cache
from typing import TYPE_CHECKING, cast
from unittest.mock import patch

import pytest

from sheet_music_omr import (
    AssemblyStatus,
    FirstReading,
    parse_document,
    rebind_score_edition,
    to_musicxml_text,
    write_document,
)
from sheet_music_omr.edition import prune_segment_cut_tails
from sheet_music_omr.evaluation import copista, stats
from sheet_music_omr.evaluation.alignment import extract_training_system_slices
from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.harness.systems import SystemStart, split_score
from sheet_music_omr.training.decoding import (
    BeamCandidate,
    SystemPromptState,
    decode_piece_systems_blind,
)
from sheet_music_omr.training.w7_ledgers import (
    PRESERVED_W2_TOUCH_LOG_7LINE_SHA256,
    W6_SLICE_B_RUN_LEDGER_NAME,
    W7WriteBudget,
    active_worker_lease_lock,
    issue_authoritative_pilot_test_lease,
    reconcile_run_ledger,
    reserve_w7_traindev_run,
    settle_w7_traindev_run,
)
from sheet_music_omr.training.w7_runner import (
    FROZEN_W6_ARMA_OOF_CALIBRATORS,
    _verify_frozen_w6_oof_calibrators,
    combine_two_reader_blind_measures,
    rank_blind_draft_windowed,
    system_results_to_segmented_assembly,
)

if TYPE_CHECKING:
    from pathlib import Path

    from sheet_music_omr.model import AssembledScore


def _sys_doc(  # noqa: PLR0913
    *,
    page: int,
    system: int,
    carry_in_json: str,
    body: str,
    key: int = 0,
    meter: str = "2/4",
) -> str:
    return (
        f"format: text-score/2\n"
        f"key: {key}\n"
        f"time: {meter}\n"
        f"clefs: G2 F4\n"
        f"carry: octave\n"
        f"page: {page}\n"
        f"system: {system}\n"
        f"carry-in: {carry_in_json}\n"
        f"{body.strip()}\n"
    )


def test_revision_witness_rebinds_accidental_without_mutating_p0() -> None:
    """Resolving ?(1/4) updates sys 2 carry-in & pitch; P0 stays fixed."""
    c0 = (
        '{"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}'
    )
    sys1 = _sys_doc(
        page=1,
        system=1,
        carry_in_json=c0,
        body="""
m 1 to=1/4
1.1: ?(1/4)
2.1: C3/4[up]
""",
    )
    c1_orig = (
        '{"measure":1,"offset":"1/4","event_counts":{"1.1":1,"2.1":1},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}'
    )
    sys2 = _sys_doc(
        page=1,
        system=2,
        carry_in_json=c1_orig,
        body="""
m 1 from=1/4 right=final
1.1: ?(1/4)
2.1: C3/4[up]
""",
    )
    p0 = FirstReading.from_system_texts([sys1, sys2])
    unresolved = rebind_score_edition(p0)
    assert unresolved.status is AssemblyStatus.NEEDS_PERSON
    assert unresolved.musicxml_text is None

    # 5-tuple disambiguates two ?(1/4) markers in split measure 1 across
    # sys 0 (F#4) and sys 1 (F4 natural, which inherits F#4 unless natural!):
    edition = rebind_score_edition(
        p0,
        marker_resolutions={
            (0, 1, 1, 1, 0): "F#4/4[up]",
            (1, 1, 1, 1, 0): "F4/4[up]",
        },
    )
    assert edition.status is AssemblyStatus.SUCCESS
    assert edition.musicxml_text is not None
    # System 2's carry-in must now carry F#4 into the second half of bar 1,
    # making the second note sound F#4 (<alter>1</alter> x 2):
    assert edition.systems[1].carry_in.accidentals[0].alter == 1
    assert edition.musicxml_text.count("<alter>1</alter>") == 2  # noqa: PLR2004
    # P0 remains strictly immutable:
    assert "?(1/4)" in (p0.raw_texts[0] or "")
    assert p0.systems[1] is not None
    assert p0.systems[1].carry_in.accidentals == ()


def test_ending_witness_revalidates_distant_tie_in_across_systems() -> None:
    """Editing bar 1 before 1st ending revalidates bar 3 {tie-in} pitch."""
    whole_txt = """format: text-score/2
key: 0
time: 2/4
clefs: G2 F4
carry: octave

m 1
1.1: Bb4{tie@r1:start}/2[up]
2.1: C3/2[up]
m 2 right=repeat ending=1:single
1.1: Bb4{tie@r1:end}/2[up]
2.1: C3/2[up]
m 3 right=final ending=2:single
1.1: Bb4{tie-in}/2[up]
2.1: C3/2[up]
"""
    whole = parse_document(whole_txt)
    slices = [
        write_document(d)
        for d in split_score(
            whole,  # type: ignore[arg-type]
            (
                SystemStart(ordinal=0, page=1, system=1),
                SystemStart(ordinal=1, page=1, system=2),
                SystemStart(ordinal=2, page=1, system=3),
            ),
        )
    ]
    p0 = FirstReading.from_system_texts(slices)
    assert rebind_score_edition(p0).status is AssemblyStatus.SUCCESS

    # Edit bar 1 to B natural without updating bar 3's Bb4{tie-in} -> whole
    # revalidation catches the remote {tie-in} pitch mismatch even though every
    # barline carry-in/carry-out header link is valid!
    edited_sys0 = slices[0].replace("Bb4{tie@r1:start}", "B4{tie@r1:start}")
    broken = rebind_score_edition(p0, system_replacements={0: edited_sys0})
    assert broken.status is AssemblyStatus.FAILED
    assert broken.musicxml_text is None


def test_unresolved_abstention_blocks_complete_delivery_until_replaced() -> (
    None
):
    """Middle gap repair renumbers downstream self-header segment (#1986)."""
    c0 = (
        '{"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}'
    )
    s0 = _sys_doc(
        page=1,
        system=1,
        carry_in_json=c0,
        body="m 1\n1.1: C4/2[up]\n2.1: C3/2[up]",
    )
    c1 = (
        '{"measure":2,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}'
    )
    s1 = _sys_doc(
        page=1,
        system=2,
        carry_in_json=c1,
        body="m 2\n1.1: D4/2[up]\n2.1: G2/2[up]",
    )
    # System 2 was resumed post-gap with self-header bar number m 1:
    s2_resumed_m1 = _sys_doc(
        page=1,
        system=3,
        carry_in_json=c0,
        body="m 1 right=final\n1.1: E4/2[up]\n2.1: C3/2[up]",
    )
    p0 = FirstReading.from_system_texts(
        [s0, None, s2_resumed_m1],
        abstention_reasons=[None, "length_cap", None],
    )
    blocked = rebind_score_edition(p0)
    assert blocked.status is AssemblyStatus.NEEDS_PERSON
    assert blocked.unresolved_abstentions == (1,)
    assert blocked.musicxml_text is None

    repaired = rebind_score_edition(p0, system_replacements={1: s1})
    assert repaired.status is AssemblyStatus.SUCCESS
    assert repaired.musicxml_text is not None
    assert [b.number for s in repaired.systems for b in s.blocks] == [1, 2, 3]
    assert p0.systems[1] is None


def test_training_voices_slice_extraction_is_invariant_to_xml_voice_ids() -> (
    None
):
    """extract_training_system_slices orders up-stem=1, down-stem=2 (#2004)."""
    score_a = """format: text-score/2
key: 0
time: 2/4
clefs: G2 F4
carry: octave

m 1 right=final
1.1: A5/2[up]
1.2: F4/2[down]
2.1: D3/2[up]
"""
    score_b = """format: text-score/2
key: 0
time: 2/4
clefs: G2 F4
carry: octave

m 1 right=final
1.1: F4/2[down]
1.2: A5/2[up]
2.1: D3/2[up]
"""
    xml_a = to_musicxml_text(cast("AssembledScore", parse_document(score_a)))
    xml_b = to_musicxml_text(cast("AssembledScore", parse_document(score_b)))
    starts = (SystemStart(ordinal=0, page=1, system=1),)
    slices_a = extract_training_system_slices(xml_a, starts)
    slices_b = extract_training_system_slices(xml_b, starts)
    assert slices_a == slices_b
    assert "1.1: A5/2[up]" in slices_a[0]
    assert "1.2: F4/2[down]" in slices_a[0]


def test_segment_resumed_decoding_flags_post_gap_draft() -> None:
    """Resume blind decoding after a failure and catch post-gap diffs."""
    c0 = (
        '{"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}'
    )
    # System 0 has an open slur crossing into System 1 (which fails!):
    s0_open_slur = _sys_doc(
        page=1,
        system=1,
        carry_in_json=c0,
        body="m 1\n1.1: C4/2[up,rel=slur@r1:start]\n2.1: C3/2[up]",
    )
    coords = [(1, 1), (1, 2), (2, 1), (2, 2)]

    crop2_candidates_returned = 0

    def gen(
        idx: int, prompt: SystemPromptState, _carry: int
    ) -> list[BeamCandidate]:
        nonlocal crop2_candidates_returned
        if idx == 0:
            return [BeamCandidate(-1.0, [s0_open_slur])]
        if idx == 1:
            return [BeamCandidate(-5.0, (), length_capped=True)]
        if idx == 2:  # noqa: PLR2004
            # First barline-reset attempt gets max_candidates == 2; second
            # self-header attempt gets remaining max_candidates == 1 -> <= 3!
            if prompt.page_system_tuple == (2, 1):
                assert '"measure":6' in prompt.carry_in_text
                assert prompt.max_candidates == 2  # noqa: PLR2004
                crop2_candidates_returned += 2
                return [
                    BeamCandidate(-4.0, ["bad1"]),
                    BeamCandidate(-4.5, ["bad2"]),
                ]
            assert prompt.max_candidates == 1
            crop2_candidates_returned += 1
            s2_self = _sys_doc(
                page=1,
                system=1,
                carry_in_json=c0,
                body="m 1\n1.1: E4/2[up]\n2.1: C3/2[up]",
            )
            return [BeamCandidate(-0.5, [s2_self])]
        s3_self = _sys_doc(
            page=2,
            system=2,
            carry_in_json=(
                '{"measure":2,"offset":"0","event_counts":{},'
                '"accidental_scope":"octave","accidentals":[],"open":[]}'
            ),
            body="m 2 right=final\n1.1: G4/2[up]\n2.1: G2/2[up]",
        )
        return [BeamCandidate(-0.4, [s3_self])]

    legacy = decode_piece_systems_blind(coords, gen, resume_after_gap=False)
    assert [r.valid for r in legacy.systems] == [True, False, False, False]
    assert legacy.systems[2].abstention_reason == "upstream_carry_gap"

    crop2_candidates_returned = 0
    resumed = decode_piece_systems_blind(coords, gen, resume_after_gap=True)
    assert crop2_candidates_returned <= 3  # noqa: PLR2004
    assert [r.valid for r in resumed.systems] == [True, False, True, True]
    assert resumed.systems[1].abstention_reason == "length_cap"
    assert resumed.systems[2].preceded_by_gap is True
    assert resumed.systems[2].segment_id == 1
    assert resumed.systems[3].segment_id == 1

    asm, _, _ = system_results_to_segmented_assembly(coords, resumed.systems)
    assert asm.parse_valid is True
    assert asm.failed_crops == (1,)
    assert asm.pred_measure_crop_indices == (0, 2, 3)

    # Build a 5-measure draft where measure 5 (page 2, system 2) has F4 != G4:
    draft_txt = """format: text-score/2
key: 0
time: 2/4
clefs: G2 F4
carry: octave

m 1
1.1: C4/2[up]
2.1: C3/2[up]
m 2
1.1: D4/2[up]
2.1: C3/2[up]
m 3
1.1: D4/2[up]
2.1: C3/2[up]
m 4
1.1: E4/2[up]
2.1: C3/2[up]
m 5 right=final
1.1: F4/2[up]
2.1: G2/2[up]
"""
    draft_xml = to_musicxml_text(
        cast("AssembledScore", parse_document(draft_txt))
    )
    _, b_ms, aligned = rank_blind_draft_windowed(
        "gold-07", asm, blind_coords=coords, draft_xml=draft_xml
    )
    target_bar = 5
    assert target_bar in aligned
    flags = stats.rank_second_reader_flags(b_ms)
    # 20% of 5 measures = 1 measure -> must flag measure 5 where F4 != G4!
    assert ("gold-07", target_bar) in flags["at_20pct"]


def test_self_header_fallback_recovers_when_system_one_abstains() -> None:
    """When (1, 1) abstains, (1, 2) recovers via (1, 1) self-header restamp."""
    c0 = (
        '{"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}'
    )
    self_headed = _sys_doc(
        page=1,
        system=1,
        carry_in_json=c0,
        body="m 1 right=final\n1.1: E4/2[up]\n2.1: C3/2[up]",
    )
    coords = [(1, 1), (1, 2)]

    def gen(
        idx: int, prompt: SystemPromptState, _carry: int
    ) -> list[BeamCandidate]:
        if idx == 0:
            return [BeamCandidate(-8.0, ["not valid"])]
        assert prompt.page_system_tuple == (1, 1)
        return [BeamCandidate(-0.5, [self_headed])]

    res = decode_piece_systems_blind(coords, gen, resume_after_gap=True)
    assert [r.valid for r in res.systems] == [False, True]
    assert res.systems[1].document is not None
    assert (res.systems[1].document.page, res.systems[1].document.system) == (
        1,
        2,
    )

    # Also test multi-reader blind combination:
    exp_dis = 2
    p_ms = [stats.BlindDraftMeasure("gold-07", 1, 0, 0.0)]
    c_ms = [stats.BlindDraftMeasure("gold-07", 1, exp_dis, 0.4)]
    routed, union_m = combine_two_reader_blind_measures(
        p_ms,
        c_ms,
        primary_aligned={"gold-07": set()},
        complement_aligned={"gold-07": {1}},
    )
    assert routed[0].delta == exp_dis
    assert union_m[0].delta == exp_dis


def test_authoritative_touch_lease_and_crash_recovery(tmp_path: Path) -> None:
    """Verify HandoffWitness/AdmissionWitness recovery & W7 write budget."""
    dl = tmp_path / "downloads"
    runs = tmp_path / "runs"
    dl.mkdir()
    runs.mkdir()

    # Synthesize 6-line S0 prefix + line 7 W6-pilot-final:
    s0_lines = [
        json.dumps(
            {"line": i, "split": "TEST", "purpose": "S0-baseline"}
        ).encode()
        + b"\n"
        for i in range(1, 7)
    ]
    fake_s0_sha = hashlib.sha256(b"".join(s0_lines)).hexdigest()
    line7 = (
        json.dumps(
            {
                "run_id": "w6-slice-b-pilot-final-1",
                "split": "TEST",
                "purpose": "W6-pilot-final",
            }
        ).encode()
        + b"\n"
    )
    fake_7_sha = hashlib.sha256(b"".join([*s0_lines, line7])).hexdigest()
    (dl / "w2-touch-log.jsonl").write_bytes(b"".join([*s0_lines, line7]))
    (dl / W6_SLICE_B_RUN_LEDGER_NAME).write_bytes(
        json.dumps(
            {
                "event": "started",
                "status": "started",
                "reservation_id": "r0",
                "kind": "pilot_final_test",
                "purpose": "W6-pilot-final",
                "run_id": "w6-slice-b-pilot-final-1",
            }
        ).encode()
        + b"\n"
    )
    w7_rl = dl / "w7-pilot-test-ledger.jsonl"

    with (
        patch.object(copista, "PRESERVED_W2_S0_TOUCH_LOG_SHA256", fake_s0_sha),
        patch(
            "sheet_music_omr.training.w7_ledgers.PRESERVED_W2_TOUCH_LOG_7LINE_SHA256",
            fake_7_sha,
        ),
    ):
        # Immutable W6 ledger and directory targets fail before touch write:
        with pytest.raises(StopConditionError, match="immutable or reserved"):
            issue_authoritative_pilot_test_lease(
                dl,
                run_ledger_path=dl / W6_SLICE_B_RUN_LEDGER_NAME,
                run_id="w7-bad",
                git_commit="5f54267fd3d644e4635a008cfe2dba0b3fcdef42",
                code_tree_sha256="77a132a1121c6983dca60f453c57b3b9302101aa",
                reader_id="w7-reader",
                reader_sha256="a" * 64,
                weights_sha256="b" * 64,
                command=["python", "-m", "sheet_music_omr.training"],
                purpose="W7-pilot-test",
                preregistration_sha256="c" * 64,
            )
        bad_dir = dl / "not-a-file.jsonl"
        bad_dir.mkdir()
        with pytest.raises(
            StopConditionError, match="non-regular or hard-linked"
        ):
            issue_authoritative_pilot_test_lease(
                dl,
                run_ledger_path=bad_dir,
                run_id="w7-bad2",
                git_commit="5f54267fd3d644e4635a008cfe2dba0b3fcdef42",
                code_tree_sha256="77a132a1121c6983dca60f453c57b3b9302101aa",
                reader_id="w7-reader",
                reader_sha256="a" * 64,
                weights_sha256="b" * 64,
                command=["python", "-m", "sheet_music_omr.training"],
                purpose="W7-pilot-test",
                preregistration_sha256="c" * 64,
            )
        td_rl = dl / "w7-traindev-run-ledger.jsonl"
        td_rl.write_bytes(b"")
        alias_rl = dl / "w7-hardlink-alias.jsonl"
        os.link(td_rl, alias_rl)
        for bad_target, pat in (
            (td_rl, "immutable or reserved"),
            (alias_rl, "non-regular or hard-linked"),
        ):
            with pytest.raises(StopConditionError, match=pat):
                issue_authoritative_pilot_test_lease(
                    dl,
                    run_ledger_path=bad_target,
                    run_id="w7-bad3",
                    git_commit="5f54267fd3d644e4635a008cfe2dba0b3fcdef42",
                    code_tree_sha256="77a132a1121c6983dca60f453c57b3b9302101aa",
                    reader_id="w7-reader",
                    reader_sha256="a" * 64,
                    weights_sha256="b" * 64,
                    command=["python", "-m", "sheet_music_omr.training"],
                    purpose="W7-pilot-test",
                    preregistration_sha256="c" * 64,
                )
        alias_rl.unlink()
        assert td_rl.read_bytes() == b""
        assert (
            hashlib.sha256((dl / "w2-touch-log.jsonl").read_bytes()).hexdigest()
            == fake_7_sha
        )
        assert (
            reconcile_run_ledger(dl, run_ledger_path=td_rl)[
                "mirrored_reservations"
            ]
            == []
        )
        td_rl.unlink()

        # Simulate HandoffWitness crash right after w2-touch-log write:
        with pytest.raises(RuntimeError, match="mid-handoff crash"):
            issue_authoritative_pilot_test_lease(
                dl,
                run_ledger_path=w7_rl,
                run_id="w7-pilot-2",
                git_commit="5f54267fd3d644e4635a008cfe2dba0b3fcdef42",
                code_tree_sha256="77a132a1121c6983dca60f453c57b3b9302101aa",
                reader_id="w7-reader",
                reader_sha256="a" * 64,
                weights_sha256="b" * 64,
                command=["python", "-m", "sheet_music_omr.training"],
                purpose="W7-pilot-test",
                preregistration_sha256="c" * 64,
                simulate_crash_before_run_fence=True,
            )

        # Touch 2 is recorded in w2-touch-log.jsonl with lines 1..7 intact:
        exp_touches = 2
        t_raw = (dl / "w2-touch-log.jsonl").read_bytes()
        assert (
            hashlib.sha256(
                b"".join(t_raw.splitlines(keepends=True)[:7])
            ).hexdigest()
            == fake_7_sha
        )
        assert (
            copista.verify_w2_touch_log_bytes(
                t_raw, slice_b_run_ledger_path=dl / W6_SLICE_B_RUN_LEDGER_NAME
            )
            == exp_touches
        )
        assert not w7_rl.exists() or w7_rl.read_bytes() == b""

        # While unsettled fence exists in run ledger, Pilot.Issue must reject
        # BEFORE appending another touch to w2-touch-log.jsonl!
        unsettled_rl = dl / "w7-unsettled-test.jsonl"
        unsettled_rl.write_text(
            json.dumps(
                {
                    "event": "started",
                    "status": "started",
                    "reservation_id": "u1",
                    "purpose": "other",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        with pytest.raises(StopConditionError, match="unsettled run-ledger"):
            issue_authoritative_pilot_test_lease(
                dl,
                run_ledger_path=unsettled_rl,
                run_id="w7-pilot-3",
                git_commit="5f54267fd3d644e4635a008cfe2dba0b3fcdef42",
                code_tree_sha256="77a132a1121c6983dca60f453c57b3b9302101aa",
                reader_id="w7-reader",
                reader_sha256="a" * 64,
                weights_sha256="b" * 64,
                command=["python", "-m", "sheet_music_omr.training"],
                purpose="W8-pilot-test",
                preregistration_sha256="d" * 64,
            )

        # While live worker holds lock, Pilot.Recover must refuse:
        with (
            active_worker_lease_lock(dl),
            pytest.raises(StopConditionError, match="active worker"),
        ):
            reconcile_run_ledger(dl, run_ledger_path=w7_rl)

        # Reconciling an unrelated run ledger must NOT mirror w7_rl's lease!
        other_rec = reconcile_run_ledger(dl, run_ledger_path=unsettled_rl)
        assert other_rec["mirrored_reservations"] == []

        # Once worker stops, Pilot.Recover mirrors the lease and settles aborted
        # without refunding the consumed TEST touch!
        rec_out = reconcile_run_ledger(dl, run_ledger_path=w7_rl)
        assert len(rec_out["mirrored_reservations"]) == 1  # type: ignore[arg-type]
        assert len(rec_out["reconciled_aborted_reservations"]) == 1  # type: ignore[arg-type]
        assert (
            copista.verify_w2_touch_log_bytes(
                (dl / "w2-touch-log.jsonl").read_bytes(),
                slice_b_run_ledger_path=dl / W6_SLICE_B_RUN_LEDGER_NAME,
            )
            == exp_touches
        )


def test_w7_write_budget_and_calibrator_drift(tmp_path: Path) -> None:
    """Verify hard write budget, start accounting, and 1e-12 calibrator pin."""
    dl = tmp_path / "downloads"
    runs = tmp_path / "runs"
    dl.mkdir()
    runs.mkdir()
    budget = W7WriteBudget(allowance_bytes=16)
    budget.charge(10)
    with pytest.raises(StopConditionError, match="allowance exceeded"):
        budget.charge(7)
    res_id, wb, _ = reserve_w7_traindev_run(
        dl,
        run_id="w7-smoke-1",
        git_commit="abc",
        clean_tree=False,
        command="run-w7-traindev:both",
        tiny_fixture=True,
        runs_parent=runs,
    )
    settle_w7_traindev_run(
        dl,
        res_id,
        status="completed",
        actual_pages=2,
        write_budget=wb,
        runs_parent=runs,
    )
    exp_lines = 2
    assert (
        len(
            (dl / "w7-traindev-run-ledger.jsonl")
            .read_text("utf-8")
            .splitlines()
        )
        == exp_lines
    )
    # Verify absolute 1e-12 calibrator drift rejection (rel_tol=0.0):
    drifted = {
        **FROZEN_W6_ARMA_OOF_CALIBRATORS,
        0: FROZEN_W6_ARMA_OOF_CALIBRATORS[0].__class__(
            "platt",
            "fit",
            FROZEN_W6_ARMA_OOF_CALIBRATORS[0].error_instances,
            FROZEN_W6_ARMA_OOF_CALIBRATORS[0].fit_instances,
            (FROZEN_W6_ARMA_OOF_CALIBRATORS[0].slope or 0.0) + 2e-12,
            FROZEN_W6_ARMA_OOF_CALIBRATORS[0].intercept,
        ),
    }
    with (
        patch(
            "sheet_music_omr.training.w7_runner._load_verified_w6_oof_calibrators",
            return_value=drifted,
        ),
        pytest.raises(StopConditionError, match="calibrator drift"),
    ):
        _verify_frozen_w6_oof_calibrators(runs)
    _ = PRESERVED_W2_TOUCH_LOG_7LINE_SHA256


def test_copilot_review_regressions_key_reset_tremolo_and_hairpin() -> None:
    """Verify explicit key=0 reset, tremolo cut-tail, and hairpin compaction."""
    c0 = (
        '{"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}'
    )
    c1 = (
        '{"measure":3,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}'
    )
    s0_orig = _sys_doc(
        page=1,
        system=1,
        carry_in_json=c0,
        body=(
            "m 1\n1.1: C4/2[up]\n2.1: C3/2[up]\n"
            "m 2\n1.1: D4/2[up]\n2.1: G2/2[up]"
        ),
    )
    # System 1 has explicit key=0 reset AND a review marker on m 3:
    s1_reset = _sys_doc(
        page=1,
        system=2,
        carry_in_json=c1,
        body="m 3 key=0 right=final\n1.1: ?(1/2)\n2.1: C3/2[up]",
    )
    p0 = FirstReading.from_system_texts([s0_orig, s1_reset])
    s0_key1 = _sys_doc(
        page=1,
        system=1,
        carry_in_json=c0,
        body=(
            "m 1\n1.1: C4/2[up]\n2.1: C3/2[up]\n"
            "m 2 key=1\n1.1: G4/2[up]\n2.1: G2/2[up]"
        ),
    )
    rebound = rebind_score_edition(
        p0,
        system_replacements={0: s0_key1},
        marker_resolutions={(1, 3, 1, 1, 0): "F4/2[up]"},
    )
    assert rebound.status is AssemblyStatus.SUCCESS
    assert rebound.musicxml_text is not None
    # Explicit key=0 in m 3 must survive rebinding when incoming key becomes 1:
    assert "<alter>1</alter>" not in rebound.musicxml_text

    # Open slur @r1 + closed hairpin @r2 + open two-start tremolo @r3 on cut
    # tail must prune @r1/@r3 (preserving sounding duration D4/2 -> D4/4) and
    # compact both HairpinStart and HairpinEnd from @r2 -> @r1:
    cut_doc = parse_document(
        _sys_doc(
            page=1,
            system=1,
            carry_in_json=c0,
            body=(
                "m 1\n"
                "1.1: C4/4[up,rel=slur@r1:start] "
                "<cresc(>[rel=hairpin@r2:start:cresc] "
                "D4/2[up,rel=tremolo@r3:two-start:2] "
                "<hairpin)>[rel=hairpin@r2:end]\n"
                "2.1: C3/2[up]"
            ),
        )
    )
    pruned = prune_segment_cut_tails([cut_doc])  # type: ignore[list-item]
    assert len(pruned) == 1
    pruned_txt = write_document(pruned[0])
    assert "two-start" not in pruned_txt
    assert "D4/4[up]" in pruned_txt
    assert "rel=hairpin@r1:start:cresc" in pruned_txt
    assert "rel=hairpin@r1:end" in pruned_txt


def test_worker_heartbeat_per_system_emits_each_crop_unit(
    tmp_path: Path,
) -> None:
    """Verify per-system heartbeats emit 1 unit per crop and 1 for 0-crop."""
    from types import SimpleNamespace  # noqa: PLC0415

    from PIL import Image  # noqa: PLC0415

    from sheet_music_omr.training import slice_b_worker  # noqa: PLC0415

    c1 = tmp_path / "c1.png"
    c2 = tmp_path / "c2.png"
    Image.new("RGB", (64, 32), (255, 255, 255)).save(c1)
    Image.new("RGB", (64, 32), (255, 255, 255)).save(c2)
    out_j = tmp_path / "out.json"
    fake_torch = SimpleNamespace(
        cuda=SimpleNamespace(
            is_available=lambda: False, empty_cache=lambda: None
        )
    )
    r_fd, w_fd = os.pipe()
    os.set_blocking(r_fd, False)
    seen_before_crop2: list[bytes] = []
    seen_before_replace: list[bytes] = []
    calls = 0

    def _fake_gen(*_args: object, **_kwargs: object) -> list[BeamCandidate]:
        nonlocal calls
        calls += 1
        if calls == 2:  # noqa: PLR2004
            seen_before_crop2.append(os.read(r_fd, 64))
        return [BeamCandidate(-1.0, ["invalid"])]

    path_cls = type(tmp_path)
    orig_replace = path_cls.replace

    def _spy_replace(self_p: Path, target_p: Path) -> Path:
        if target_p == out_j:
            seen_before_replace.append(os.read(r_fd, 64))
        return orig_replace(self_p, target_p)

    try:
        with (
            patch.object(
                slice_b_worker, "import_module", return_value=fake_torch
            ),
            patch.object(
                slice_b_worker,
                "_load_arm_a_for_worker",
                return_value=(object(), object(), "qwen3_5"),
            ),
            patch.object(
                slice_b_worker,
                "_generate_arm_a_beams",
                side_effect=_fake_gen,
            ),
            patch.object(path_cls, "replace", _spy_replace),
        ):
            slice_b_worker._run_infer_recognizer(  # noqa: SLF001
                {
                    "arm": "arm-a",
                    "arm_a_family": "qwen3_5",
                    "tiny_fixture": True,
                    "resume_after_gap": True,
                    "heartbeat_per_system": True,
                    "pieces": [
                        {
                            "gold_id": "gold-07",
                            "expected_pages": [1],
                            "crops": [
                                {
                                    "page_index": 1,
                                    "page_system_index": 1,
                                    "crop_path": str(c1),
                                },
                                {
                                    "page_index": 1,
                                    "page_system_index": 2,
                                    "crop_path": str(c2),
                                },
                            ],
                        },
                        {
                            "gold_id": "gold-08",
                            "expected_pages": [1],
                            "crops": [],
                        },
                    ],
                    "output_json": str(out_j),
                },
                w_fd,
            )
    finally:
        os.close(w_fd)
    try:
        rem = os.read(r_fd, 256).decode("ascii")
    finally:
        os.close(r_fd)
    assert seen_before_crop2 == [b"0\n"]
    assert seen_before_replace == [b"1\n"]
    assert rem == "2\n"


def test_supervised_worker_exit_timeout_grace_and_reap(tmp_path: Path) -> None:
    """Verify post-heartbeat exit_timeout allows grace and reaps on expiry."""
    import sys  # noqa: PLC0415

    from sheet_music_omr.training.copista_per_system import (  # noqa: PLC0415
        run_supervised_worker,
    )

    pid_file = tmp_path / "child.pid"
    script = (
        "import os, sys, time\n"
        "open(sys.argv[1], 'w').write(str(os.getpid()))\n"
        "sys.stdout.write('0\\n')\n"
        "sys.stdout.flush()\n"
        "time.sleep(float(sys.argv[2]))\n"
    )
    s_ok = tmp_path / "s_ok"
    s_ok.mkdir()
    ok = run_supervised_worker(
        [sys.executable, "-c", script, str(pid_file), "0.2"],
        scratch=s_ok,
        page_count=1,
        page_timeout=2.0,
        exit_timeout=2.0,
        namespace_prefix=(),
    )
    assert ok.returncode == 0
    assert ok.completed_pages == 1

    s_exp = tmp_path / "s_exp"
    s_exp.mkdir()
    exp = run_supervised_worker(
        [sys.executable, "-c", script, str(pid_file), "10.0"],
        scratch=s_exp,
        page_count=1,
        page_timeout=2.0,
        exit_timeout=0.15,
        namespace_prefix=(),
    )
    assert exp.returncode == 124  # noqa: PLR2004
    assert exp.completed_pages == 1
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_file.read_text(encoding="utf-8")), 0)


def test_run_w7_traindev_eval_end_to_end_omitted_manifest_split(
    tmp_path: Path,
) -> None:
    """Verify full run_w7_traindev_eval succeeds when manifest omits split."""
    from PIL import Image  # noqa: PLC0415

    from sheet_music_omr.training import w7_runner  # noqa: PLC0415
    from sheet_music_omr.training.asset_locks import (  # noqa: PLC0415
        TRAINDEV_GOLD_IDS,
        TRAINDEV_PAGE_COUNTS,
    )
    from sheet_music_omr.training.ledgers import (  # noqa: PLC0415
        VerifiedTrainDevRoot,
        _discover_traindev_relpaths,
    )

    dl = tmp_path / "downloads"
    runs = tmp_path / "runs"
    td = tmp_path / "traindev"
    (td / "pages").mkdir(parents=True)
    dl.mkdir()
    runs.mkdir()

    xml = to_musicxml_text(
        cast(
            "AssembledScore",
            parse_document(
                "format: text-score/2\nkey: 0\ntime: 2/4\nclefs: G2 F4\n"
                "carry: octave\n\nm 1 right=final\n1.1: C4/2[up]\n"
                "2.1: C3/2[up]\n"
            ),
        )
    )
    pieces = []
    for gid in sorted(TRAINDEV_GOLD_IDS):
        gdir = td / "gold" / gid
        gdir.mkdir(parents=True)
        (gdir / "draft.musicxml").write_text(xml, encoding="utf-8")
        (gdir / "accepted.musicxml").write_text(xml, encoding="utf-8")
        for pg in range(1, TRAINDEV_PAGE_COUNTS[gid] + 1):
            Image.new("L", (64, 64), 255).save(
                td / "pages" / f"{gid}-p{pg:02d}.png"
            )
        # Intentionally omit "split" and "book_cohort" like real manifest!
        pieces.append(
            {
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
        )
    (td / "traindev-manifest.json").write_text(
        json.dumps({"pieces": pieces}), encoding="utf-8"
    )
    rels = _discover_traindev_relpaths(td)
    digests = {
        rel: hashlib.sha256((td / rel).read_bytes()).hexdigest()
        for rel in ["traindev-manifest.json", *sorted(rels)]
    }

    def _fake_worker(
        _py: Path, job_cfg: dict[str, object], **_kw: object
    ) -> None:
        out_p = tmp_path / "dummy"  # unused placeholder
        _ = out_p
        target = type(tmp_path)(str(job_cfg["output_json"]))
        target.write_text(
            json.dumps(
                {
                    "arm": job_cfg["arm"],
                    "pieces": {
                        g: {"systems": []} for g in sorted(TRAINDEV_GOLD_IDS)
                    },
                }
            ),
            encoding="utf-8",
        )

    # Every synthetic piece uses the same XML. Reuse only identical scoring
    # inputs, and keep blind draft scoring separate from reference scoring.
    real_score = w7_runner.score_prediction
    real_rank = w7_runner.rank_blind_draft_windowed

    def make_scorer():
        results = []

        def score(*args, **kwargs):
            for saved_args, saved_kwargs, result in results:
                if args == saved_args and kwargs == saved_kwargs:
                    return copy.deepcopy(result)
            result = real_score(*args, **kwargs)
            results.append((copy.deepcopy(args), copy.deepcopy(kwargs), result))
            return copy.deepcopy(result)

        return score

    blind_score = make_scorer()

    def rank_blind(*args, **kwargs):
        with patch.object(w7_runner, "score_prediction", blind_score):
            return real_rank(*args, **kwargs)

    with (
        patch.object(w7_runner, "score_prediction", make_scorer()),
        patch.object(w7_runner, "rank_blind_draft_windowed", rank_blind),
        patch.object(
            w7_runner,
            "_inspect_draft_xml_text",
            cache(w7_runner._inspect_draft_xml_text),  # noqa: SLF001
        ),
        patch.object(w7_runner, "_run_w7_worker_budgeted", _fake_worker),
        patch.object(
            w7_runner,
            "open_verified_traindev_root",
            return_value=VerifiedTrainDevRoot(td, digests),
        ),
    ):
        rep = w7_runner.run_w7_traindev_eval(
            dl,
            runs / "w7-e2e-1",
            traindev_root=td,
            arma_checkpoint=tmp_path / "ca",
            armb_checkpoint=tmp_path / "cb",
            mode="both",
            formal=False,
            tiny_fixture=True,
            python_override=tmp_path / "py",
            namespace_prefix=(),
        )
    assert rep["schema"] == "omr-w7-traindev-eval-v1"
    assert (runs / "w7-e2e-1" / "report" / "w7-traindev-eval.json").is_file()
    assert (runs / "w7-e2e-1" / "logs" / "discrepancy-log.jsonl").is_file()
    assert (runs / "w7-e2e-1" / "logs" / "w7-sidecar.jsonl").is_file()
    assert (
        runs / "w7-e2e-1" / "logs" / "raw-system-predictions.json"
    ).is_file()
