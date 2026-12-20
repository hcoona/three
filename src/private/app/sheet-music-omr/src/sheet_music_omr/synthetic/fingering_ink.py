"""Check known Verovio fingering sites, not arbitrary text on a page.

Read the unmasked image patch without a proposed answer. Separately check
whether the observed column and stack support the claimed note assignment.
The projection only covers the controlled, vertically stacked subset.
"""

from __future__ import annotations

import io
import math
from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from sheet_music_omr.synthetic.renderers import RenderRejected
from sheet_music_omr.synthetic.verovio_worker import FontError, fingering_font

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path
    from xml.etree.ElementTree import Element

    from sheet_music_omr.synthetic.degrade import Displacement
    from sheet_music_omr.synthetic.ink import InkTrace

_DIGITS = "12345"
_DARK = 165
_MIN_PIXELS = 4
_MIN_HEIGHT = 3
_MIN_SIMILARITY = 0.82
_MIN_LEAD = 0.035


def _unit(gray: np.ndarray) -> np.ndarray | None:
    y, x = np.nonzero(gray < _DARK)
    if (
        len(x) < _MIN_PIXELS
        or x.min() == x.max()
        or len(np.unique(y)) < _MIN_HEIGHT
    ):
        return None
    tight = gray[y.min() : y.max() + 1, x.min() : x.max() + 1]
    patch = Image.fromarray(tight).resize((24, 32), Image.Resampling.BILINEAR)
    ink = 255 - np.asarray(patch, dtype=np.float64).ravel()
    ink = np.clip((ink - 18) / 207, 0, 1)
    norm = np.linalg.norm(ink)
    return ink / norm if norm else None


def _templates(data: bytes) -> np.ndarray:
    font = ImageFont.truetype(io.BytesIO(data), size=120)
    vectors = []
    for digit in _DIGITS:
        tile = Image.new("L", (240, 240), 255)
        ImageDraw.Draw(tile).text((60, 40), digit, font=font, fill=0)
        vector = _unit(np.asarray(tile))
        if vector is None:
            msg = "Missing fingering template"
            raise FontError(msg)
        vectors.append(vector)
    return np.stack(vectors)


def _winner(scores: np.ndarray) -> str | None:
    first, second = np.argsort(-scores)[:2]
    if (
        scores[first] >= _MIN_SIMILARITY
        and scores[first] - scores[second] >= _MIN_LEAD
    ):
        return _DIGITS[first]
    return None


class FingeringProbe:
    """Compare an indicated digit to five independent Pillow renderings."""

    def __init__(self, text_fonts: Path) -> None:
        """Draw the references once using verified font bytes."""
        self._references = _templates(fingering_font(text_fonts))

    def read(self, gray: np.ndarray) -> str | None:
        """Read a grayscale patch without knowing the target digit."""
        vector = _unit(gray)
        if vector is None:
            return None
        return _winner(self._references @ vector)


@dataclass(frozen=True, slots=True)
class HeadSite:
    """Source membership in low-to-high pitch order, not printed digit order."""

    staff: str
    column: str
    member: int
    space: float
    digit: str | None
    side: str | None


def head_sites(measure: Element, space: float) -> dict[str, HeadSite]:
    """Index the validated, ID-labeled MusicXML before walking SVG order."""
    result = {}
    column = ""
    member = 0
    for note in measure.findall("note"):
        if note.find("pitch") is None:
            continue
        key = note.attrib["id"]
        if note.find("chord") is None:
            column, member = key, 0
        else:
            member += 1
        finger = note.find("notations/technical/fingering")
        result[key] = HeadSite(
            note.findtext("staff", "1"),
            column,
            member,
            space,
            finger.text if finger is not None else None,
            finger.get("placement") if finger is not None else None,
        )
    return result


@dataclass(frozen=True, slots=True)
class _Head:
    key: str
    site: HeadSite
    x: float
    y: float


def _center(mark: InkTrace, field: Displacement) -> tuple[float, float]:
    # Compare before the final axis-aligned resize, in displaced page units.
    x, y = field.forward(*mark.foreground)
    return float((x.min() + x.max()) / 2), float((y.min() + y.max()) / 2)


