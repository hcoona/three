"""Self-authored piano miniatures; XML placement is not visible ink."""

import re
from xml.etree import ElementTree as ET

import pytest

from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.harness.systems import SystemStart, split_score
from sheet_music_omr.model import AssembledScore
from sheet_music_omr.musicxml_forward import ReviewRequiredError
from sheet_music_omr.musicxml_reverse import from_musicxml_text
from sheet_music_omr.parser import parse_document
from sheet_music_omr.semantics import validate_document
from sheet_music_omr.synthetic.fingering_patterns import select_fingerings
from sheet_music_omr.synthetic.injector import (
    inject_annotations,
    inject_fingering_variants,
)
from sheet_music_omr.timeline import build_timeline
from sheet_music_omr.writer import write_document

_UP = "C5/4 F5/4 B5/4 E5/4"
_LOW = "G3/4 D3/4 A2/4 E3/4"
_REST = "r/1"
_DENSE = "marks-7"
_MODERATE_TARGET = 18
_DENSE_TARGET = 54


def _xml(data):
    return ET.fromstring(data)  # noqa: S314 - own in-memory fixture


def _score(upper=_UP, lower=_LOW, *, first=None):
    text = (
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
    )
    for bar in range(1, 9):
        top = first if bar == 1 and first else upper
        text += f"m {bar}\n1.1: {top}\n2.1: {lower}\n"
    score = parse_document(text)
    assert isinstance(score, AssembledScore)
    return score


def _variants(score, *, seed=_DENSE, **options):
    options.setdefault("pattern", "runs")
    return inject_fingering_variants(score, seed=seed, **options)


def _only_primary(v):
    assert (v.omitted, v.replaced, v.moved) == (None, None, None)


def _editions(v):
    assert v.omitted is not None
    assert v.replaced is not None
    assert v.moved is not None
    return v.primary, v.omitted, v.replaced, v.moved


@pytest.mark.parametrize(
    "options",
    [
        {"pattern": "mixed"},
        {"staff": 0},
        {"staff": 3},
        {"staff": True},
        {"staff": False},
        {"staff": 1.0},
        {"staff": "2"},
        {"other_categories": ["unknown"]},
        {"other_categories": ["N6"]},
        {"other_categories": ["N1", "N6"]},
    ],
    ids=[
        "pattern",
        "zero",
        "third",
        "true",
        "false",
        "float",
        "string",
        "unknown",
        "fingers",
        "mixed",
    ],
)
def test_rejects_invalid_options(options):
    """Validate the options even when no additions are due."""
    with pytest.raises(ValueError, match=r"pattern|staff|categories"):
        _variants(_score(), seed="marks-1", **options)


def test_rejects_invalid_and_marked_scores():
    """Reject errors outside the selected staff as well."""
    with pytest.raises(TextScoreError):
        _variants(_score(first="C5/4"), staff=2)
    with pytest.raises(ReviewRequiredError):
        _variants(_score(first="<?> " + _UP), staff=2)


@pytest.mark.parametrize(
    ("seed", "target", "landings"),
    [("marks-1", 0, 0), ("marks-0", 18, 18), (_DENSE, 54, 47)],
    ids=["empty", "moderate", "dense"],
)
def test_absolute_target_and_replay(seed, target, landings):
    """Match ordinary demand, not necessarily its achieved density."""
    score = _score()
    ordinary = inject_annotations(score, seed=seed, enabled_categories={"N6"})
    assert ordinary.injected_counts["N6"] == target
    for pattern, count in [
        ("runs", target),
        ("scattered", target),
        ("landings", landings),
    ]:
        v = _variants(score, seed=seed, pattern=pattern)
        assert v.target == target
        assert v.primary.injected_counts["N6"] == count
        assert v == _variants(score, seed=seed, pattern=pattern)
    assert write_document(score) == write_document(_score())


