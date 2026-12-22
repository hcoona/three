"""Trace printed heads, fingerings and metronomes through a page transform.

A trace establishes local signal, not human legibility or a unique reading.
Check the native export first. Only controls of the *same* SVG can be used.
"""

from __future__ import annotations

import hashlib
import io
import math
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image

from sheet_music_omr.musicxml_reverse import _parse_xml
from sheet_music_omr.synthetic import renderers
from sheet_music_omr.synthetic.degrade import on_white_paper
from sheet_music_omr.synthetic.fingering_ink import check_columns, head_sites
from sheet_music_omr.synthetic.renderers import RenderRejected

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from xml.etree.ElementTree import Element

    from sheet_music_omr.synthetic.degrade import Box, Displacement, PixelBox
    from sheet_music_omr.synthetic.fingering_ink import FingeringProbe, HeadSite

_MIN_PIXELS = 4
_MIN_CONTRAST = 64
_WHITE = 255
_MAX_HORIZONTAL_SPACES = 1.5
type _Points = tuple[np.ndarray, np.ndarray]


@dataclass(frozen=True, slots=True, eq=False)
class InkTrace:
    """Native sample centres for one printed cue.

    For tempo parts, note_id is the owning measure ID. A notehead has
    no digit, tempo part or notation kind. Head and digit samples are
    opaque; digit_pixels also covers antialiased paint from suppression.
    Extra notation probes retain their owner and cue type.
    """

    note_id: str
    digit: str | None
    foreground: _Points
    background: _Points
    tempo_part: str | None = None
    digit_pixels: _Points | None = None
    head_site: HeadSite | None = None
    notation_kind: str | None = None


def _rgb(png: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(png)) as im:
        return np.asarray(on_white_paper(im).convert("RGB"))


def _layers(
    page: renderers.RenderedPage, control: renderers.PrintControl
) -> tuple[np.ndarray, np.ndarray, dict[int, _Points], list[_Points]]:
    # All tags have zero blue. Suppressing red digits and yellow tempo
    # components must recover the red plane, including unrelated ink.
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
        msg = "Print control changed the page or a tagged mark overlaps ink"
        raise RenderRejected(msg)
    heads = (green == _WHITE) & (red == 0)
    digits = {}
    beats = []
    for y, x in _components(red > blue):
        codes = np.unique(
            green[y, x][(red[y, x] == _WHITE) & (blue[y, x] == 0)]
        )
        if len(codes) == 1 and int(codes[0]) == _WHITE:
            beats.append((y, x))
            continue
        if len(codes) != 1 or int(codes[0]) in digits:
            msg = "Merged or disconnected printed digits"
            raise RenderRejected(msg)
        digits[int(codes[0])] = (y, x)
    if set(digits) != set(range(1, len(control.fingers) + 1)):
        msg = "Missing or extra digit ink"
        raise RenderRejected(msg)
    return blue, heads, digits, beats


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
        digit_pixels=(x + 0.5, y + 0.5) if digit is not None else None,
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


def _tempo_points(components: list[_Points], box: Box) -> list[_Points]:
    # The beat anchors the group horizontally. The rate can overhang a bar.
    head, one, two, *numbers = sorted(
        components, key=lambda xy: int(xy[1].min())
    )
    top, bottom = sorted((one, two), key=lambda xy: int(xy[0].min()))
    if not (
        box[0] <= float(np.median(head[1] + 0.5)) < box[2]
        and head[1].max() < one[1].min()
        and two[1].min() <= one[1].max()
        and top[0].max() < bottom[0].min()
        and max(one[1].max(), two[1].max()) < numbers[0][1].min()
        and all(a[1].max() < b[1].min() for a, b in pairwise(numbers))
    ):
        msg = "Ambiguous metronome components"
        raise RenderRejected(msg)
    return [head, top, bottom, *numbers]


def _metronome(
    source: tuple[Element, ...],
    page: renderers.RenderedPage,
    control: renderers.PrintControl,
    components: list[_Points],
    paper: np.ndarray,
) -> dict[str, list[InkTrace]]:
    """Bind the beat, both equals strokes and each tempo digit."""
    first = page.geometry.systems[0].first_ordinal
    last = page.geometry.systems[-1].last_ordinal
    found = [
        (bar.attrib["id"], m, measure.box)
        for bar, measure in zip(
            source[first - 1 : last], page.geometry.measures, strict=True
        )
        for m in bar.findall("direction/direction-type/metronome")
    ]
    if not found and not components and control.beat is None:
        return {}
    if len(found) != 1 or control.beat is None:
        msg = "Missing or ambiguous metronome"
        raise RenderRejected(msg)
    ((bar_id, m, box),) = found
    group, unit, rate = control.beat
    if (
        group != bar_id
        or unit not in {"half", "quarter", "eighth"}
        or not rate.isascii()
        or not rate.isdecimal()
        or rate.startswith("0")
        or m.findtext("beat-unit") != unit
        or m.find("beat-unit-dot") is not None
        or m.findtext("per-minute") != rate
        or len(components) != 3 + len(rate)
    ):
        msg = "Metronome ink or source mismatch"
        raise RenderRejected(msg)
    sequence = _tempo_points(components, box)
    labels = [
        unit,
        "equals-top",
        "equals-bottom",
        *(f"bpm-{i}:{n}" for i, n in enumerate(rate)),
    ]
    traces = [
        replace(_trace(paper, points, bar_id, None), tempo_part=name)
        for points, name in zip(sequence, labels, strict=True)
    ]
    return {bar_id: traces}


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
    paper, heads, digits, beats = _layers(page, control)
    geometry = page.geometry
    index = renderers._SvgIndex()  # noqa: SLF001
    index.visit(
        _parse_xml(svg),
        renderers._IDENTITY,  # noqa: SLF001
        (geometry.width, geometry.height),
        root=True,
    )
    source = measure_index(encoded) if isinstance(encoded, str) else encoded
    tempo = _metronome(source, page, control, beats, paper)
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
            traces.extend(tempo.pop(bar.attrib["id"], ()))
            notes = {
                n.attrib["id"]: n
                for n in bar.findall("note")
                if n.find("pitch") is not None
            }
            sites = head_sites(bar, system.staff_space_px)
            for key, staff, box in _note_boxes(index, measure):
                note = notes.pop(key, None)
                if note is None or note.findtext("staff", "1") != staff:
                    msg = "Unexpected note ID or staff"
                    raise RenderRejected(msg)
                head = _head(paper, heads, box, key)
                traces.append(replace(head, head_site=sites[key]))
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
    if fingers or digits or tempo or heads.any():
        msg = "Unassigned notehead or digit"
        raise RenderRejected(msg)
    return tuple(result)