def _side(
    column: list[_Head],
    head: _Head,
    xy: tuple[float, float],
    rivals: list[_Head],
) -> str:
    x, y = xy
    space = head.site.space
    gap = abs(x - head.x)
    if gap >= 0.90 * space or any(
        candidate.site.column != head.site.column
        and abs(candidate.x - x) <= gap + 0.35 * space
        for candidate in rivals
    ):
        msg = "Ambiguous or displaced fingering column"
        raise RenderRejected(msg)
    if y < column[-1].y - 0.50 * space:
        side = "above"
    elif y > column[0].y + 0.50 * space:
        side = "below"
    else:
        msg = "Fingering is not outside the stack"
        raise RenderRejected(msg)
    if head.site.side not in (None, side):
        msg = "Fingering printed on the wrong side"
        raise RenderRejected(msg)
    return side


def _check_stack(
    column: list[_Head],
    digits: dict[str, tuple[float, float]],
    staff: list[_Head],
) -> None:
    column.sort(key=lambda head: head.site.member)
    space = column[0].site.space
    xs = [head.x for head in column]
    if any(
        h.site.member != i or h.site.staff != column[0].site.staff
        for i, h in enumerate(column)
    ):
        msg = "Inconsistent fingering column members"
        raise RenderRejected(msg)
    if (
        not math.isfinite(space)
        or space <= 0
        or max(xs) - min(xs) > 0.40 * space
        or any(a.y - b.y <= 0.35 * space for a, b in pairwise(column))
    ):
        msg = "Unresolved fingering head order"
        raise RenderRejected(msg)
    sides: dict[str, list[tuple[float, str]]] = defaultdict(list)
    for head in column:
        if head.key in digits:
            xy = digits[head.key]
            side = _side(column, head, xy, staff)
            sides[side].append((xy[1], head.key))
    # A partial column cannot skip an outer head on its printed side.
    for side, marks in sides.items():
        marks.sort(reverse=side == "below")
        order = column if side == "below" else column[::-1]
        if any(
            abs(a[0] - b[0]) <= 0.55 * space for a, b in pairwise(marks)
        ) or any(key != order[i].key for i, (_, key) in enumerate(marks)):
            msg = "Incorrect or ambiguous fingering stack order"
            raise RenderRejected(msg)


def _locations(
    traces: Sequence[InkTrace], field: Displacement
) -> tuple[dict[str, _Head], dict[str, tuple[float, float]]]:
    heads: dict[str, _Head] = {}
    digits: dict[str, tuple[float, float]] = {}
    seen = {}
    for mark in traces:
        if mark.tempo_part is not None or mark.notation_kind is not None:
            if mark.digit is not None or mark.head_site is not None:
                msg = "Conflicting metronome and fingering evidence"
                raise RenderRejected(msg)
            continue
        key = mark.note_id
        if mark.digit is not None:
            if key in digits:
                msg = "Repeated fingering trace"
                raise RenderRejected(msg)
            digits[key] = _center(mark, field)
            seen[key] = mark.digit
        else:
            if mark.head_site is None or key in heads:
                msg = "Missing or duplicate head evidence"
                raise RenderRejected(msg)
            heads[key] = _Head(key, mark.head_site, *_center(mark, field))
    if seen != {k: h.site.digit for k, h in heads.items() if h.site.digit}:
        msg = "Fingering traces do not match the source heads"
        raise RenderRejected(msg)
    return heads, digits


def check_columns(traces: Sequence[InkTrace], field: Displacement) -> None:
    """Check physical column, side and ownership, including unmarked rivals."""
    heads, digits = _locations(traces, field)
    by_staff: dict[str, list[_Head]] = defaultdict(list)
    columns: dict[str, list[_Head]] = defaultdict(list)
    for head in heads.values():
        by_staff[head.site.staff].append(head)
        columns[head.site.column].append(head)
    for column in columns.values():
        if any(h.key in digits for h in column):
            _check_stack(column, digits, by_staff[column[0].site.staff])
