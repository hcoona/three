"""Reconcile written note cues with one verified Verovio page.

The input is the validated full, ID-labeled MusicXML with fixed clefs and
the renderer gate's drawing, not an arbitrary SVG or a scan to recognize.
These checks concern written positions and signs, not sounding pitch.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING

import numpy as np

from sheet_music_omr.musicxml_reverse import _parse_xml
from sheet_music_omr.synthetic import note_rhythm
from sheet_music_omr.synthetic import renderers as rr
from sheet_music_omr.synthetic.note_paint import NoteInk
from sheet_music_omr.synthetic.note_scene import Drawing, children, groups, one
from sheet_music_omr.synthetic.renderers import RenderRejected

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

    from sheet_music_omr.synthetic.degrade import Box
    from sheet_music_omr.synthetic.ink import InkTrace

# SMuFL references from the pinned renderer. The origin of a notehead or
# accidental is at the written staff position, not necessarily its box centre.
_CLEFS = {"G": ("E050", 32), "C": ("E05C", 28), "F": ("E062", 24)}
_SIGNS = {
    "flat": "E260",
    "natural": "E261",
    "sharp": "E262",
    "double-sharp": "E263",
    "flat-flat": "E264",
}
_STEPS = "CDEFGAB"
_HEADS = {"whole": "E0A2", "half": "E0A3"}
_LINES = 5


@dataclass(frozen=True, slots=True)
class _Clef:
    glyph: str
    line: int
    bottom_step: int


def _clef(bar: Element, staff: str) -> _Clef:
    node = one(
        [
            c
            for c in bar.findall("attributes/clef")
            if c.get("number", "1") == staff
        ],
        "opening clef",
    )
    sign = node.findtext("sign", "")
    line = int(node.findtext("line", "0"))
    if (
        sign not in _CLEFS
        or not 1 <= line <= _LINES
        or node.findtext("clef-octave-change", "0") != "0"
    ):
        msg = "Unsupported written clef"
        raise RenderRejected(msg)
    glyph, ref = _CLEFS[sign]
    return _Clef(glyph, line, ref - 2 * (line - 1))


def _header(
    scene: Drawing, staff: Element, clef: _Clef, fifths: int, owner: str
) -> None:
    symbol = one(groups(staff, "clef"), "printed clef")
    _, y = scene.glyph(symbol, clef.glyph)
    scene.align(y, scene.bottom - (clef.line - 1) * scene.space, "clef")
    scene.paint.add("clef", owner, scene.box(symbol))
    keys = groups(staff, "keySig")
    if not fifths and not keys:
        return
    group = one(keys, "key signature")
    signs = groups(group, "keyAccid")
    if len(signs) != abs(fifths):
        msg = "Incorrect key signature count"
        raise RenderRejected(msg)
    if not signs:
        return
    # A signature sign isn't a fresh accidental on the next note.
    steps = "FCGDAEB" if fifths > 0 else "BEADGCF"
    code = "E262" if fifths > 0 else "E260"
    left, top, right, bottom = scene.box(group)
    columns = [left]
    for i, node in enumerate(signs):
        x, y = scene.glyph(node, code)
        level = round(2 * (scene.bottom - y) / scene.space)
        scene.align(y, scene.bottom - level * scene.space / 2, "key sign")
        if _STEPS[(clef.bottom_step + level) % 7] != steps[i]:
            msg = "Incorrect key signature position"
            raise RenderRejected(msg)
        if i:
            columns.append(x)
    # A surviving sign cannot stand in for the rest of the signature.
    columns.append(right)
    for a, b in pairwise(columns):
        scene.paint.add("key", owner, (a, top, b, bottom))


def _accidental(
    scene: Drawing, node: Element, note: Element, left: float, y: float
) -> None:
    signs = [g for g in groups(node, "accid") if children(g, "use")]
    expected = note.findtext("accidental")
    if expected is None and not signs:
        return
    if expected not in _SIGNS:
        msg = "Unexpected or unsupported explicit accidental"
        raise RenderRejected(msg)
    sign = one(signs, "printed accidental")
    x, level = scene.glyph(sign, _SIGNS[expected])
    scene.align(level, y, "accidental")
    if not 0 < left - x < 6 * scene.space:
        msg = "Detached accidental"
        raise RenderRejected(msg)
    scene.paint.add("accidental", note.attrib["id"], scene.box(sign))


def _pitch(
    scene: Drawing, node: Element, note: Element, clef: _Clef, head: InkTrace
) -> Box:
    step = _STEPS.index(note.findtext("pitch/step", ""))
    pitch = int(note.findtext("pitch/octave", "")) * 7 + step
    expected = scene.bottom - (pitch - clef.bottom_step) * scene.space / 2
    duration = note.findtext("type", "")
    symbol = one(groups(node, "notehead"), "notehead")
    _, y = scene.glyph(symbol, _HEADS.get(duration, "E0A4"))
    scene.align(y, expected, "written pitch")
    box = scene.box(node)
    left, top, _, bottom = box
    scene.align((top + bottom) / 2, expected, "head box")
    if not head.foreground[1].size:
        msg = "Empty notehead"
        raise RenderRejected(msg)
    scene.align(float(np.median(head.foreground[1])), expected, "painted head")
    if duration in _HEADS:
        scene.paint.open_head(head, box)
    _accidental(scene, node, note, left, y)
    return box


def _columns(staff: Element) -> dict[str, Element]:
    owners = {}
    for group in staff.iter():
        if group.get("class") == "chord":
            for node in groups(group, "note"):
                owners[node.attrib["id"]] = group
    return owners


def _events(notes: list[Element]) -> list[list[Element]]:
    result: list[list[Element]] = []
    for node in notes:
        if node.find("chord") is None:
            result.append([])
        if not result:
            msg = "Missing first chord member"
            raise RenderRejected(msg)
        result[-1].append(node)
    return result


def _attack(
    scene: Drawing,
    column: Element,
    members: list[Element],
    clef: _Clef,
    heads: dict[str, InkTrace],
) -> note_rhythm.Stem | None:
    nodes = (
        groups(column, "note") if column.get("class") == "chord" else [column]
    )
    if [n.get("id") for n in nodes] != [m.get("id") for m in members]:
        msg = "Printed chord membership mismatch"
        raise RenderRejected(msg)
    boxes = [
        _pitch(scene, node, member, clef, heads.pop(member.attrib["id"]))
        for node, member in zip(nodes, members, strict=True)
    ]
    return note_rhythm.rhythm(scene, column, members[0], boxes)


def _staff(
    scene: Drawing,
    staff: Element,
    notes: list[Element],
    clef: _Clef,
    heads: dict[str, InkTrace],
) -> None:
    drawn = [
        e for e in staff.iter() if e.get("class") in ("note", "rest", "mRest")
    ]
    events = {e.attrib["id"]: e for e in drawn}
    if len(events) != len(drawn):
        msg = "Repeated printed event ID"
        raise RenderRejected(msg)
    owners = _columns(staff)
    ends = {}
    last: dict[str, float] = {}
    for members in _events(notes):
        first = members[0]
        key = first.attrib["id"]
        event = events.pop(key)
        if first.find("rest") is not None:
            note_rhythm.rest(scene, event, first)
        else:
            for member in members[1:]:
                events.pop(member.attrib["id"])
            column = owners.get(key, event)
            if stem := _attack(scene, column, members, clef, heads):
                ends[key] = stem
        voice = first.findtext("voice", "1")
        left, _, right, _ = scene.box(event)
        x = (left + right) / 2
        if voice in last and x <= last[voice]:
            msg = "Printed events out of voice order"
            raise RenderRejected(msg)
        last[voice] = x
    if events:
        msg = "Unexpected printed notes or rests"
        raise RenderRejected(msg)
    note_rhythm.beams(scene, staff, notes, ends)


@dataclass(frozen=True, slots=True)
class _Page:
    index: rr._SvgIndex
    paint: NoteInk
    clefs: list[_Clef]


def _bar(
    page: _Page,
    measure: Element,
    source: Element,
    heads: dict[str, InkTrace],
    key: int | None,
) -> None:
    index, paint, clefs = page.index, page.paint, page.clefs
    staves = groups(measure, "staff")
    boxes, spaces = rr._staff_geometry(index, measure)  # noqa: SLF001
    if len(boxes) != len(clefs) or len(staves) != len(clefs):
        msg = "Expected two five-line staves"
        raise RenderRejected(msg)
    for n, (staff, box, clef) in enumerate(
        zip(staves, boxes, clefs, strict=True), 1
    ):
        owner = f"{source.attrib['id']}:{n}"
        left, top, right, bottom = box
        space = (bottom - top) / 4
        if space <= 0 or any(abs(s - space) > 0.05 * space for s in spaces):
            msg = "Irregular staff spacing"
            raise RenderRejected(msg)
        scene = Drawing(index, paint, space, bottom)
        for line in range(_LINES):
            paint.staff_line(owner, left, right, top + line * space)
        if key is not None:
            _header(scene, staff, clef, key, owner)
        elif groups(staff, "clef") or groups(staff, "keySig"):
            msg = "Unsupported in-system clef or key restatement"
            raise RenderRejected(msg)
        notes = [
            m
            for m in source.findall("note")
            if m.findtext("staff", "1") == str(n)
        ]
        _staff(scene, staff, notes, clef, heads)


def _systems(
    context: _Page,
    source: tuple[Element, ...],
    systems: tuple[rr.RenderedSystem, ...],
    marks: tuple[tuple[InkTrace, ...], ...],
) -> tuple[tuple[InkTrace, ...], ...]:
    result = []
    fifths = 0
    keys = []
    for i, bar in enumerate(source):
        if i and bar.find("attributes/clef") is not None:
            msg = "Unsupported clef change"
            raise RenderRejected(msg)
        fifths = int(bar.findtext("attributes/key/fifths", str(fifths)))
        keys.append(fifths)
    for system, (_, bars), row in zip(
        systems, context.index.systems, marks, strict=True
    ):
        heads = {h.note_id: h for h in row if h.head_site is not None}
        ordinals = range(system.first_ordinal, system.last_ordinal + 1)
        for n, node in zip(ordinals, bars, strict=True):
            origin = source[n - 1]
            if origin.get("id") != node.get("id"):
                msg = "Note cue measure mismatch"
                raise RenderRejected(msg)
            opening = n == system.first_ordinal
            if not opening and keys[n - 1] != keys[n - 2]:
                msg = "Unsupported in-system key change"
                raise RenderRejected(msg)
            _bar(context, node, origin, heads, keys[n - 1] if opening else None)
        if heads or not context.paint.traces:
            msg = "Incomplete head coverage"
            raise RenderRejected(msg)
        result.append((*row, *context.paint.traces))
        context.paint.traces.clear()
    return tuple(result)


def trace_notes(
    source: tuple[Element, ...],
    svg: str,
    page: rr.RenderedPage,
    control: rr.PrintControl,
    marks: tuple[tuple[InkTrace, ...], ...],
) -> tuple[tuple[InkTrace, ...], ...]:
    """Add per-system witnesses after the native and head gates.

    This subset requires fixed ordinary clefs. It checks the repeated key
    at system openings. Do not infer tuplets, ties or the playing pitch
    from a successful check of the written heads and their duration cues.
    """
    if control.notes is None:
        msg = "Missing note controls"
        raise RenderRejected(msg)
    paint = NoteInk(page.png, control.notes)
    g = page.geometry
    index = rr._SvgIndex()  # noqa: SLF001
    index.visit(_parse_xml(svg), rr._IDENTITY, (g.width, g.height), root=True)  # noqa: SLF001
    try:
        clefs = [_clef(source[0], staff) for staff in ("1", "2")]
        return _systems(_Page(index, paint, clefs), source, g.systems, marks)
    except RenderRejected:
        raise
    except (KeyError, IndexError, ValueError, TypeError) as exc:
        msg = "Invalid printed note geometry or identity"
        raise RenderRejected(msg) from exc
