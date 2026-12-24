"""Exercise W8-compatible candidate scoring with invented two-staff music."""

from __future__ import annotations

import json
from collections import deque
from dataclasses import replace
from hashlib import sha256

import pytest
from music21 import converter

from sheet_music_omr import parse_document, to_musicxml_text
from sheet_music_omr.evaluation import stats
from sheet_music_omr.evaluation.review_opportunity import (
    RevealedDraft,
    compare_review_flags,
)
from sheet_music_omr.model import AssembledScore
from sheet_music_omr.training.decoding import (
    TRAINDEV_FOLDS_4,
    BeamCandidate,
    Calibrator,
    decode_piece_systems_blind,
)
from sheet_music_omr.training.w9_scoring import (
    BlindPiece,
    Reference,
    freeze_w8_compatible,
    score_frozen_candidate,
)

_HEADER = (
    "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
)
_LENGTHS = ((6, 1, 1, 1, 1), (6, 2, 1, 1, 1), (6, 3, 3), (6, 3, 4))
_MAIN = tuple(f.piece_ids[0] for f in TRAINDEV_FOLDS_4)
_A = "arma_resumed"
_B = "armb_resumed"
_ROUTED = "multi_routed_arma_then_armb"
_UNION = "multi_union_max_risk"
_BOX = (15.5, 22.0, 920.0, 235.25)
_CAL = {f: Calibrator("platt", "fit", 12, 20, 1.0, -f / 5) for f in range(4)}


@pytest.fixture(scope="module", autouse=True)
def _fresh_converter_registries():
    """Start like a fresh scoring worker; restore the outer test process."""
    # Each converter21 registration appends three entries to both music21
    # queues. Inheriting the entire suite's history makes lookup quadratic.
    # Leave real registration, parsing, alignment and scoring untouched.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(converter, "_registeredSubConverters", deque())
        patch.setattr(converter, "_deregisteredSubConverters", deque())
        yield


def _bars(n, changes):
    bars = []
    for i in range(1, n + 1):
        k = changes.get(i, 0)
        treble = ("F5", "A5", "B4")[:k] + ("C5", "E5", "D5", "G5")[k:]
        notes = " ".join(f"{p}/4" for p in treble)
        bass = "CDEFGA"[i - 1]
        bars.append(f"m {i}\n1.1: {notes}\n2.1: {bass}3/1\n")
    return "".join(bars)


def _xml(n, changes):
    doc = parse_document(_HEADER + _bars(n, changes))
    assert isinstance(doc, AssembledScore)
    return to_musicxml_text(doc)


def _row(n, changes):
    system = (
        _HEADER + "page: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        + _bars(n, changes)
    )
    item = decode_piece_systems_blind(
        [(1, 1)],
        lambda _i, _p, _c: [BeamCandidate(-1.0, (system,))],
        resume_after_gap=True,
    ).systems[0]
    assert item.valid
    return _export(item)


def _export(item):
    return {
        "valid": item.valid,
        "text": item.text,
        "raw_logprob": item.raw_logprob,
        "abstention_reason": item.abstention_reason,
        "needs_person": item.needs_person,
        "salvaged": item.salvaged,
        "carry_out_text": item.carry_out_text,
        "segment_id": item.segment_id,
        "preceded_by_gap": item.preceded_by_gap,
    }


def _sizes():
    return {
        g: n
        for f, counts in zip(TRAINDEV_FOLDS_4, _LENGTHS, strict=True)
        for g, n in zip(f.piece_ids, counts, strict=True)
    }


def _inputs():
    records = {_A: {}, _B: {}}
    pieces = []
    for g, n in _sizes().items():
        records[_A][g] = [_row(n, {2: 1, 3: 2} if g in _MAIN else {})]
        records[_B][g] = [_row(n, {2: 1, 4: 3} if g in _MAIN else {})]
        pieces.append(BlindPiece(g, _xml(n, {}), ((1, (_BOX,)),)))
    raw = (json.dumps(records, sort_keys=True, indent=2) + "\n").encode()
    return {
        "raw": raw,
        "expected_sha256": sha256(raw).hexdigest(),
        "pieces": pieces,
        "primary_by_excluded_fold": _CAL,
    }


def _answer(gid):
    n = _sizes()[gid]
    changes = {2: 1, 3: 1} if gid in _MAIN else {}
    if gid == _MAIN[0]:
        changes[4] = 1
    meta = {
        "gold_id": gid,
        "book_cohort": "invented",
        "measure_count": n,
        "converged_aspects": list(stats.ASPECT_NAMES),
        "systems": [
            {
                "page_index": 1,
                "ordinal_range": [1, n],
                "facsimile_box_px": _BOX,
            }
        ],
    }
    return Reference(meta, _xml(n, changes))


