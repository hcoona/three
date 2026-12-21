"""Visible note durations and beam links in an ID-bound Verovio staff."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING

from sheet_music_omr.synthetic.note_scene import (
    children,
    groups,
    one,
)
from sheet_music_omr.synthetic.renderers import RenderRejected

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

    from sheet_music_omr.synthetic.degrade import Box
    from sheet_music_omr.synthetic.note_scene import Drawing

_TYPES: tuple[str, ...] = (
    "whole",
    "half",
    "quarter",
    "eighth",
    "16th",
    "32nd",
    "64th",
    "128th",
)
_RESTS: dict[str, str] = dict(
    zip(_TYPES, (f"E4E{v:X}" for v in range(3, 11)), strict=True)
)
_STEM = re.compile(r"M(-?\d+) (-?\d+) L(-?\d+) (-?\d+)")
_QUAD = 4


@dataclass(frozen=True, slots=True)
class Stem:
    """The end of an actual drawn stem, independent of beam declarations."""

    key: str
    x: float
    y: float
    up: bool
    near_head: float


def _flag(scene: Drawing, node: Element, end: Stem, levels: int) -> None:
    flags = groups(node, "flag")
    if levels:
        flag = one(flags, "flag")
        code = 0xE240 + 2 * (levels - 1) + int(not end.up)
        x, y = scene.glyph(flag, f"{code:X}")
        scene.align(y, end.y, "flag")
        scene.align(x, end.x, "flag")
        scene.paint.add("flag", end.key, scene.box(flag))
    elif flags:
        msg = "Extra flag on a long or beamed note"
        raise RenderRejected(msg)


def _dots(
    scene: Drawing, drawing: Element, note: Element, heads: list[Box]
) -> None:
    # A dotted chord may share a column of dots. Count horizontal positions,
    # not the total number of dots on all the members.
    expected = len(note.findall("dot"))
    containers = groups(drawing, "dots")
    if not containers and not expected:
        return
    dots = one(containers, "augmentation dots")
    xs = []
    for e in children(dots, "ellipse"):
        x, y = float(e.attrib["cx"]), float(e.attrib["cy"])
        dx, dy = float(e.attrib["rx"]), float(e.attrib["ry"])
        cx, cy = scene.point(e, x, y)
        if not any(
            cx > (a + c) / 2 and abs(cy - (b + d) / 2) <= scene.space
            for a, b, c, d in heads
        ):
            msg = "Detached augmentation dot"
            raise RenderRejected(msg)
        xs.append(cx)
        box = (*scene.point(e, x - dx, y - dy), *scene.point(e, x + dx, y + dy))
        scene.paint.add("dot", note.attrib["id"], box)
    columns = bool(xs) + sum(
        b - a > scene.space / 4 for a, b in pairwise(sorted(xs))
    )
    if not columns or columns != expected:
        msg = "Incorrect augmentation dot count"
        raise RenderRejected(msg)


def rest(scene: Drawing, drawing: Element, note: Element) -> None:
    """Check a visible ordinary rest; a measure rest uses a whole-rest glyph."""
    full = note.find("rest[@measure='yes']") is not None
    if drawing.get("class") != ("mRest" if full else "rest"):
        msg = "Wrong rest identity"
        raise RenderRejected(msg)
    duration = "whole" if full else note.findtext("type", "")
    scene.glyph(drawing, _RESTS.get(duration, ""))
    box = scene.box(drawing)
    scene.paint.add("rest", note.attrib["id"], box)
    _dots(scene, drawing, note, [box])


def _stem(
    scene: Drawing, node: Element, note: Element, heads: list[Box]
) -> Stem:
    path = one(children(node, "path"), "stem path")
    match = _STEM.fullmatch(path.get("d", ""))
    if match is None:
        msg = "Unsupported stem path"
        raise RenderRejected(msg)
    a, b, c, d = map(float, match.groups())
    x, y = scene.point(path, a, b)
    tip, end = scene.point(path, c, d)
    up = end < y
    if note.findtext("stem") != ("up" if up else "down"):
        msg = "Incorrect or unstated stem direction"
        raise RenderRejected(msg)
    space = scene.space
    edge = max if up else min
    scene.align(tip, x, "stem")
    if any(min(abs(x - lft), abs(x - r)) > space / 3 for lft, _, r, _ in heads):
        msg = "Stem does not join the indicated heads"
        raise RenderRejected(msg)
    ys = [(top + bottom) / 2 for _, top, _, bottom in heads]
    if abs(y - edge(ys)) > space / 3 or (
        end > min(ys) - space / 2 if up else end < max(ys) + space / 2
    ):
        msg = "Incorrect stem extent"
        raise RenderRejected(msg)
    # Sample the shaft clear of the head and the attachment at the tip.
    lo, hi = sorted((end, min(ys) if up else max(ys)))
    pad = min((hi - lo) / 4, space / 2)
    scene.paint.add(
        "stem", note.attrib["id"], (x - 1, lo + pad, x + 1, hi - pad), line=True
    )
    return Stem(note.attrib["id"], tip, end, up, min(ys) if up else max(ys))


def rhythm(
    scene: Drawing, drawing: Element, note: Element, heads: list[Box]
) -> Stem | None:
    """Check one note or chord's shared stem, dots and tail."""
    _dots(scene, drawing, note, heads)
    stems = groups(drawing, "stem")
    duration = note.findtext("type", "")
    if duration not in _TYPES:
        msg = "Unsupported note duration"
        raise RenderRejected(msg)
    if duration == "whole":
        if stems or note.find("stem") is not None:
            msg = "Unexpected whole-note stem"
            raise RenderRejected(msg)
        return None
    node = one(stems, "note stem")
    end = _stem(scene, node, note, heads)
    levels = max(0, _TYPES.index(duration) - _TYPES.index("quarter"))
    beams = note.findall("beam")
    if beams and len(beams) != levels:
        msg = "Incorrect beam levels for duration"
        raise RenderRejected(msg)
    _flag(scene, node, end, 0 if beams else levels)
    return end


