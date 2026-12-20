"""Self-authored notation; ink and actual breaks need separate checks."""

from fractions import Fraction

import pytest

from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.harness.systems import SystemStart, split_score
from sheet_music_omr.model import AssembledScore
from sheet_music_omr.musicxml_forward import ReviewRequiredError
from sheet_music_omr.musicxml_reverse import from_musicxml_text
from sheet_music_omr.parser import parse_document
from sheet_music_omr.semantics import validate_document
from sheet_music_omr.synthetic.injector import (
    inject_annotations,
    inject_mark_contrasts,
)
from sheet_music_omr.writer import write_document

_SIZE = 9
_HEADER = """format: text-score/2
key: 0
time: 2/4
clefs: G2 F4
carry: octave
"""
_UP = "B4/4[down] D5/4[down]"
_LOW = "C3/4[up] A2/4[up]"
_TRIPLET = "3:2{C3/8 D3/8 E3/8}"


def _score(upper=None, lower=None, *, bars=8, heading=False):
    text = _HEADER + ('heading: "Small steps"\n' if heading else "")
    for i in range(1, bars + 1):
        text += f"m {i}\n1.1: {(upper or {}).get(i, _UP)}\n"
        text += f"2.1: {(lower or {}).get(i, _LOW)}\n"
    score = parse_document(text)
    assert isinstance(score, AssembledScore)
    return score


def _controls(score, start=3, seed="phrase"):
    return inject_mark_contrasts(score, seed=seed, first_measure=start)


@pytest.mark.parametrize(
    ("start", "bars"),
    [
        (0, 8),
        (-1, 8),
        (7, 8),
        (1, 2),
        (1.0, 8),
        ("1", 8),
        (True, 8),
        (False, 8),
    ],
    ids=[
        "zero",
        "negative",
        "past-last",
        "short",
        "float",
        "string",
        "true",
        "false",
    ],
)
def test_rejects_invalid_window(start, bars):
    """Reject invalid one-based starts rather than clipping the window."""
    with pytest.raises(ValueError, match="three consecutive"):
        _controls(_score(bars=bars), start)


def test_rejects_invalid_score_and_review_markers():
    """Reject semantic errors and unresolved markers even outside the focus."""
    with pytest.raises(TextScoreError):
        _controls(_score({1: "C5/4"}))
    with pytest.raises(ReviewRequiredError):
        _controls(_score({1: "<?> " + _UP}))


@pytest.mark.parametrize(
    ("start", "seed", "word", "digits"),
    [(1, "phrase", "cantabile", (5, 2)), (6, "mark-test", "leggiero", (2, 4))],
    ids=["first", "last"],
)
def test_seeded_row_major_contrasts(start, seed, word, digits):
    """Pin both seeded axes, exact sites and complete replay."""
    score = _score()
    cells = _controls(score, start, seed)
    assert [
        (c.word, c.word_measure, c.finger_measure, c.finger_onset, c.digit)
        for c in cells
    ] == [
        (word if bar else None, bar, start + 2, Fraction(1, 4), digit)
        for bar in (None, start, start + 1)
        for digit in (None, *digits)
    ]
    assert all(isinstance(c.finger_onset, Fraction) for c in cells)
    assert cells == _controls(score, start, seed)


def test_uses_only_requested_window():
    """Do not shift the focus or reject unrelated ineligible openings."""
    score = _score({2: "r/2", 3: "B4+D5/2", 4: "B4/4 <p> C5/4"})
    assert _controls(score, 2) == ()
    cells = _controls(score)
    assert len(cells) == _SIZE
    assert [c.word_measure for c in cells[::3]] == [None, 3, 4]