@pytest.fixture(scope="module")
def reading():
    """An observation formed without a reference or expected flags."""
    return freeze_w8_compatible(**_inputs())


def _flags(raw, policy):
    return {
        budget: {(gid, i) for gid, i in pairs}
        for budget, pairs in json.loads(raw)[policy].items()
    }


def test_flag_addresses_are_not_pooled_or_substituted(reading):
    """Each fold spends 1 and 2 slots, even with 46 total draft bars."""
    seal = reading.commitment()
    assert seal.flags.endswith(b"\n")
    assert set(json.loads(seal.flags)) == {_A, _B, _ROUTED, _UNION}
    for policy, first, second in (
        (_A, 3, 2),
        (_B, 4, 2),
        (_ROUTED, 2, 3),
        (_UNION, 4, 3),
    ):
        assert _flags(seal.flags, policy) == {
            "at_10pct": {(g, first) for g in _MAIN},
            "at_20pct": {(g, i) for g in _MAIN for i in (first, second)},
        }
    for item in reading.readings:
        assert item.primary.calibrator == _CAL[item.fold]
        if item.piece.gold_id in _MAIN:
            assert [r.delta for r in item.routed] == [0, 2, 2, 0, 0, 0]
            assert [r.delta for r in item.union] == [0, 1, 2, 3, 0, 0]


def test_each_reader_is_scored_separately_from_flagging(reading):
    """Catching a wrong draft bar is not the same as transcribing it."""
    seal = reading.commitment()
    scores = score_frozen_candidate(reading, expected=seal, reveal=_answer)
    assert scores.keys() == _sizes().keys()
    a = [s.primary.converged for s in scores.values()]
    b = [s.complement.all_measures for s in scores.values()]
    assert stats.overall_rate(a)[1:] == (5, 46)
    assert stats.overall_rate(b)[1:] == (8, 46)
    drafts = {
        g: RevealedDraft(_sizes()[g], s.draft.score, s.draft.converged)
        for g, s in scores.items()
    }
    change = compare_review_flags(
        fold_by_piece={r.piece.gold_id: r.fold for r in reading.readings},
        drafts=drafts,
        baseline=_flags(seal.flags, _ROUTED),
        candidate=_flags(seal.flags, _UNION),
    )
    ten = change["at_10pct"].overall
    twenty = change["at_20pct"].overall
    assert (ten.targets, ten.baseline_caught, ten.candidate_caught) == (9, 4, 1)
    counts = (twenty.targets, twenty.baseline_caught, twenty.candidate_caught)
    assert counts == (9, 8, 5)
    assert twenty.gained == {(_MAIN[0], 4)}
    assert twenty.displaced == {(g, 2) for g in _MAIN}
    assert twenty.retained == {(g, 3) for g in _MAIN}


_LOWER = (16.0, 340.0, 917.0, 570.0)


def _recovery_rows():
    texts = []
    for page, system, start, end in ((1, 1, 1, 3), (1, 2, 4, 4), (2, 1, 5, 5)):
        body = _bars(end, {})
        texts.append(
            _HEADER + f"page: {page}\nsystem: {system}\n"
            f'carry-in: {{"measure":{start},"offset":"0","event_counts":{{}},'
            '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
            + body[body.index(f"m {start}\n") :]
        )
    a = [
        texts[0].replace("G5/4\n2.1: D3", "\n2.1: D3"),
        "invalid",
        texts[2],
    ]
    result = {}
    for arm, choices in ((_A, a), (_B, texts)):
        selected = decode_piece_systems_blind(
            [(1, 1), (1, 2), (2, 1)],
            lambda i, _p, _c, data=choices: [BeamCandidate(-1.0, (data[i],))],
            resume_after_gap=True,
            salvage_measures=arm == _A,
        )
        result[arm] = [_export(r) for r in selected.systems]
    return result


def _with_gap():
    inputs = _inputs()
    records = json.loads(inputs["raw"])
    for arm, rows in _recovery_rows().items():
        records[arm][_MAIN[0]] = rows
    raw = (json.dumps(records, sort_keys=True, indent=2) + "\n").encode()
    pages = ((1, (_BOX, _LOWER)), (2, (_BOX,)), (3, ()))
    inputs["pieces"][0] = replace(inputs["pieces"][0], pages=pages)
    inputs.update(raw=raw, expected_sha256=sha256(raw).hexdigest())
    return inputs


