"""Local ink witnesses for the optional Verovio note checks."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from sheet_music_omr.synthetic.ink import InkTrace, _rgb
from sheet_music_omr.synthetic.renderers import RenderRejected

if TYPE_CHECKING:
    from sheet_music_omr.synthetic.degrade import Box
    from sheet_music_omr.synthetic.renderers import NotePaint

_MIN_CHANGE = 96
_MIN_SAMPLES = 4
_WHITE = 255


def _bounds(box: Box, paper: np.ndarray) -> tuple[int, int, int, int]:
    lft, top, right, bottom = box
    if not (
        0 <= lft < right <= paper.shape[1]
        and 0 <= top < bottom <= paper.shape[0]
    ):
        msg = "Note cue outside the page"
        raise RenderRejected(msg)
    return math.floor(lft), math.floor(top), math.ceil(right), math.ceil(bottom)


def _samples(
    mask: np.ndarray, left: int, top: int
) -> tuple[np.ndarray, np.ndarray]:
    y, x = np.nonzero(mask)
    return x + left + 0.5, y + top + 0.5


class NoteInk:
    """Consume each changed pixel at most once, in the verified page frame."""

    def __init__(self, png: bytes, controls: NotePaint) -> None:
        """Require ordinary paint in blue and separate suppression."""
        native = _rgb(png)
        tagged = _rgb(controls.tagged)
        cut = _rgb(controls.suppressed)
        red, green, blue = tagged.transpose(2, 0, 1)
        if (
            tagged.shape != native.shape
            or cut.shape != native.shape
            or not (native == blue[..., None]).all()
            or not (cut == cut[:, :, :1]).all()
            or np.any(cut[:, :, 0] < blue)
            # Suppression must leave untagged staff and neighboring ink alone.
            or np.any((cut[:, :, 0] > blue) & (red == blue) & (green == blue))
            or np.any(red < blue)
            or np.any(green < blue)
        ):
            msg = "Inconsistent note control planes"
            raise RenderRejected(msg)
        self.paper = blue
        changed = cut[:, :, 0] - blue >= _MIN_CHANGE
        self._symbols = changed & (red - blue >= _MIN_CHANGE)
        self._lines = changed & (green - blue >= _MIN_CHANGE)
        self.traces: list[InkTrace] = []

    def add(
        self, kind: str, owner: str, box: Box, *, line: bool = False
    ) -> None:
        """Bind the glyph or stroke to local contrast, not the box alone."""
        a, b, c, d = _bounds(box, self.paper)
        mask = self._lines if line else self._symbols
        front = _samples(mask[b:d, a:c], a, b)
        if len(front[0]) < _MIN_SAMPLES:
            msg = f"Missing {kind} ink"
            raise RenderRejected(msg)
        for plane in (self._symbols, self._lines):
            plane[front[1].astype(int), front[0].astype(int)] = False
        self._record(kind, owner, box, front)

    def _record(
        self,
        kind: str,
        owner: str,
        box: Box,
        front: tuple[np.ndarray, np.ndarray],
    ) -> None:
        a, b, c, d = _bounds(box, self.paper)
        x, y = max(0, a - 3), max(0, b - 3)
        white = self.paper[y : d + 3, x : c + 3] == _WHITE
        back = _samples(white, x, y)
        self.traces.append(
            InkTrace(owner, None, front, back, notation_kind=kind)
        )

    def open_head(self, head: InkTrace, box: Box) -> None:
        """The aperture of a half or whole note must not fill in."""
        a, b, c, d = box
        dx, dy = (c - a) / 4, (d - b) / 4
        x, y, r, s = _bounds((a + dx, b + dy, c - dx, d - dy), self.paper)
        back = _samples(self.paper[y:s, x:r] == _WHITE, x, y)
        self.traces.append(
            InkTrace(
                head.note_id, None, head.foreground, back, notation_kind="open"
            )
        )

    def staff_line(
        self, owner: str, left: float, right: float, y: float
    ) -> None:
        """Require staff ink along a line, not just vertical crossings."""
        a, b, c, d = _bounds((left, y - 1, right, y + 1), self.paper)
        band = self.paper[b:d, a:c]
        x = np.arange(c - a)
        row = band.argmin(axis=0)
        dark = band[row, x] <= _WHITE - _MIN_CHANGE
        if dark.mean() < 0.6:  # noqa: PLR2004
            msg = "Missing staff line ink"
            raise RenderRejected(msg)
        # A bounded set of samples is enough to span even a very long measure.
        keep = x[dark][:: max(1, len(x) // 64)]
        front = (a + keep + 0.5, b + row[keep] + 0.5)
        self._record("staff", owner, (left, y - 1, right, y + 1), front)
