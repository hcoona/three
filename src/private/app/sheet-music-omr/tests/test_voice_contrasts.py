"""Self-authored piano phrases. These checks concern labels, not images."""

from collections import Counter
from dataclasses import replace
from xml.etree import ElementTree as ET

import pytest

from sheet_music_omr.assembly import AssemblyStatus, assemble
from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.harness.systems import SystemStart, split_score
from sheet_music_omr.model import AssembledScore, Note, Pitch
from sheet_music_omr.musicxml_forward import ReviewRequiredError
from sheet_music_omr.musicxml_reverse import from_musicxml
from sheet_music_omr.parser import parse_document
from sheet_music_omr.synthetic.injector import inject_annotations
from sheet_music_omr.synthetic.voice_contrasts import (
    Control,
    lower_voice_contrasts,
)
from sheet_music_omr.timeline import build_timeline
from sheet_music_omr.writer import write_document

_HEADER = """format: text-score/2
key: 0
time: 2/4
clefs: G2 F4
carry: octave
"""
_MOVING = """heading: "Study"
m 1
1.1: C4/2[down]
2.1: A2/2[up]
m 2
1.1: D5/8[up,beam1=start] C5/8[up,beam1=end] B4/4[up]
2.1: C3f3/2[up]
m 3
1.1: E5+G5/4[up] F5/4[up]
2.1: E3{tie@r1:start}/2[up]
m 4
1.1: B4/4[up] D5/4[up]
2.1: E3{tie@r1:end}/2[up]
m 5
1.1: D5/2[up]
2.1: G2/4[up] A2/4[down]
m 6 right=final
1.1: D4+D5/2[down]
2.1: D3/2[up]
"""
_GUIDE = (Pitch("G", None, 4),) * 2 + (Pitch("F", None, 4),) * 2
_BASS = (Pitch("G", None, 2),) * 4
_PATHS = tuple(f"{n:04b}" for n in range(16))


def _parse(text):
    score = parse_document(_HEADER + text)
    assert isinstance(score, AssembledScore)
    return score


def _check_label(cell, expected):
    assert write_document(cell.score) == expected
    variant = inject_annotations(
        cell.score, seed="voice", enabled_categories=()
    )
    assert variant.canonical_v2 == expected
    assert (
        write_document(from_musicxml(variant.musicxml, training_voices=True))
        == expected
    )
    return ET.fromstring(variant.musicxml)  # noqa: S314 - generated here


def test_presence_preserves_the_full_score_across_a_cut():
    """Every path retains an octave, native marks, beams and a carried tie."""
    score = _parse(_MOVING)
    cells = lower_voice_contrasts(
        score, first_measure=2, staff=1, pitches=_GUIDE, control="absent"
    )
    starts = (SystemStart(0, 1, 1), SystemStart(3, 2, 1))
    for path, cell in zip(_PATHS, cells, strict=True):
        assert (cell.staff, cell.first_measure, cell.control) == (
            1,
            2,
            "absent",
        )
        assert cell.pitches == _GUIDE
        assert cell.second_voice == tuple(bit == "1" for bit in path)
        expected = _HEADER + _MOVING
        for bit, step, guard in zip(
            path,
            "GGFF",
            ("C3f3", "E3{tie@r1:start}", "E3{tie@r1:end}", "G2"),
            strict=True,
        ):
            if bit == "1":
                anchor = f"2.1: {guard}"
                expected = expected.replace(
                    anchor, f"1.2: {step}4/2[down]\n{anchor}", 1
                )
        _check_label(cell, expected)
        joined = assemble(split_score(cell.score, starts))
        assert joined.status is AssemblyStatus.SUCCESS
        assert joined.text == expected
    assert score == _parse(_MOVING)


def _bars(focus="C3/2[up]", other="C5/4[down] B4/4[down]"):
    return "".join(f"m {n}\n1.1: {other}\n2.1: {focus}\n" for n in range(1, 5))


def _panel(
    score, *, control: Control = "chord", staff=2, start=1, pitches=_BASS
):
    return lower_voice_contrasts(
        score,
        first_measure=start,
        staff=staff,
        pitches=pitches,
        control=control,
    )


