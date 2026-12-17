"""W9 post-Reveal checks on self-authored piano bars and blind orders."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from sheet_music_omr import parse_document, to_musicxml_text
from sheet_music_omr.evaluation.cli import (
    _evaluate_second_reader_recall,
    _piece_table_from_score,
)
from sheet_music_omr.evaluation.review_opportunity import (
    RevealedDraft,
    compare_review_flags,
)
from sheet_music_omr.evaluation.scorer import score_prediction
from sheet_music_omr.evaluation.stats import LAYER1_CATEGORIES
from sheet_music_omr.model import AssembledScore

if TYPE_CHECKING:
    from sheet_music_omr.evaluation.review_opportunity import Address

_FOLDS = {"gap": 0, "extra": 1, "also": 1, "notes": 2, "short": 3}
_BEFORE = {
    "at_10pct": {("gap", 2), ("extra", 2), ("notes", 4)},
    "at_20pct": {
        ("gap", 2),
        ("gap", 3),
        ("extra", 2),
        ("extra", 1),
        ("notes", 4),
        ("notes", 5),
    },
}
_AFTER = {
    "at_10pct": {("gap", 1), ("extra", 5), ("notes", 6)},
    "at_20pct": {
        ("gap", 1),
        ("gap", 10),
        ("extra", 5),
        ("extra", 2),
        ("notes", 6),
        ("notes", 4),
    },
}


def _xml(notes: str) -> str:
    blocks = "".join(
        f"m {n}\n1.1: {note}4/1\n2.1: G2/1\n" for n, note in enumerate(notes, 1)
    )
    score = parse_document(
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        + blocks
    )
    assert isinstance(score, AssembledScore)
    return to_musicxml_text(score)


def _draft(gid: str, draft: str, reference: str) -> RevealedDraft:
    score = score_prediction(_xml(draft), _xml(reference))
    meta = {
        "gold_id": gid,
        "book_cohort": "example",
        "measure_count": len(reference),
    }
    return RevealedDraft(
        len(draft), score, _piece_table_from_score(meta, score)
    )


@pytest.fixture(scope="module")
def drafts() -> dict[str, RevealedDraft]:
    """Reveal the same initial drafts to both policies, only once."""
    return {
        "gap": _draft("gap", "EFGABCDEFA", "CDEFGABCDEFA"),
        "extra": _draft("extra", "CDEFGABCDE", "CEFABCDE"),
        "notes": _draft("notes", "CDEFBCAGAB", "CDEADBGAAB"),
        "short": _draft("short", "CDE", "CFE"),
        "also": _draft("also", "CDE", "CFE"),
    }


def _compare(drafts: dict[str, RevealedDraft]):
    return compare_review_flags(
        fold_by_piece=_FOLDS, drafts=drafts, baseline=_BEFORE, candidate=_AFTER
    )


def test_gains_and_losses_are_reference_measures(drafts) -> None:
    """One flag reaches three errors; two flags can reach just one."""
    change = _compare(drafts)["at_20pct"]
    gap, extra, notes, short = change.by_fold
    assert gap.gained == {("gap", 1), ("gap", 2), ("gap", 3)}
    assert (gap.flags, gap.attainable) == (2, 3)
    assert extra.baseline_caught == 1  # D1 and D2 both reach G1
    assert extra.retained == {("extra", 1)}
    assert extra.gained == {("extra", 3)}  # D5 is an extra, not G5
    assert notes.gained == {("notes", 6)}
    assert notes.displaced == {("notes", 5)}
    assert short.flags == 0
    assert short.attainable_recall == 0.0
    total = change.overall
    assert (total.draft_measures, total.supported_measures) == (36, 36)
    assert (total.flags, total.targets, total.attainable) == (6, 12, 7)
    assert total.attainable_recall == 7 / 12
    assert total.retained == {("extra", 1), ("notes", 4)}
    assert total.gained == {
        ("gap", 1),
        ("gap", 2),
        ("gap", 3),
        ("extra", 3),
        ("notes", 6),
    }
    assert total.displaced == {("notes", 5)}
    assert total.missed_by_both == {
        ("short", 2),
        ("also", 2),
        ("notes", 7),
        ("notes", 8),
    }


def test_both_budgets_match_w2_recall(drafts) -> None:
    """Cross-check on exactly the same D-to-G scores, masks and flags."""
    changes = _compare(drafts)
    ten = changes["at_10pct"].overall
    assert (ten.flags, ten.targets, ten.attainable) == (3, 12, 5)
    assert (ten.baseline_caught, ten.candidate_caught) == (2, 5)
    twenty = changes["at_20pct"].overall
    assert (twenty.baseline_caught, twenty.candidate_caught) == (3, 7)
    tables = [d.table for d in drafts.values()]
    for flags, expected in ((_BEFORE, (2, 3)), (_AFTER, (5, 7))):
        # W2 needs a second table for correlation, not for draft catches.
        report = _evaluate_second_reader_recall(
            gids=list(drafts),
            d_list=tables,
            c_list=tables,
            draft_scores={k: d.score for k, d in drafts.items()},
            indep_draft_counts={k: d.draft_count for k, d in drafts.items()},
            flags=flags,
            survivor_anchors=set(),
            survivor_spans=set(),
        )
        assert report["draft_l1_error_measures"] == ten.targets
        budgets = report["budgets"]
        assert isinstance(budgets, dict)
        for key, count in zip(("at_10pct", "at_20pct"), expected, strict=True):
            assert budgets[key]["recall_all_l1_errors"] == round(count / 12, 6)


def test_masks_do_not_buy_more_flags(drafts) -> None:
    """Mask a whole system, one sole pitch error and one of several errors."""
    masked = drafts.copy()
    for gid, ordinal in (("gap", None), ("notes", 4), ("extra", 1)):
        d = drafts[gid]
        masks = list(d.table.masked_categories)
        if ordinal is None:
            masks = [frozenset(LAYER1_CATEGORIES)] * len(masks)
        else:
            masks[ordinal - 1] = frozenset({"pitch"})
        masked[gid] = replace(
            d, table=replace(d.table, masked_categories=tuple(masks))
        )
    change = _compare(masked)["at_20pct"]
    gap = change.by_fold[0]
    assert (gap.supported_measures, gap.flags) == (0, 2)
    assert gap.attainable_recall is None
    total = change.overall
    assert (total.supported_measures, total.flags, total.targets) == (24, 6, 8)
    assert total.retained == {("extra", 1)}
    assert total.gained == {("extra", 3), ("notes", 6)}
    assert total.attainable_recall == 4 / 8


def test_supported_clean_draft_has_no_recall() -> None:
    """Eligible but clean is neither no support nor zero recall."""
    folds = {gid: f for f, gid in enumerate("abcd")}
    clean = _draft("a", "CD", "CD")
    drafts = {
        gid: replace(clean, table=replace(clean.table, gold_id=gid))
        for gid in folds
    }
    empty: dict[str, set[Address]] = {"at_10pct": set(), "at_20pct": set()}
    result = compare_review_flags(
        fold_by_piece=folds, drafts=drafts, baseline=empty, candidate=empty
    )
    total = result["at_20pct"].overall
    assert (total.supported_measures, total.targets, total.attainable) == (
        8,
        0,
        0,
    )
    assert total.attainable_recall is None


def test_budget_belongs_to_fold_not_piece(drafts) -> None:
    """Two three-bar drafts together buy one slot; it can move between them."""
    folds = {**_FOLDS, "also": 3}
    old = {**_BEFORE, "at_20pct": _BEFORE["at_20pct"] | {("short", 2)}}
    new = {**_BEFORE, "at_20pct": _BEFORE["at_20pct"] | {("also", 2)}}
    comparison = compare_review_flags(
        fold_by_piece=folds, drafts=drafts, baseline=old, candidate=new
    )
    change = comparison["at_20pct"].by_fold[3]
    assert (change.draft_measures, change.flags, change.attainable) == (6, 1, 1)
    assert change.gained == {("also", 2)}
    assert change.displaced == {("short", 2)}


def test_leading_omission_uses_first_address(drafts) -> None:
    """An omission before any match shares D1 with the first matched bar."""
    score = score_prediction(
        _xml("CDE"), _xml("GCDE"), forbidden_ref_ordinals=frozenset({1})
    )
    table = _piece_table_from_score(
        {"gold_id": "short", "book_cohort": "example", "measure_count": 4},
        score,
    )
    comparison = compare_review_flags(
        fold_by_piece={**_FOLDS, "also": 3},
        drafts={**drafts, "short": RevealedDraft(3, score, table)},
        baseline={**_BEFORE, "at_20pct": _BEFORE["at_20pct"] | {("also", 2)}},
        candidate={**_BEFORE, "at_20pct": _BEFORE["at_20pct"] | {("short", 1)}},
    )
    change = comparison["at_20pct"].by_fold[3]
    assert (change.flags, change.attainable) == (1, 2)
    assert change.gained == {("short", 1), ("short", 2)}
    assert change.displaced == {("also", 2)}


@pytest.mark.parametrize(
    ("remove", "add", "message"),
    [
        pytest.param(("extra", 5), ("gap", 5), "per-fold", id="pooled"),
        pytest.param(("gap", 10), ("gap", 11), "outside", id="gold-ordinal"),
        pytest.param(("gap", 10), ("other", 1), "outside", id="unknown-piece"),
        pytest.param(("gap", 10), ("gap", 0), "outside", id="zero"),
        pytest.param(("gap", 1), ("gap", 3), "prefixes", id="switched-order"),
    ],
)
def test_invalid_freeze_is_not_scored(drafts, remove, add, message) -> None:
    """Keep total flag count fixed while breaking a comparison premise."""
    changed = {**_AFTER, "at_20pct": (_AFTER["at_20pct"] - {remove}) | {add}}
    with pytest.raises(ValueError, match=message):
        compare_review_flags(
            fold_by_piece=_FOLDS,
            drafts=drafts,
            baseline=_BEFORE,
            candidate=changed,
        )


def test_incomplete_inputs_are_not_zero_catches(drafts) -> None:
    """Fail even if the omitted piece was not flagged."""
    with pytest.raises(ValueError, match="roster"):
        _compare({k: d for k, d in drafts.items() if k != "short"})
    with pytest.raises(ValueError, match="roster"):
        compare_review_flags(
            fold_by_piece={**_FOLDS, "short": 1},
            drafts=drafts,
            baseline=_BEFORE,
            candidate=_AFTER,
        )
    with pytest.raises(ValueError, match="Both frozen"):
        compare_review_flags(
            fold_by_piece=_FOLDS,
            drafts=drafts,
            baseline={"at_20pct": _BEFORE["at_20pct"]},
            candidate=_AFTER,
        )
    d = drafts["also"]
    for bad in (
        replace(d, draft_count=4),
        replace(d, score=replace(d.score, parse_valid=False)),
        replace(d, table=drafts["short"].table),
        replace(d, table=replace(d.table, layer1_errors=(frozenset(),) * 3)),
    ):
        with pytest.raises(ValueError, match="matching masked table"):
            _compare({**drafts, "also": bad})


def test_inconsistent_triggers_stop_the_comparison(drafts) -> None:
    """Do not compute a plausible ceiling using a damaged catch mapping."""
    gap = drafts["gap"]
    rows = list(gap.score.measures)
    rows[1] = replace(rows[1], insbar_anchor_cand_ordinal=2)
    broken = replace(gap.score, alignment=gap.score.alignment[1:])
    with pytest.raises(ValueError, match="alignment path"):
        _compare({**drafts, "gap": replace(gap, score=broken)})
    bad_gap = replace(gap.score, measures=tuple(rows))
    with pytest.raises(ValueError, match="omission anchor"):
        _compare({**drafts, "gap": replace(gap, score=bad_gap)})
    extra = drafts["extra"]
    rows = list(extra.score.measures)
    rows[0] = replace(rows[0], delbar_cand_ordinals=())
    bad_extra = replace(extra.score, measures=tuple(rows))
    with pytest.raises(ValueError, match="extra-bar"):
        _compare({**drafts, "extra": replace(extra, score=bad_extra)})