@pytest.mark.parametrize("staff", [1, 2], ids=["upper", "lower"])
def test_native_shortfall_and_staff_filter(staff):
    """Count both staves but add only on the selected one."""
    score = _score("C5f3/4 F5/4 B5/4 E5/4", "G3f2/4 D3/4 A2/4 E3/4")
    v = _variants(score, seed="marks-0", staff=staff)
    assert v.target == _MODERATE_TARGET
    for edition, count in zip(_editions(v), (2, 1, 2, 2), strict=True):
        assert edition.native_counts["N6"] == 2 * len(score.blocks)
        assert edition.injected_counts["N6"] == count
        root = _xml(edition.musicxml)
        for line, digit, side in [(1, "3", "above"), (2, "2", "below")]:
            marks = root.findall(f".//note[staff='{line}']//fingering")
            assert [(m.text, m.attrib) for m in marks if not m.attrib] == [
                (digit, {})
            ] * 8
            assert [m.get("placement") for m in marks if m.attrib] == [side] * (
                count if staff == line else 0
            )


@pytest.mark.parametrize(
    ("first", "native"),
    [
        ("C5f1/4 F5f2/4 B5/4 E5/4", 17),
        ("C5f1/4 F5f2/4 B5f3/4 E5/4", 18),
        ("C5f1/4 F5f2/4 B5f3/4 E5f4/4", 19),
    ],
    ids=["one-left", "exact", "over"],
)
def test_native_saturation(first, native):
    """Distinguish one spare digit from exact and excess coverage."""
    score = _score(
        "C5f1/4 F5/4 B5/4 E5/4", "G3f2/4 D3/4 A2/4 E3/4", first=first
    )
    v = _variants(score, seed="marks-0")
    assert v.target == _MODERATE_TARGET
    assert v.primary.native_counts["N6"] == native
    assert v.primary.injected_counts["N6"] == max(0, _MODERATE_TARGET - native)
    if native < _MODERATE_TARGET:
        assert _editions(v)[1].canonical_v2 == write_document(score)
    else:
        _only_primary(v)
        assert v.primary.canonical_v2 == write_document(score)


@pytest.mark.parametrize(
    ("line", "seed"),
    [(_UP, "marks-1"), (_REST, _DENSE), ("C5f4/1", "marks-1")],
    ids=["zero", "no-attacks", "zero-native"],
)
def test_no_controls_without_new_singles(line, seed):
    """Keep the unmodified primary even without eligible attacks."""
    score = _score(line, _REST)
    v = _variants(score, seed=seed)
    _only_primary(v)
    assert v.primary.canonical_v2 == write_document(score)
    assert v.primary.injected_by_measure == {}


@pytest.mark.parametrize("pattern", ["runs", "scattered", "landings"])
def test_other_categories_match_ordinary_injection(pattern):
    """Hold dynamics and words fixed across patterns and controls."""
    score = _score()
    categories = {"N1", "N3"}
    baseline = inject_annotations(
        score, seed=_DENSE, enabled_categories=categories
    )
    assert (baseline.injected_counts["N1"], baseline.injected_counts["N3"]) == (
        7,
        1,
    )
    v = _variants(score, pattern=pattern, other_categories=categories)
    for edition in _editions(v):
        assert (
            re.sub(r"(?<=\d)f[1-5]", "", edition.canonical_v2)
            == baseline.canonical_v2
        )
        assert edition.injected_counts == baseline.injected_counts | {
            "N6": edition.injected_counts["N6"]
        }
        assert {
            bar: {k: n for k, n in row.items() if k != "N6"}
            for bar, row in edition.injected_by_measure.items()
            if categories.intersection(row)
        } == baseline.injected_by_measure


def test_runs_and_scattered_choose_distinct_sites():
    """Pin a complete run against a scattered bass attack."""
    score = _score()
    for pattern, expected in [
        ("runs", ("4452", "----")),
        ("scattered", ("----", "4---")),
    ]:
        edition = _variants(score, seed="marks-0", pattern=pattern).primary
        bar = _xml(edition.musicxml).find(".//measure[@number='4']")
        assert bar is not None
        assert (
            tuple(
                "".join(
                    n.findtext(".//fingering", "-")
                    for n in bar.findall(f"note[staff='{staff}']")
                )
                for staff in (1, 2)
            )
            == expected
        )


def test_selection_truncates_chord_and_respects_blocked_sites():
    """Cap depth without redrawing the outside digit."""
    events = tuple(
        build_timeline(_score(_REST, _REST, first="C4+E4+G4+B4+D5/1")).events()
    )

    def draw(limit, blocked):
        return select_fingerings(
            events,
            blocked=blocked,
            seed=_DENSE,
            limit=limit,
            pattern="runs",
            staff=None,
        )

    (full,) = draw(2, set()).background
    assert full.digits == (2, 3)
    (cut,) = draw(1, set()).background
    assert cut.digits == (2,)
    assert draw(3, {full.note.ident}).background == ()
    assert draw(0, set()).background == ()


