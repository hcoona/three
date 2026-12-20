"""Trace Verovio noteheads and fingering ink through an actual page transform.

A trace establishes local signal, not human legibility or a unique reading.
Check the native export first. Only controls of the *same* SVG can be used.
"""

from __future__ import annotations

import io
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image

from sheet_music_omr.musicxml_reverse import _parse_xml
from sheet_music_omr.synthetic import renderers
from sheet_music_omr.synthetic.degrade import on_white_paper
from sheet_music_omr.synthetic.renderers import RenderRejected

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from xml.etree.ElementTree import Element

    from sheet_music_omr.synthetic.degrade import Box, Displacement, PixelBox

_MIN_PIXELS = 4
_MIN_CONTRAST = 64
_WHITE = 255
_MAX_HORIZONTAL_SPACES = 1.5
type _Points = tuple[np.ndarray, np.ndarray]


@dataclass(frozen=True, slots=True, eq=False)
class InkTrace:
    """Native pixel centres in page coordinates; digit is absent for a head."""

    note_id: str
    digit: str | None
    foreground: _Points
    background: _Points


def _rgb(png: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(png)) as im:
        return np.asarray(on_white_paper(im).convert("RGB"))


def _layers(
    page: renderers.RenderedPage, control: renderers.PrintControl
) -> tuple[np.ndarray, np.ndarray, dict[int, _Points]]:
    # Both tag colours have zero blue. Removing the red digits on plain
    # paper must recover exactly the red plane, including unrelated ink.
    native = _rgb(page.png)
    tag = _rgb(control.tagged)
    cut = _rgb(control.suppressed)
    red, green, blue = tag.transpose(2, 0, 1)
    if (
        native.shape[:2] != (page.geometry.height, page.geometry.width)
        or tag.shape != native.shape
        or cut.shape != native.shape
        or not (native == blue[..., None]).all()
        or not (cut == red[..., None]).all()
        or np.any(red < blue)
        or np.any(green < blue)
    ):
        msg = "Print control changed the page or a digit overlaps other ink"
        raise RenderRejected(msg)
    heads = (green == _WHITE) & (red == 0)
    digits = {}
    for y, x in _components(red > blue):
        codes = np.unique(
            green[y, x][(red[y, x] == _WHITE) & (blue[y, x] == 0)]
        )
        if len(codes) != 1 or int(codes[0]) in digits:
            msg = "Merged or disconnected printed digits"
            raise RenderRejected(msg)
        digits[int(codes[0])] = (y, x)
    if set(digits) != set(range(1, len(control.fingers) + 1)):
        msg = "Missing or extra digit ink"
        raise RenderRejected(msg)
    return blue, heads, digits


def _components(mask: np.ndarray) -> Iterator[_Points]:
    # This mask contains only the sparse digit ink, not a full page of notes.
    yy, xx = np.nonzero(mask)
    pending = set(zip(yy.tolist(), xx.tolist(), strict=True))
    while pending:
        points = [pending.pop()]
        for y, x in points:
            for row in range(y - 1, y + 2):
                for col in range(x - 1, x + 2):
                    if (row, col) in pending:
                        pending.remove((row, col))
                        points.append((row, col))
        rows, cols = np.asarray(points).T
        yield rows, cols


def _trace(
    paper: np.ndarray, points: _Points, note_id: str, digit: str | None
) -> InkTrace:
    y, x = points
    if len(y) < _MIN_PIXELS:
        msg = "Missing opaque mark"
        raise RenderRejected(msg)
    top, left = int(y.min()), int(x.min())
    bottom, right = int(y.max()) + 1, int(x.max()) + 1
    if (
        min(top, left) <= 0
        or bottom >= paper.shape[0]
        or right >= paper.shape[1]
    ):
        msg = "Mark on page edge"
        raise RenderRejected(msg)
    yy, xx = np.nonzero(
        paper[top - 1 : bottom + 1, left - 1 : right + 1] == _WHITE
    )
    core = paper[y, x] == 0
    return InkTrace(
        note_id,
        digit,
        (x[core] + 0.5, y[core] + 0.5),
        (xx + left - 0.5, yy + top - 0.5),
    )


def _note_boxes(
    index: renderers._SvgIndex, measure: Element
) -> Iterator[tuple[str, str, Box]]:
    staves = [e for e in measure if e.get("class") == "staff"]
    if len(staves) != 2:  # noqa: PLR2004
        msg = "Expected a grand staff"
        raise RenderRejected(msg)
    for staff, node in enumerate(staves, 1):
        for note in node.iter():
            if note.get("class") != "note":
                continue
            boxes = [b for b in note if b.get("class") == "note bounding-box"]
            heads = [e for e in note if e.get("class") == "notehead"]
            if len(heads) != 1 or len(boxes) != 1 or len(boxes[0]) != 1:
                msg = "Missing or ambiguous notehead"
                raise RenderRejected(msg)
            rect = boxes[0]
            yield (
                note.get("id", ""),
                str(staff),
                renderers._rect_box(  # noqa: SLF001
                    rect[0], index.matrices[rect]
                ),
            )


