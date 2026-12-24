"""Self-authored symbolic scores and MEI fragments, not renderer outputs."""

from __future__ import annotations

from xml.etree import ElementTree as ET

import pytest

from sheet_music_omr import (
    from_musicxml,
    parse_document,
    to_musicxml_text,
    write_document,
)
from sheet_music_omr.model import AssembledScore
from sheet_music_omr.musicxml_reverse import _parse_xml
from sheet_music_omr.synthetic.renderers import (
    RenderRejected,
    compare_mei_supplementary,
)

_HEADER = (
    "format: text-score/2\nkey: 0\ntime: 2/4\nclefs: G2 F4\ncarry: octave\n"
)
_STRAIGHT = (
    "m 1\n1.1: C5{tie@r1:start}/4 C5{tie@r1:end}/4\n"
    "1.2: C5{tie@r2:start}/4 C5{tie@r2:end}/4\n2.1: E3/2\n"
)
_CROSSED = (
    "m 1\n1.1: C5{tie@r1:start}/4 C5{tie@r2:end}/4\n"
    "1.2: C5{tie@r2:start}/4 C5{tie@r1:end}/4\n2.1: E3/2\n"
)
_UNISONS = """<measure xml:id="m1">
    <staff n="1">
        <layer><note xml:id="a"/><note xml:id="b"/></layer>
        <layer><note xml:id="c"/><note xml:id="d"/></layer>
    </staff>
    <staff n="2"><layer><note xml:id="e"/></layer></staff>
    {ties}
</measure>"""


def _source(body, ids, *, meter="2/4"):
    score = parse_document(_HEADER.replace("2/4", meter) + body)
    assert isinstance(score, AssembledScore)
    root = _parse_xml(to_musicxml_text(score))
    for i, bar in enumerate(root.findall("part/measure"), 1):
        bar.set("id", f"m{i}")
    for note, name in zip(root.iter("note"), ids, strict=True):
        note.set("id", name)
    return ET.tostring(root, encoding="unicode")


def _mei(bars, *links):
    ties = "".join(
        f'<tie startid="#{start}" endid="#{end}"/>' for start, end in links
    )
    return "<mei>" + bars.format(ties=ties) + "</mei>"


@pytest.mark.parametrize(
    "body", [_STRAIGHT, _CROSSED], ids=["straight", "cross"]
)
@pytest.mark.parametrize("training", [False, True])
def test_unison_endpoints_survive_number_reuse(body, training):
    """The writer can free a number even when the next voice starts earlier."""
    xml = _source(body, "abcde")
    rebuilt = from_musicxml(xml, training_voices=training)
    assert write_document(rebuilt) == _HEADER + body


def test_same_tied_heads_can_have_different_partners():
    """A and C start, B and D end. In the crossing, B precedes C in XML."""
    straight = _source(_STRAIGHT, "abcde")
    crossed = _source(_CROSSED, "abcde")
    parallel = _mei(_UNISONS, ("a", "b"), ("c", "d"))
    switched = _mei(_UNISONS, ("c", "b"), ("a", "d"))
    assert not compare_mei_supplementary(straight, parallel)
    assert not compare_mei_supplementary(crossed, switched)
    assert compare_mei_supplementary(straight, switched) == {"tie": 4}
    assert compare_mei_supplementary(crossed, parallel) == {"tie": 4}


def test_short_unison_does_not_steal_the_cross_bar_tie():
    """B to C finishes in bar one while A continues across a system break."""
    xml = _source(
        "m 1\n1.1: C5{tie@r1:start}/2\n"
        "1.2: C5{tie@r2:start}/4 C5{tie@r2:end}/4\n2.1: E3/2\n"
        "m 2\n1.1: C5{tie@r1:end}/2\n2.1: G3/2\n",
        "abcdef",
    ).replace('id="m2">', 'id="m2"><print new-system="yes"/>')
    bars = """<measure xml:id="m1">
      <staff n="1"><layer><note xml:id="a"/></layer>
        <layer><note xml:id="b"/><note xml:id="c"/></layer></staff>
      <staff n="2"><layer><note xml:id="d"/></layer></staff>
      {ties}</measure>
      <measure xml:id="m2">
      <staff n="1"><layer><note xml:id="e"/></layer></staff>
      <staff n="2"><layer><note xml:id="f"/></layer></staff>
      </measure>"""
    intact = _mei(bars, ("b", "c"), ("a", "e"))
    reused = _mei(bars, ("b", "c"), ("b", "e"))
    assert not compare_mei_supplementary(xml, intact)
    assert compare_mei_supplementary(xml, reused) == {"tie": 2}


def test_chord_is_not_a_tied_member():
    """An event-level reference cannot identify either specific chord head."""
    bars = """<measure xml:id="m1">
      <staff n="1"><layer>
        <chord xml:id="left"><note xml:id="a"/><note xml:id="b"/></chord>
        <chord xml:id="right"><note xml:id="c"/><note xml:id="d"/></chord>
      </layer></staff>
      <staff n="2"><layer><note xml:id="e"/></layer></staff>
      {ties}</measure>"""
    xml = _source(
        "m 1\n1.1: C5{tie@r1:start}+E5/4 C5{tie@r1:end}+E5/4\n2.1: E3/2\n",
        "abcde",
    )
    assert not compare_mei_supplementary(xml, _mei(bars, ("a", "c")))
    assert compare_mei_supplementary(xml, _mei(bars, ("left", "right"))) == {
        "tie": 2
    }
    higher = _source(
        "m 1\n1.1: C5+E5{tie@r1:start}/4 C5+E5{tie@r1:end}/4\n2.1: E3/2\n",
        "abcde",
    )
    assert not compare_mei_supplementary(higher, _mei(bars, ("b", "d")))
    assert compare_mei_supplementary(higher, _mei(bars, ("b", "c"))) == {
        "tie": 2
    }
    alias = bars.replace('xml:id="left"', 'xml:id="b"')
    assert compare_mei_supplementary(higher, _mei(alias, ("b", "d"))) == {
        "tie": 2
    }