@pytest.mark.parametrize("control", ["absent", "chord"])
def test_lower_head_and_stem_ownership(control):
    """The chord panel keeps both half notes even on single-voice bars."""
    source = _parse(_bars())
    cells = _panel(source, control=control)
    single = "G2+C3/2[up]" if control == "chord" else "C3/2[up]"
    separate = "C3/2[up]\n2.2: G2/2[down]"
    for path, cell in zip(_PATHS, cells, strict=True):
        assert (cell.staff, cell.first_measure, cell.control) == (2, 1, control)
        assert cell.second_voice == tuple(bit == "1" for bit in path)
        expected = _HEADER + "".join(
            f"m {n}\n1.1: C5/4[down] B4/4[down]\n2.1: "
            f"{separate if bit == '1' else single}\n"
            for n, bit in enumerate(path, 1)
        )
        xml = _check_label(cell, expected)
        for bar, bit in zip(xml.findall("part/measure"), path, strict=True):
            notes = bar.findall("note[staff='2']")
            assert all(n.findtext("type") == "half" for n in notes)
            assert bar.find(".//tie") is None
            assert bar.find(".//rest") is None
            stems = [("C", "up")]
            if bit == "1":
                stems.append(("G", "down"))
            elif control == "chord":
                stems.append(("G", "up"))
            assert (
                sorted(
                    (n.findtext("pitch/step"), n.findtext("stem"))
                    for n in notes
                )
                == stems
            )
            assert (bar.find("note/chord") is not None) == (
                control == "chord" and bit == "0"
            )


def test_opposing_stems_need_not_mean_two_voices():
    """Two sequential quarters, unlike two half notes, never overlap."""
    source = _parse(_bars())
    pitches = tuple(Pitch(step, None, 2) for step in "FGAE")
    cells = _panel(source, control="successive", pitches=pitches)
    assert cells[-1].score == _panel(source, pitches=pitches)[-1].score
    for path, cell in zip(_PATHS, cells, strict=True):
        assert cell.control == "successive"
        assert cell.pitches == pitches
        assert cell.second_voice == tuple(bit == "1" for bit in path)
        expected = _HEADER
        steps = zip(path, ("F2", "G2", "A2", "E2"), strict=True)
        for n, (bit, low) in enumerate(steps, 1):
            expected += f"m {n}\n1.1: C5/4[down] B4/4[down]\n2.1: "
            if bit == "1":
                expected += f"C3/2[up]\n2.2: {low}/2[down]\n"
            else:
                expected += f"C3/4[up] {low}/4[down]\n"
        xml = _check_label(cell, expected)
        for bar, bit in zip(xml.findall("part/measure"), path, strict=True):
            hi, lo = bar.findall("note[staff='2']")
            assert (hi.findtext("stem"), lo.findtext("stem")) == ("up", "down")
            assert (hi.findtext("voice") != lo.findtext("voice")) == (
                bit == "1"
            )
            length = "half" if bit == "1" else "quarter"
            assert hi.findtext("type") == lo.findtext("type") == length
            assert bar.find("note/chord") is None


def _timed_pitches(score):
    return Counter(
        (p.displayed_staff, p.time, p.duration, pitch)
        for p in build_timeline(score).events()
        if isinstance(p.event, Note)
        for pitch in p.event.pitches
    )


def test_counting_heads_succeeds_only_on_presence_panel():
    """Keep every timed pitch while changing all four grouping decisions."""
    source = _parse(_bars())
    pitches = tuple(Pitch(step, None, 2) for step in "FGAE")
    presence = _panel(source, control="absent", pitches=pitches)
    chords = _panel(source, pitches=pitches)
    assert presence[-1].score == chords[-1].score
    assert {_timed_pitches(c.score).total() for c in presence} == set(
        range(12, 17)
    )
    expected = _timed_pitches(
        _parse(
            "".join(
                f"m {n}\n1.1: C5/4[down] B4/4[down]\n2.1: {low}+C3/2[up]\n"
                for n, low in enumerate(("F2", "G2", "A2", "E2"), 1)
            )
        )
    )
    assert all(_timed_pitches(c.score) == expected for c in chords)

    def count_heads(cell):
        attacks = Counter(
            time
            for staff, time, _, _ in _timed_pitches(cell.score).elements()
            if staff == cell.staff
        )
        return "".join(str(attacks[t] - 1) for t in sorted(attacks))

    assert tuple(map(count_heads, presence)) == _PATHS
    assert set(map(count_heads, chords)) == {"1111"}