def _expected(notes: list[Element]) -> Counter[tuple[str, str]]:
    links: Counter[tuple[str, str]] = Counter()
    open_ends: dict[tuple[str, str], str] = {}
    for note in notes:
        for beam in note.findall("beam"):
            key = note.findtext("voice", "1"), beam.get("number", "1")
            owner = note.attrib["id"]
            if beam.text in ("continue", "end") and key in open_ends:
                links[open_ends.pop(key), owner] += 1
            elif beam.text != "begin" or key in open_ends:
                msg = "Unsupported beam boundary"
                raise RenderRejected(msg)
            if beam.text != "end":
                open_ends[key] = owner
    if open_ends:
        msg = "Open beam at the measure boundary"
        raise RenderRejected(msg)
    return links


def _join(
    stem: Stem,
    center: float,
    half: float,
    space: float,
    bands: list[tuple[float, float]],
) -> None:
    # Measure inward from the stem tip. Equal horizontal spans can describe
    # a stack of beams, a repeated polygon or a strip floating off the stem.
    distance = (center - stem.y) * (1 if stem.up else -1)
    low, high = distance - half, distance + half
    if not bands:
        if abs(distance) > space / 3:
            msg = "Detached primary beam"
            raise RenderRejected(msg)
    elif (
        low <= 0
        or high >= abs(stem.near_head - stem.y)
        or any(a <= high and low <= b for a, b in bands)
    ):
        msg = "Detached or overlapping secondary beam"
        raise RenderRejected(msg)
    bands.append((low, high))


def _strip(
    scene: Drawing,
    polygon: Element,
    stems: list[Stem],
    bands: dict[str, list[tuple[float, float]]],
) -> list[tuple[str, str]]:
    pairs = polygon.get("points", "").split()
    if len(pairs) != _QUAD:
        msg = "Unsupported beam polygon"
        raise RenderRejected(msg)
    points = [scene.point(polygon, *map(float, v.split(","))) for v in pairs]
    (lft, a), (right, b), (x2, c), (x3, d) = points
    space = scene.space
    if (
        lft >= right
        or x2 != right
        or x3 != lft
        or not 0.3 * space < abs(d - a) < 0.7 * space
        or not 0.3 * space < abs(c - b) < 0.7 * space
    ):
        msg = "Invalid beam shape"
        raise RenderRejected(msg)
    members = [s for s in stems if lft <= s.x <= right]
    if len(members) < 2:  # noqa: PLR2004
        msg = "Beam does not span two stems"
        raise RenderRejected(msg)
    scene.align(lft, members[0].x, "beam start")
    scene.align(right, members[-1].x, "beam end")

    def center(x: float) -> float:
        slope = ((b + c) - (a + d)) / (2 * (right - lft))
        return (a + d) / 2 + (x - lft) * slope

    primary = not bands
    if primary and len(stems) != len(members):
        msg = "Detached primary beam"
        raise RenderRejected(msg)
    for stem in members:
        ratio = (stem.x - lft) / (right - lft)
        half = abs((d - a) + ratio * ((c - b) - (d - a))) / 2
        _join(stem, center(stem.x), half, space, bands.setdefault(stem.key, []))
    result = []
    for u, v in pairwise(members):
        if v.x - u.x < space / 2:
            msg = "Ambiguous beamed stems"
            raise RenderRejected(msg)
        # Use an interior patch on this actual strip, never the stems.
        mid = (u.x + v.x) / 2
        dx = min(space / 2, (v.x - u.x) / 4)
        y = center(mid)
        scene.paint.add(
            "beam",
            f"{u.key}:{v.key}",
            (mid - dx, y - space / 5, mid + dx, y + space / 5),
            line=True,
        )
        result.append((u.key, v.key))
    return result


def beams(
    scene: Drawing, staff: Element, notes: list[Element], ends: dict[str, Stem]
) -> None:
    """Match every adjacent pair's multiplicity, not just the beam total."""
    actual: Counter[tuple[str, str]] = Counter()
    for group in staff.iter():
        if group.get("class") != "beam":
            continue
        members = [
            ends[key]
            for node in group.iter()
            if (key := node.get("id", "")) in ends
        ]
        strips = children(group, "polygon")
        if not strips or not members:
            msg = "Empty beam group"
            raise RenderRejected(msg)
        bands: dict[str, list[tuple[float, float]]] = {}
        for polygon in strips:
            actual.update(_strip(scene, polygon, members, bands))
    if actual != _expected(notes):
        msg = "Printed beam links differ from the label"
        raise RenderRejected(msg)