@pytest.mark.parametrize("bar", [3, 4], ids=["first", "second"])
@pytest.mark.parametrize(
    ("upper", "lower"),
    [
        ("r/4 C5/4", _LOW),
        (_TRIPLET + " C5/4", _LOW),
        (_UP + "\n1.2: E4/2", _LOW),
        ("A4/8[grace] " + _UP, _LOW),
        ("C5/2[xs2]", _LOW),
        (_UP, "C3/2[xs1]"),
        (_UP, "<p> " + _LOW),
        ('<"dolce"> ' + _UP, _LOW),
        (
            (
                '<"dolce"(>[rel=dashes@r1:start] C5/4 '
                "<dashes)>[rel=dashes@r1:end] D5/4"
            ),
            _LOW,
        ),
    ],
    ids=[
        "rest",
        "tuplet",
        "voices",
        "grace",
        "cross-out",
        "cross-in",
        "direction",
        "word",
        "dashes",
    ],
)
def test_rejects_ineligible_opening(bar, upper, lower):
    """Require two direct unambiguous attacks, even across staves."""
    assert _controls(_score({bar: upper}, {bar: lower})) == ()


@pytest.mark.parametrize("bar", [3, 4])
def test_rejects_tied_opening(bar):
    """Exclude even a chord with one tied continuation."""
    score = _score(
        {bar - 1: "C5/4 B4{tie@r1:start}/4", bar: "B4{tie@r1:end}+D5/2"}
    )
    assert _controls(score) == ()


@pytest.mark.parametrize(
    ("upper", "lower"),
    [
        (_UP, "r/2"),
        (_UP, "C3+E3/2"),
        (_UP, "C3f1/2"),
        (_UP, _TRIPLET + " r/4"),
        (_UP, "C3/8[grace] r/2"),
        (_UP, "C3/2[xs1]"),
        ("B4/2[xs2]", "C3/2"),
        (_UP, _LOW + "\n2.2: E3/2"),
        (_UP, "C3f1{tie@r1:start}/4 C3{tie@r1:end}/4"),
    ],
    ids=[
        "rest",
        "chord",
        "native",
        "tuplet",
        "grace",
        "cross-out",
        "competition",
        "voices",
        "tied",
    ],
)
def test_rejects_ineligible_bass(upper, lower):
    """Reject windows without an unambiguous single bass target."""
    assert _controls(_score({5: upper}, {5: lower})) == ()


@pytest.mark.parametrize(
    ("line", "onset", "expected"),
    [
        ("C3/4 A2f4/4", Fraction(0), "C3f5/4 A2f4/4"),
        ("C3/8 D3/8 E3+G3/4", Fraction(1, 8), "C3/8 D3f5/8 E3+G3/4"),
        (_TRIPLET + " A2/4", Fraction(1, 4), _TRIPLET + " A2f5/4"),
    ],
    ids=["native-tail", "chord-tail", "after-tuplet"],
)
def test_uses_last_eligible_bass_note(line, onset, expected):
    """Skip protected tails and count tuplet leaves before a direct note."""
    cells = _controls(_score(lower={5: line}))
    assert [c.finger_onset for c in cells] == [onset] * _SIZE
    assert cells[1].variant.canonical_v2 == write_document(
        _score(lower={5: expected})
    )


def test_requires_both_shortfalls():
    """Require positive demand after accounting for native marks."""
    native = '<"dolce"> ' + _UP
    assert _controls(_score(), seed="abc") == ()
    assert _controls(_score({1: native}), seed="mark-test") == ()
    assert _controls(_score({1: native, 2: native}), seed="mark-test") == ()
    assert len(_controls(_score({1: native}))) == _SIZE


@pytest.mark.parametrize("staff", [1, 2], ids=["treble", "bass"])
def test_requires_voice_one_even_when_alone(staff):
    """A lone voice two is not a substitute for the requested voice."""
    text = write_document(_score()).replace(f"{staff}.1:", f"{staff}.2:")
    assert _controls(parse_document(text)) == ()