@dataclass(frozen=True, slots=True, repr=False)
class DigitRejection:
    """Private observation of a wrong or unreadable fingering, not a label.

    `pixels` holds the exact unmasked 8-bit grayscale patch in row-major
    order. `box` uses exclusive right and bottom edges in the checked image.
    The digest covers the entire white-backed grayscale frame, not a PNG.
    """

    note_id: str
    expected: str
    observed: str | None
    image_size: tuple[int, int]
    gray_sha256: str
    box: PixelBox
    pixels: bytes


def _check_digit(  # noqa: PLR0913
    gray: np.ndarray,
    ink: np.ndarray,
    paint: np.ndarray,
    digit: str,
    probe: FingeringProbe,
    *,
    note_id: str,
    on_digit_rejected: Callable[[DigitRejection], None] | None,
) -> None:
    if np.setdiff1d(ink, paint).size:
        msg = "Incomplete digit footprint"
        raise RenderRejected(msg)
    # Locate by the whole painted footprint, not just the black core.
    # Never mask by the proposed glyph or replace actual image pixels.
    y, x = np.divmod(paint, gray.shape[1])
    left, top = int(x.min()), int(y.min())
    right, bottom = int(x.max()) + 1, int(y.max()) + 1
    patch = gray[top:bottom, left:right]
    observed = probe.read(patch)
    if observed == digit:
        return
    if on_digit_rejected is not None:
        on_digit_rejected(
            DigitRejection(
                note_id=note_id,
                expected=digit,
                observed=observed,
                image_size=(gray.shape[1], gray.shape[0]),
                gray_sha256=hashlib.sha256(gray).hexdigest(),
                box=(left, top, right, bottom),
                pixels=patch.tobytes(),
            )
        )
    msg = (
        "Uncertain fingering shape"
        if observed is None
        else "Fingering shape differs from the label"
    )
    raise RenderRejected(msg)


def _contrast(
    mark: InkTrace, gray: np.ndarray, ink: np.ndarray, back: np.ndarray
) -> bool:
    if min(len(ink), len(back)) < _MIN_PIXELS:
        return False
    paper = float(np.median(gray.flat[back]))
    center = paper - np.median(gray.flat[ink])
    if mark.notation_kind not in ("stem", "staff"):
        return bool(center >= _MIN_CONTRAST)

    # Resampling spreads a hairline across adjacent pixels. Integrate its
    # signed cross section, still requiring ink at the projected center.
    y, x = np.divmod(ink, gray.shape[1])
    vertical = mark.notation_kind == "stem"
    axis, extent = (x, gray.shape[1]) if vertical else (y, gray.shape[0])
    if axis.min() == 0 or axis.max() >= extent - 1:
        msg = "Projected stroke profile clipped"
        raise RenderRejected(msg)
    stride = 1 if vertical else gray.shape[1]
    profile = sum(paper - gray.flat[ink + i] for i in (-stride, 0, stride))
    return bool(
        center >= _MIN_CONTRAST / 2 and np.median(profile) >= _MIN_CONTRAST
    )


def check_ink(  # noqa: PLR0913
    traces: Sequence[InkTrace],
    image: Image.Image,
    box: PixelBox,
    field: Displacement,
    *,
    fingerings: FingeringProbe | None = None,
    on_digit_rejected: Callable[[DigitRejection], None] | None = None,
) -> None:
    """Check contrast and optionally digit shape and column membership.

    Only shape mismatches or abstentions notify the optional private sink.
    Its return cannot release a rejected sample. Sink errors propagate.
    """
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
        if not _contrast(mark, gray, ink, back):
            msg = "Insufficient local ink contrast"
            raise RenderRejected(msg)
        if fingerings is not None and mark.digit is not None:
            if mark.digit_pixels is None:
                msg = "Missing digit footprint"
                raise RenderRejected(msg)
            paint = project(mark.digit_pixels, foreground=True)
            _check_digit(
                gray,
                ink,
                paint,
                mark.digit,
                fingerings,
                note_id=mark.note_id,
                on_digit_rejected=on_digit_rejected,
            )

    if fingerings is not None:
        check_columns(traces, field)
