"""New, self-authored symbolic examples; neither training nor reading works."""

from xml.etree import ElementTree as ET

import pytest

from sheet_music_omr.assembly import AssemblyStatus, assemble
from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.harness.systems import SystemStart, split_score
from sheet_music_omr.model import AssembledScore
from sheet_music_omr.musicxml_forward import to_musicxml_text
from sheet_music_omr.musicxml_reverse import from_musicxml
from sheet_music_omr.parser import parse_document
from sheet_music_omr.synthetic.member_contrasts import (
    BridgeContext,
    bridge_context,
    member_contrasts,
)
from sheet_music_omr.writer import write_document

_SCORE = """format: text-score/2
key: 0
time: 4/4
clefs: G2 F4
carry: octave
m 1
1.1: A4/2[up] B4/2[up]
2.1: F3/2[down] D3/2[down]
m 2
1.1: G4+B4/4[up] D5/2[up] A4/4[up]
1.2: E4/2[down] F4/2[down]
2.1: D3/4[down] G2/4[down] E3/2[down]
m 3 right=final
1.1: F5/2[up] E5/4[up] B4/4[up]
2.1: A2+E3/2[down] G3/4[down] B2/4[down]
"""


def _parse(text: str = _SCORE) -> AssembledScore:
    score = parse_document(text)
    assert isinstance(score, AssembledScore)
    return score


def test_each_member_can_be_held_or_attacked_across_a_break():
    """Compare both whole documents and the exported ends of each tie."""
    original = _parse()
    editions = member_contrasts(original, first_measure=2)
    expected = [
        (False, False, "A2", "A2+E3"),
        (False, True, "A2{tie@r1:start}", "A2{tie@r1:end}+E3"),
        (True, False, "E3", "A2+E3"),
        (True, True, "E3{tie@r1:start}", "A2+E3{tie@r1:end}"),
    ]
    starts = (SystemStart(0, 1, 1), SystemStart(2, 2, 1))
    for cell, (upper, tied, start, chord) in zip(
        editions, expected, strict=True
    ):
        assert (cell.upper, cell.tied) == (upper, tied)
        target = _SCORE.replace("G2/4[down] E3/2", f"G2/4[down] {start}/2")
        target = target.replace("A2+E3/2", f"{chord}/2")
        assert write_document(cell.score) == target
        xml = to_musicxml_text(cell.score)
        assert write_document(from_musicxml(xml)) == target
        printed = ET.fromstring(xml)  # noqa: S314 - generated above
        ends = [
            (note.findtext("pitch/step"), mark.get("type"))
            for note in printed.findall(".//note")
            for mark in note.findall("notations/tied")
        ]
        pitch = "E" if upper else "A"
        assert ends == ([(pitch, "start"), (pitch, "stop")] if tied else [])
        joined = assemble(split_score(cell.score, starts))
        assert joined.status == AssemblyStatus.SUCCESS
        assert joined.text == target
    assert write_document(original) == _SCORE


def test_background_uses_both_hands_but_not_the_edited_pitch():
    """An edited predecessor is not new context; another motion or pulse is."""
    background = bridge_context(_parse(), first_measure=2)
    assert background == BridgeContext(
        (4, 2, 4), (2, 4, 4), (4, 4, 2), (2, -3, 5, -1, -3), (-4,)
    )
    lower = _SCORE.replace("G2/4[down] E3/2", "G2/4[down] A2/2")
    assert bridge_context(_parse(lower), first_measure=2) == background
    assert member_contrasts(_parse(lower), first_measure=2) == member_contrasts(
        _parse(), first_measure=2
    )
    varied = _SCORE.replace("F5/2", "D5/2")
    second = bridge_context(_parse(varied), first_measure=2)
    assert (background.crossing, second.crossing) == (5, 3)
    sparse = _SCORE.replace(
        "G4+B4/4[up] D5/2[up] A4/4[up]", "G4+B4/2[up] A4/2[up]"
    )
    unequal = bridge_context(_parse(sparse), first_measure=2)
    assert unequal.treble_steps == (-1, 5, -1, -3)
    assert unequal.crossing == background.crossing
    changed = _SCORE.replace("D3/4[down] G2/4", "D3/2[down] G2/4").replace(
        "G2/4[down] E3/2", "G2/4[down] E3/4"
    )
    assert bridge_context(_parse(changed), first_measure=2).bass_before == (
        2,
        4,
        4,
    )


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ("G2/4[down] E3/2", "G2/4[down] B2/2", "matching single"),
        ("G2/4[down] E3/2", "G2/4[down] A2+E3/2", "matching single"),
        ("A2+E3", "E3", "ordered dyad"),
        ("A2+E3", "A2+C3+E3", "ordered dyad"),
        ("A2+E3", "A2+E3f3", "plain"),
        ("G2/4[down]", "G2/4[down,xs1]", "plain"),
        ("G3/4[down]", "r/4", "plain"),
        ("key: 0", "key: 1", "natural"),
        ("m 3 right=final", "2.2: B2/2[up] G3/2[up]\nm 3 right=final", "bass"),
    ],
    ids=[
        "unrelated",
        "preceding-chord",
        "single",
        "three-members",
        "fingered",
        "other-staff",
        "rest",
        "signature",
        "extra-bass-voice",
    ],
)
def test_no_partial_editions_or_silent_reassignment(old, new, reason):
    """Reject the whole source if either choice would be unsupported."""
    with pytest.raises(ValueError, match=reason):
        member_contrasts(_parse(_SCORE.replace(old, new)), first_measure=2)


@pytest.mark.parametrize("number", [False, True, 0, 3, -1])
def test_no_alternate_window(number):
    """A bad location cannot select a different passage."""
    with pytest.raises(ValueError, match="following measure"):
        member_contrasts(_parse(), first_measure=number)


def test_validate_the_full_input_before_editing():
    """Reject an incomplete bar or a label already used outside the pair."""
    with pytest.raises(TextScoreError):
        member_contrasts(
            _parse(_SCORE.replace("A4/2[up] ", "")), first_measure=2
        )
    marked = _SCORE.replace(
        "F3/2[down] D3/2[down]",
        "F3{tie@r1:start}/2[down] F3{tie@r1:end}/2[down]",
    )
    with pytest.raises(ValueError, match="plain"):
        member_contrasts(_parse(marked), first_measure=2)