def test_native_fingers_exhaust_sampled_demand():
    """The mark-test seed requests 22 fingers; leave the target free."""
    upper = dict.fromkeys(range(1, 9), "B4f2/4 D5f3/4")
    lower: dict[int, str] = dict.fromkeys((1, 2), "C3f3/4 A2f1/4")
    lower[3] = "C3f3/4 A2/4"
    assert len(_controls(_score(upper, lower), seed="mark-test")) == _SIZE
    lower[3] = "C3f3/4 A2f1/4"
    assert _controls(_score(upper, lower), seed="mark-test") == ()


_GRID = tuple((bar, digit) for bar in (None, 3, 4) for digit in (None, 5, 2))


def _example(bar=None, digit=None):
    upper = {
        1: '<"dolce"> ' + _UP,
        6: "D5/4[down] B4{tie@r1:start}/4[down]",
        7: "B4{tie@r1:end}/4[down] D5/4[down]",
    }
    if bar:
        upper[bar] = '<"cantabile"> ' + _UP
    lower = {8: "C3f3/4[up] A2f1/4[up]"}
    if digit:
        lower[5] = f"C3/4[up] A2f{digit}/4[up]"
    return _score(upper, lower, heading=True)


def test_only_assigned_marks_change():
    """Keep the entire piece, including a heading, native marks and tie."""
    score = _example()
    for cell, (bar, digit) in zip(_controls(score), _GRID, strict=True):
        result = cell.variant
        expected = write_document(_example(bar, digit))
        assert result.canonical_v2 == expected
        assert write_document(result.score) == expected
        assert validate_document(result.score) == ()
    assert write_document(score) == write_document(_example())


def test_independent_injection_logs():
    """Distinguish native totals from additions and prevent mutable aliasing."""
    logs = []
    for cell, (bar, digit) in zip(_controls(_example()), _GRID, strict=True):
        result = cell.variant
        expected = {}
        if bar:
            expected[bar] = {"N3": 1}
        if digit:
            expected[5] = {"N6": 1}
        assert result.injected_by_measure == expected
        assert {k: v for k, v in result.native_counts.items() if v} == {
            "N3": 1,
            "N6": 2,
        }
        assert result.injected_counts["N3"] == int(bool(bar))
        assert result.injected_counts["N6"] == int(bool(digit))
        assert sum(result.injected_counts.values()) == len(expected)
        logs.extend(
            (
                result.native_counts,
                result.injected_counts,
                result.injected_by_measure,
                *result.injected_by_measure.values(),
            )
        )
    assert len({id(log) for log in logs}) == len(logs)


def test_variants_round_trip_to_whole_system_labels():
    """Check full labels at supplied breaks, not inferred printed layout."""
    starts = (
        SystemStart(0, 1, 1),
        SystemStart(2, 1, 2),
        SystemStart(5, 2, 1),
        SystemStart(6, 2, 2),
    )

    def labels(score):
        return tuple(map(write_document, split_score(score, starts)))

    for cell, (bar, digit) in zip(_controls(_example()), _GRID, strict=True):
        rebuilt = parse_document(from_musicxml_text(cell.variant.musicxml))
        assert isinstance(rebuilt, AssembledScore)
        assert labels(rebuilt) == labels(_example(bar, digit))


def test_normal_injection_is_unchanged():
    """Keep the pre-control W4b phrase sample, including all printed digits."""
    score = _score()
    upper = {}
    lower = {}
    for bar, (a, b, c, d) in enumerate(
        ("4352", "1334", "2123", "3421", "2111", "2323", "5512", "2555"), 1
    ):
        word = '<"espressivo"> ' if bar in (1, 8) else ""
        upper[bar] = f"{word}B4f{a}/4[down] D5f{b}/4[down]"
        lower[bar] = f"C3f{c}/4[up] A2f{d}/4[up]"
    expected = write_document(_score(upper, lower))

    def ordinary():
        return inject_annotations(
            score,
            seed="phrase",
            enabled_categories={"N3", "N6"},
            separate_staff_fingers=True,
        )

    before = ordinary()
    assert before.canonical_v2 == expected
    assert len(_controls(score)) == _SIZE
    assert ordinary() == before