def test_cross_staff_display_does_not_change_the_tie_owner():
    """Both tied members belong to staff 2, only the start is shown above."""
    xml = _source(
        "m 1\n1.1: G5/4\n"
        "2.1: E3/8[beam1=start] F4{tie@r1:start}/8[xs1,beam1=end]\n"
        "m 2\n1.1: E5/4\n2.1: F4{tie@r1:end}/4\n",
        "acdef",
        meter="1/4",
    )
    bars = """<measure xml:id="m1">
      <staff n="1"><layer><note xml:id="a"/></layer></staff>
      <staff n="2"><layer><note xml:id="c"/><note xml:id="d" staff="1"/>
      </layer></staff>{ties}</measure>
      <measure xml:id="m2">
      <staff n="1"><layer><note xml:id="e"/></layer></staff>
      <staff n="2"><layer><note xml:id="f"/></layer></staff>
      </measure>"""
    correct = compare_mei_supplementary(xml, _mei(bars, ("d", "f")))
    assert "tie" not in correct
    wrong = compare_mei_supplementary(xml, _mei(bars, ("c", "f")))
    assert wrong == {**correct, "tie": 2}

    # Move the start to its own staff and the stop to a different
    # voice and staff. Neither displayed nor logical staff now agrees.
    root = _parse_xml(xml)
    notes = list(root.iter("note"))
    for i, field, value in (
        (2, "staff", "2"),
        (4, "voice", "2"),
        (4, "staff", "1"),
    ):
        node = notes[i].find(field)
        assert node is not None
        node.text = value
    with pytest.raises(RenderRejected, match="tie"):
        compare_mei_supplementary(
            ET.tostring(root, encoding="unicode"), _mei(bars, ("d", "f"))
        )


def test_octave_end_does_not_break_a_sounding_unison_tie():
    """An 8va makes the first written C5 sound at the following C6."""
    xml = _source(
        "m 1\n1.1: <8va(>[rel=ottava@r1:start:8va] C5{tie@r2:start}/4 "
        "<8va)>[rel=ottava@r1:end:8va] C6{tie@r2:end}/4\n2.1: E3/2\n",
        "abc",
    )
    bars = """<measure xml:id="m1">
      <staff n="1"><layer><note xml:id="a"/><note xml:id="b"/></layer></staff>
      <staff n="2"><layer><note xml:id="c"/></layer></staff>
      <octave staff="1" startid="#a" endid="#a" dis="8" dis.place="above"/>
      {ties}</measure>"""
    mei = _mei(bars, ("a", "b"))
    assert not compare_mei_supplementary(xml, mei)

    # The right number and time do not make C sharp a continuation of C.
    root = _parse_xml(xml)
    end = root.find(".//note[@id='b']/pitch")
    assert end is not None
    sharp = ET.Element("alter")
    sharp.text = "1"
    end.insert(1, sharp)
    with pytest.raises(RenderRejected, match="tie"):
        compare_mei_supplementary(ET.tostring(root, encoding="unicode"), mei)


def test_a_chain_closes_then_reuses_the_number():
    """The fourth note is a genuine fresh attack, not another stop."""
    xml = _source(
        "m 1\n1.1: C5{tie@r1:start}/8 C5{tie@r1:end,tie@r2:start}/8 "
        "C5{tie@r2:end}/8 C5/8\n2.1: E3/2\n",
        "abcde",
    )
    bars = """<measure xml:id="m1">
      <staff n="1"><layer><note xml:id="a"/><note xml:id="b"/>
        <note xml:id="c"/><note xml:id="d"/></layer></staff>
      <staff n="2"><layer><note xml:id="e"/></layer></staff>
      {ties}</measure>"""
    assert not compare_mei_supplementary(
        xml, _mei(bars, ("b", "c"), ("a", "b"))
    )
    wrong = _mei(bars, ("a", "b"), ("b", "d"))
    assert compare_mei_supplementary(xml, wrong) == {"tie": 2}

    root = _parse_xml(xml)
    notes = list(root.iter("note"))
    for field in ("tie", "notations"):
        mark = notes[2].find(field)
        assert mark is not None
        notes[2].remove(mark)
        notes[3].append(mark)
    with pytest.raises(RenderRejected, match="tie"):
        compare_mei_supplementary(ET.tostring(root, encoding="unicode"), wrong)


@pytest.mark.parametrize("removed", [(0, 1, 2, 3), (1, 2)])
def test_unresolved_endpoints_cannot_be_validated_by_the_export(removed):
    """Do not pair the survivors after discarding unnumbered endpoints."""
    root = _parse_xml(_source(_STRAIGHT, "abcde"))
    for i, mark in enumerate(root.iter("tied")):
        if i in removed:
            del mark.attrib["number"]
    xml = ET.tostring(root, encoding="unicode")
    with pytest.raises(RenderRejected, match="tie"):
        compare_mei_supplementary(xml, _mei(_UNISONS, ("a", "b"), ("c", "d")))