@pytest.mark.parametrize(
    ("line", "arrival"),
    [
        ("C#5/2 F5/2", "F5"),
        ("F5/2 C#5/2", "C#5"),
        ("C5/2 G5/2", "G5"),
        ("G5/2 C5/2", "C5"),
    ],
    ids=["up-fourth", "down-fourth", "up-fifth", "down-fifth"],
)
def test_landings_require_connected_written_fourths(line, arrival):
    """Use written steps in either direction, not semitones."""
    v = _variants(_score(_REST, _REST, first=line), pattern="landings")
    expected = line.replace(" " + arrival + "/2", " " + arrival + "f2/2")
    assert v.primary.canonical_v2 == write_document(
        _score(_REST, _REST, first=expected)
    )
    assert v.moved is None


@pytest.mark.parametrize(
    "line",
    [
        "C5/2 E#5/2",
        "E5/2 C5/2",
        "C5/4 r/4 B5/2",
        "C5+E5/2 B5/2",
        "C5/2 B5+D6/2",
        "C5f1/2 B5/2",
        "C5/2 r/2\n1.2: r/2 B5/2",
        "C5/4 D5/4 E5/4 F5/4",
    ],
    ids=[
        "augmented-third",
        "down-third",
        "rest",
        "from-stack",
        "to-stack",
        "native",
        "other-voice",
        "barline",
    ],
)
def test_landings_do_not_backfill(line):
    """Never spend spare demand across a gap or on a short step."""
    score = _score(line, _REST)
    v = _variants(score, pattern="landings")
    assert v.target == _DENSE_TARGET
    assert v.primary.canonical_v2 == write_document(score)
    _only_primary(v)


@pytest.mark.parametrize(
    "line",
    [
        "C5/8[grace] D5/1",
        "C5/1[xs2]",
        "C5/1\n1.2: E4/1",
        "C5/1\n1.2: E4f2/1",
        "C5{tie@r1:start}/2 C5{tie@r1:end}/2",
        "C5{tie@r1:start}+E5/2 C5{tie@r1:end}+G5/2",
        "C5+E5f1+G5/1",
        "C5+E5+G5/1[arp]",
        "C5+C#5/1",
        "C5+E5+F5/1",
        "C5+E5+G5+B5+D6+F6/1",
    ],
    ids=[
        "grace",
        "crossed",
        "voices",
        "native-competitor",
        "tie",
        "partial-tie",
        "native-head",
        "arpeggio",
        "unison",
        "second",
        "six-heads",
    ],
)
def test_only_unambiguous_attacks_receive_digits(line):
    """Protect the first bar and fill every later singleton."""
    score = _score("A5/1", _REST, first=line)
    v = _variants(score)
    assert v.primary.injected_by_measure == {i: {"N6": 1} for i in range(2, 9)}
    assert (
        v.primary.canonical_v2.split("m 2")[0]
        == write_document(score).split("m 2")[0]
    )
    assert v.moved is None


def test_incoming_cross_competes_before_staff_filter():
    """Count displayed attacks even from the excluded staff."""
    score = _score("C5/1", "G3/1[xs1]")
    v = _variants(score, staff=1)
    assert v.primary.canonical_v2 == write_document(score)
    _only_primary(v)


def test_planned_arpeggio_and_ottava_block_digit_edits():
    """Preserve both kinds of previously scheduled edits."""
    chord = _score(_REST, _REST, first="C5+E5+G5/1")
    v = _variants(chord, other_categories={"L4"})
    assert v.primary.injected_by_measure == {1: {"L4": 1}}
    assert "C5+E5+G5/1[arp]" in v.primary.canonical_v2
    _only_primary(v)
    high = _score(_REST, _REST, first="C6/4 D6/4 E6/4 F6/4")
    variants = _variants(high, other_categories={"P3"})
    for edition, ending in zip(
        _editions(variants),
        ["E6f5/4 F6/4", "E6/4 F6/4", "E6f4/4 F6/4", "E6/4 F6f5/4"],
        strict=True,
    ):
        assert edition.injected_counts["P3"] == 1
        assert (
            "C5/4 D5/4 <8va)>[rel=ottava@r1:end:8va] " + ending
            in edition.canonical_v2
        )