@pytest.mark.parametrize(
    ("settings", "reason"),
    [
        ({"staff": True}, "staff"),
        ({"staff": 3}, "staff"),
        ({"start": 0}, "consecutive"),
        ({"start": 2}, "consecutive"),
        ({"start": True}, "consecutive"),
        ({"control": "rest"}, "control"),
        ({"pitches": _BASS[:-1]}, "four plain"),
        ({"pitches": _BASS + _BASS}, "four plain"),
    ],
    ids=[
        "bool-staff",
        "third-staff",
        "zero",
        "overrun",
        "bool-start",
        "rest",
        "short",
        "long",
    ],
)
def test_bad_request(settings, reason):
    """Do not clip or substitute the nearest available input."""
    with pytest.raises(ValueError, match=reason):
        _panel(_parse(_bars()), **settings)


@pytest.mark.parametrize(
    "change",
    [
        {"step": "X"},
        {"octave": 10},
        {"octave": True},
        {"fingering": (2,)},
        {"tie_start": 1},
    ],
    ids=["step", "octave", "bool", "finger", "tie"],
)
def test_rejects_unusable_added_pitch(change):
    """Never silently strip a mark from the supplied guide."""
    pitches = (*_BASS[:3], replace(_BASS[3], **change))
    with pytest.raises(ValueError, match="four plain"):
        _panel(_parse(_bars()), pitches=pitches)


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ("1.1: C5/4[down] B4/4[down]\n", "", "both staves"),
        ("2.1: C3/2[up]", "2.2: C3/2[up]", "voice 1"),
        ("C3/2[up]", "C3/2[up]\n2.2: r/2", "voice 1"),
        ("C3/2[up]", "C3/2[up,xs1]", "Cross-staff"),
        ("C5/4[down]", "C5/4[down,xs2]", "Cross-staff"),
        ("C3/2[up]", "C3/2[down]", "up-stem"),
        ("C3/2[up]", "C3/2", "up-stem"),
        ("C3/2[up]", "C3/8[up,grace] D3/2[up]", "up-stem"),
        ("C3/2[up]", "C3/4[up] r/4", "up-stem"),
        ("C3/2[up]", "A2+C3/2[up]", "third"),
        ("C3/2[up]", "E3/4[up] G2/4[up]", "third"),
        ("m 4\n", "m 4 time=1/2\n", "2/4"),
    ],
    ids=[
        "missing-other-staff",
        "lone-two",
        "rest-line",
        "out",
        "in",
        "down",
        "unknown",
        "grace",
        "rest",
        "adjacent",
        "later-unison",
        "same-length",
    ],
)
def test_rejects_unsupported_window(old, new, reason):
    """One unsupported bar withholds the panel, not just its positives."""
    score = _parse(_bars().replace(old, new, 1))
    with pytest.raises(ValueError, match=reason):
        _panel(score, control="absent")


@pytest.mark.parametrize(
    "line",
    ["C3/4[up] D3/4[up]", "C3+E3/2[up]", "C3f1/2[up]", "C3/2[up,ten]"],
    ids=["two-attacks", "dyad", "finger", "tenuto"],
)
@pytest.mark.parametrize("control", ["chord", "successive"])
def test_grouping_requires_a_plain_single(line, control):
    """Do not reassign an existing attack, tie or mark."""
    score = _parse(_bars(line))
    assert _panel(score, control="absent")[0].score == score
    with pytest.raises(ValueError, match="plain half"):
        _panel(score, control=control)


def test_checks_outside_window():
    """No input with an underfilled or unresolved guard is a reference."""
    with pytest.raises(TextScoreError):
        _panel(_parse(_bars() + "m 5\n1.1: G4/4\n2.1: G2/2\n"))
    with pytest.raises(ReviewRequiredError):
        _panel(_parse(_bars() + "m 5\n1.1: <?> G4/2\n2.1: G2/2\n"))