def _with_mask(gid):
    ref = _answer(gid)
    if gid != _MAIN[0]:
        return ref
    meta = dict(ref.metadata)
    del meta["book_cohort"]
    meta["systems"] = [
        {"page_index": p, "ordinal_range": [a, b], "facsimile_box_px": box}
        for p, a, b, box in (
            (1, 1, 3, _BOX),
            (1, 4, 4, _LOWER),
            (2, 5, 5, _BOX),
            (3, 6, 6, _BOX),
        )
    ]
    meta["open_reading_masks"] = [
        {"measure_ordinal": 2, "categories": ["pitch"]},
        {"measure_ordinal": 6, "categories": list(stats.LAYER1_CATEGORIES)},
    ]
    return Reference(meta, _xml(6, {}))


@pytest.fixture(scope="module")
def recovered():
    """A marker at bar two, a failed crop, a restart and an undetected page."""
    return freeze_w8_compatible(**_with_gap())


def test_recovered_hole_cannot_disappear_in_a_json_round_trip(recovered):
    """String keys would silently bypass integer review slot lookups."""
    first, *tail = recovered.readings
    old = first.primary.assembly
    assert old.review_slots_by_crop == {0: (2,)}
    altered = replace(
        old, review_slots_by_crop=json.loads(json.dumps({0: [2]}))
    )
    other = replace(first, primary=replace(first.primary, assembly=altered))
    candidate = replace(recovered, readings=(other, *tail))
    with pytest.raises(ValueError, match=r"assembly|before Reveal"):
        score_frozen_candidate(
            candidate,
            expected=recovered.commitment(),
            reveal=lambda _: pytest.fail("premature Reveal"),
        )


def test_omissions_keep_forced_errors_masks_and_the_original_support(recovered):
    """Only the primary reader has a review marker and an abstention."""
    original = _with_mask(_MAIN[0])
    scores = score_frozen_candidate(
        recovered,
        expected=recovered.commitment(),
        reveal=lambda g: original if g == _MAIN[0] else _answer(g),
    )
    assert "split" not in original.metadata
    assert "book_cohort" not in original.metadata
    piece = scores[_MAIN[0]]
    assert piece.primary.converged.book_cohort == "book1"
    assert piece.primary.allowed == {1: {1}, 2: {3}, 3: {5}}
    assert piece.primary.forbidden == {2, 4, 6}
    assert piece.complement.forbidden == {6}
    assert [r.aligned_cand_ordinal for r in piece.primary.score.measures] == [
        1,
        None,
        2,
        None,
        3,
        None,
    ]
    primary = piece.primary.all_measures
    for i in (2, 4, 6):
        assert primary.layer1_errors[i - 1] == set(stats.LAYER1_CATEGORIES)
    assert primary.masked_categories[1] == {"pitch"}
    assert stats.overall_rate([primary])[1:] == (2, 5)
    assert stats.overall_rate([piece.complement.all_measures])[1:] == (0, 5)


def test_same_count_wrong_address_cannot_open_reference(reading):
    """An otherwise intact seal with an altered draft address must stop."""
    seal = reading.commitment()
    flags = json.loads(seal.flags)
    flags[_ROUTED]["at_20pct"][0][1] = 1
    text = json.dumps(flags, sort_keys=True, separators=(",", ":"))
    changed = (text + "\n").encode()
    with pytest.raises(ValueError, match="before Reveal"):
        score_frozen_candidate(
            reading,
            expected=replace(seal, flags=changed),
            reveal=lambda _: pytest.fail("premature Reveal"),
        )


def test_nested_input_drift_stops_even_when_addresses_match(reading):
    """Keep the original seal separate from mutable inner maps."""
    first, *tail = reading.readings
    changed = replace(first.primary.assembly, crop_total_bars={0: 99})
    other = replace(first, primary=replace(first.primary, assembly=changed))
    candidate = replace(reading, readings=(other, *tail))
    assert candidate.commitment().flags == reading.commitment().flags
    with pytest.raises(ValueError, match="before Reveal"):
        score_frozen_candidate(
            candidate,
            expected=reading.commitment(),
            reveal=lambda _: pytest.fail("premature Reveal"),
        )


def test_incomplete_blind_input_never_becomes_a_smaller_comparison():
    """Missing pieces or coefficients cannot silently reduce support."""
    inputs = _inputs()
    with pytest.raises(ValueError, match="excluded-fold"):
        freeze_w8_compatible(
            **{**inputs, "primary_by_excluded_fold": {0: _CAL[0]}}
        )
    with pytest.raises(ValueError, match="roster"):
        freeze_w8_compatible(**{**inputs, "pieces": inputs["pieces"][1:]})