@pytest.mark.parametrize(
    ("staff", "side"), [(1, "above"), (2, "below")], ids=["treble", "bass"]
)
def test_chord_depth_and_outer_placement(staff, side):
    """Check partial and full stacks opposite a silent staff."""
    stack = "C4+E4+G4+B4+D5/1"
    score = _score(stack, _REST) if staff == 1 else _score(_REST, stack)
    v = _variants(score)
    _only_primary(v)
    assert v == _variants(score, pattern="scattered")
    depths = (2, 5, 3, 2, 5, 2, 4, 3)
    assert v.primary.injected_counts["N6"] == sum(depths)
    bars = _xml(v.primary.musicxml).findall(".//measure")
    for bar, depth in zip(bars, depths, strict=True):
        notes = bar.findall("note[pitch]")
        marked = [n for n in notes if n.find(".//fingering") is not None]
        steps = "CEGBD"
        expected = steps[-depth:] if staff == 1 else steps[:depth]
        assert [n.findtext("pitch/step") for n in marked] == list(expected)
        digits = bar.findall(".//fingering")
        assert [d.get("placement") for d in digits] == [side] * depth
        assert len({d.text for d in digits}) == depth
        assert {d.text for d in digits} <= set("12345")
    rebuilt = from_musicxml_text(v.primary.musicxml)
    assert write_document(parse_document(rebuilt)) == v.primary.canonical_v2


def test_isolated_single_keeps_omit_and_replace():
    """Allow a substitution even without a move destination."""
    score = _score(_REST, _REST, first="C5/1")
    v = _variants(score)
    assert v.omitted is not None
    assert v.replaced is not None
    assert v.moved is None
    assert v.omitted.canonical_v2 == write_document(score)
    assert v.primary.canonical_v2 == write_document(
        _score(_REST, _REST, first="C5f2/1")
    )
    assert v.replaced.canonical_v2 == write_document(
        _score(_REST, _REST, first="C5f5/1")
    )


@pytest.mark.parametrize("pattern", ["runs", "scattered", "landings"])
def test_controls_change_one_synthetic_single(pattern):
    """Compare full editions and logs against independent labels."""
    # The first note supplies the approach for landings, otherwise is native.
    opening = "C5" if pattern == "landings" else "C5f2"
    score = _score(_REST, _REST, first=opening + "/4 F5/4 B5/4 E5/4")
    v = _variants(score, pattern=pattern)
    starts = (SystemStart(0, 1, 1), SystemStart(4, 1, 2))

    def labels(score):
        return tuple(map(write_document, split_score(score, starts)))

    cases = [
        ("F5f5/4 B5/4", 2),
        ("F5/4 B5/4", 1),
        ("F5f4/4 B5/4", 2),
        ("F5/4 B5f5/4", 2),
    ]
    for result, (middle, count) in zip(_editions(v), cases, strict=True):
        expected = _score(_REST, _REST, first=f"{opening}/4 {middle} E5f5/4")
        assert result.canonical_v2 == write_document(expected)
        assert validate_document(result.score) == ()
        assert result.injected_counts["N6"] == count
        assert result.native_counts["N6"] == int(pattern != "landings")
        assert result.injected_by_measure == {1: {"N6": count}}
        rebuilt = parse_document(from_musicxml_text(result.musicxml))
        assert isinstance(rebuilt, AssembledScore)
        assert labels(rebuilt) == labels(expected)


def test_dense_budget_reserves_neighbor_and_keeps_stack():
    """Reserve a single blank without varying the two-head background."""
    score = _score(_REST, _REST, first="C5/4 F5/4 B5+E6/2")
    variants = _variants(score)
    assert variants == _variants(score, pattern="scattered")
    cases = [
        ("C5f5/4 F5/4", 3),
        ("C5/4 F5/4", 2),
        ("C5f4/4 F5/4", 3),
        ("C5/4 F5f5/4", 3),
    ]
    for result, (pair, count) in zip(_editions(variants), cases, strict=True):
        expected = _score(_REST, _REST, first=pair + " B5f1+E6f5/2")
        assert result.canonical_v2 == write_document(expected)
        assert result.injected_by_measure == {1: {"N6": count}}
        marks = _xml(result.musicxml).findall(".//fingering")
        assert [m.get("placement") for m in marks] == ["above"] * count
