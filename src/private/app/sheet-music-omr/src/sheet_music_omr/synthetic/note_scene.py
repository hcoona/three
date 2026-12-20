"""Geometry of a controlled Verovio note scene in native page coordinates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sheet_music_omr.synthetic import renderers as rr
from sheet_music_omr.synthetic.renderers import RenderRejected

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

    from sheet_music_omr.synthetic.degrade import Box
    from sheet_music_omr.synthetic.note_paint import NoteInk

type Point = tuple[float, float]
_HREF = "{http://www.w3.org/1999/xlink}href"


def groups(parent: Element, kind: str) -> list[Element]:
    """Find direct groups, excluding geometric boxes with extra class names."""
    return [e for e in parent if e.get("class") == kind]


def children(parent: Element, tag: str) -> list[Element]:
    """Find direct SVG elements by local name."""
    return [e for e in parent if rr._local(e) == tag]  # noqa: SLF001


def one(nodes: list[Element], kind: str) -> Element:
    """Reject absence and duplicates rather than taking the first match."""
    if len(nodes) != 1:
        msg = f"Missing or ambiguous {kind}"
        raise RenderRejected(msg)
    return nodes[0]


@dataclass(frozen=True, slots=True)
class Drawing:
    """One staff with a shared transform index and consumable paint."""

    index: rr._SvgIndex
    paint: NoteInk
    space: float
    bottom: float

    def point(self, node: Element, x: float = 0, y: float = 0) -> Point:
        """Map a local coordinate, including the element's transform."""
        return rr._map_point(self.index.matrices[node], x, y)  # noqa: SLF001

    def box(self, node: Element) -> Box:
        """Only the own glyph box, never a stem or descendant's extent."""
        kind = node.get("class", "")
        group = one(groups(node, kind + " bounding-box"), kind + " box")
        rect = one(children(group, "rect"), kind + " rectangle")
        return rr._rect_box(rect, self.index.matrices[group])  # noqa: SLF001

    def glyph(self, node: Element, expected: str) -> Point:
        """Check a SMuFL reference and return its actual glyph origin."""
        use = one(children(node, "use"), node.get("class", "glyph"))
        if not expected or not use.get(_HREF, "").startswith(f"#{expected}-"):
            msg = "Unexpected " + node.get("class", "note") + " glyph"
            raise RenderRejected(msg)
        return self.point(use)

    def align(self, y: float, target: float, kind: str) -> None:
        """Keep the vertical error below half a written step."""
        if not abs(y - target) < 0.20 * self.space:
            msg = f"Displaced {kind} on the staff"
            raise RenderRejected(msg)