def _head(
    paper: np.ndarray, heads: np.ndarray, box: Box, note_id: str
) -> InkTrace:
    a, b, c, d = box
    if not (0 <= a < c <= heads.shape[1] and 0 <= b < d <= heads.shape[0]):
        msg = "Invalid notehead bounds"
        raise RenderRejected(msg)
    left, top = math.floor(a), math.floor(b)
    region = heads[top : math.ceil(d), left : math.ceil(c)]
    y, x = np.nonzero(region)
    # Two events cannot both take credit for one painted head.
    region[:] = False
    return _trace(paper, (y + top, x + left), note_id, None)


def _finger(
    finger: list[Element],
    observed: tuple[int, str, str] | None,
    staff: str,
) -> tuple[int, str]:
    if (
        observed is None
        or len(finger) != 1
        or observed[1] != staff
        or observed[2] != finger[0].text
        or observed[2] not in {"1", "2", "3", "4", "5"}
    ):
        msg = "Printed digit does not match its source note"
        raise RenderRejected(msg)
    return observed[0], observed[2]


def measure_index(encoded: str) -> tuple[Element, ...]:
    """Index the labeled renderer input once, in source ordinal order."""
    return tuple(_parse_xml(encoded).findall("part/measure"))


def trace_page(
    encoded: str | tuple[Element, ...],
    svg: str,
    page: renderers.RenderedPage,
    control: renderers.PrintControl,
) -> tuple[tuple[InkTrace, ...], ...]:
    """Reconcile source events, drawing identities and paint on this page."""
    paper, heads, digits = _layers(page, control)
    geometry = page.geometry
    index = renderers._SvgIndex()  # noqa: SLF001
    index.visit(
        _parse_xml(svg),
        renderers._IDENTITY,  # noqa: SLF001
        (geometry.width, geometry.height),
        root=True,
    )
    source = measure_index(encoded) if isinstance(encoded, str) else encoded
    fingers = {
        key: (tag, staff, value)
        for tag, (key, staff, value) in enumerate(control.fingers, 1)
    }
    result = []
    for system, (_, measures) in zip(
        geometry.systems, index.systems, strict=True
    ):
        expected = range(system.first_ordinal, system.last_ordinal + 1)
        traces = []
        for ordinal, measure in zip(expected, measures, strict=True):
            bar = source[ordinal - 1]
            if bar.get("id") != measure.get("id"):
                msg = "Incorrect system measure"
                raise RenderRejected(msg)
            notes = {
                n.attrib["id"]: n
                for n in bar.findall("note")
                if n.find("pitch") is not None
            }
            for key, staff, box in _note_boxes(index, measure):
                note = notes.pop(key, None)
                if note is None or note.findtext("staff", "1") != staff:
                    msg = "Unexpected note ID or staff"
                    raise RenderRejected(msg)
                traces.append(_head(paper, heads, box, key))
                finger = note.findall("notations/technical/fingering")
                if not finger:
                    continue
                tag, digit = _finger(finger, fingers.pop(key, None), staff)
                y, x = digits.pop(tag)
                gap = abs(float(np.median(x + 0.5)) - (box[0] + box[2]) / 2)
                if gap > _MAX_HORIZONTAL_SPACES * system.staff_space_px:
                    msg = "Displaced fingering"
                    raise RenderRejected(msg)
                traces.append(_trace(paper, (y, x), key, digit))
            if notes:
                msg = "Source notes missing from engraving"
                raise RenderRejected(msg)
        result.append(tuple(traces))
    if fingers or digits or heads.any():
        msg = "Unassigned notehead or digit"
        raise RenderRejected(msg)
    return tuple(result)


def check_ink(
    traces: Sequence[InkTrace],
    image: Image.Image,
    box: PixelBox,
    field: Displacement,
) -> None:
    """Check local contrast at the projected native pixel centres."""
    gray = np.asarray(on_white_paper(image).convert("L"))
    left, top, right, bottom = box

    if not (
        0 <= left < right <= field.width and 0 <= top < bottom <= field.height
    ):
        msg = "Invalid image projection"
        raise RenderRejected(msg)

    def project(points: _Points, *, foreground: bool) -> np.ndarray:
        x, y = field.forward(*points)
        inside = (x >= left) & (x < right) & (y >= top) & (y < bottom)
        if foreground and not inside.all():
            msg = "Projected mark clipped"
            raise RenderRejected(msg)
        # A cropped white margin is not lost ink. Drop exterior references
        # before integer conversion so they cannot alias a pixel in the crop.
        if not foreground:
            x, y = x[inside], y[inside]
        xx = ((x - left) * (image.width / (right - left))).astype(int)
        yy = ((y - top) * (image.height / (bottom - top))).astype(int)
        return np.unique(yy * image.width + xx)

    for mark in traces:
        ink = project(mark.foreground, foreground=True)
        back = np.setdiff1d(project(mark.background, foreground=False), ink)
        if min(len(ink), len(back)) < _MIN_PIXELS or (
            np.median(gray.flat[back]) - np.median(gray.flat[ink])
            < _MIN_CONTRAST
        ):
            msg = "Insufficient local ink contrast"
            raise RenderRejected(msg)
