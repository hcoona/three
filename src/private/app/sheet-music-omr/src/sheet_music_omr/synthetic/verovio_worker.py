"""Standalone worker for Verovio's isolated Python, with opt-in print controls.

Only stdlib modules are available in both environments. Do not import the
application, or load native extensions in the calling Python interpreter.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

FONT_FAILURE = 94
_FAMILY = "DejaVu Serif"
_FACES = {
    "DejaVuSerif.ttf": (
        "8f2c103bfa3fd5de71f1b92b18f21906b5a26871fb7e19a9a4c9af539c3cc7ab"
    ),
    "DejaVuSerif-Bold.ttf": (
        "847b33e13925f19ff87e4d934d6b3cf7cac35ce16424f6f670e40c2f377cf2df"
    ),
    "DejaVuSerif-Italic.ttf": (
        "1d7476da447f9455a47c41adfd6ac2b1fc1b65e660f3ea4bf36128506c7e094c"
    ),
    "DejaVuSerif-BoldItalic.ttf": (
        "e4662d0bcf9039a5d1fb7b52f964aebdde4563be9e5a8521299936f4818c0ab2"
    ),
}
_FONT = re.compile(
    r'(<svg class="definition-scale"[^<>]*? font-family=)"Times, serif"'
)
MEI_DIGIT_TAG = "f" + "ing"
_FINGER = re.compile(rf'(<g id="([^"]+)" class="{MEI_DIGIT_TAG}")>')
_MAX_TAG = 254
_XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


class FontError(RuntimeError):
    """A required font or text control was unavailable."""


def load_fonts(options: Any, directory: Path) -> None:  # noqa: ANN401
    """Use verified font bytes, not a second lookup via the host database."""
    for filename, digest in _FACES.items():
        try:
            data = (directory / filename).read_bytes()
        except OSError as exc:
            raise FontError(filename) from exc
        if hashlib.sha256(data).hexdigest() != digest:
            raise FontError(filename)
        options.load_font_data(data)
    if options.list_fonts() != [_FAMILY]:
        msg = "Unexpected font database"
        raise FontError(msg)
    options.font_family = _FAMILY


def bind_text(svg: str) -> str:
    """Resolve Verovio's explicit fallback, not just usvg's default family."""
    printed, count = _FONT.subn(r'\1"DejaVu Serif"', svg)
    if count != 1:
        msg = "Unexpected text font declaration"
        raise FontError(msg)
    # Embedded music fonts are not supported by this text rasterizer. A
    # missing tempo glyph must not silently become an ordinary text label.
    if re.search(r"[\ue000-\uf8ff]", printed):
        msg = "Unsupported inline music font"
        raise ValueError(msg)
    return printed


def verify_text_ink(draw: Callable[[str], bytes]) -> None:
    """Challenge the actual nested text path before painting a score."""
    sample = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="48">'
        '<svg class="definition-scale" font-family="Times, serif" '
        'viewBox="0 0 200 48">'
        '<text x="4" y="32" font-size="0px">'
        '<tspan font-size="24px">{}</tspan></text>'
        '<text x="40" y="32" font-size="0px">'
        '<tspan font-size="22px" font-style="italic">{}</tspan>'
        "</text></svg></svg>"
    )
    values = [("", ""), ("1", ""), ("4", ""), ("", "cantabile")]
    if len({draw(bind_text(sample.format(*v))) for v in values}) != len(values):
        msg = "Missing or indistinguishable printed text"
        raise FontError(msg)


def _links(mei: str) -> dict[str, tuple[str, str, str]]:
    links = {}
    for node in ET.fromstring(mei).iter():  # noqa: S314 - native MEI output
        if node.tag.rsplit("}", 1)[-1] != MEI_DIGIT_TAG:
            continue
        ident = node.attrib[_XML_ID]
        digit = "".join(node.itertext()).strip()
        if ident in links or not re.fullmatch("[1-5]", digit):
            msg = "Unsupported MEI fingering"
            raise ValueError(msg)
        links[ident] = (
            node.attrib["startid"].removeprefix("#"),
            node.attrib["staff"],
            digit,
        )
    return links


def controls(
    svg: str, links: Mapping[str, tuple[str, str, str]]
) -> tuple[str, str, list[tuple[str, str, str]]]:
    """Tag heads green and fingers red, then suppress fingers without reflow."""
    ids = [m[2] for m in _FINGER.finditer(svg)]
    if (
        len(ids) != len(set(ids))
        or len(ids) > _MAX_TAG
        or len(ids) != svg.count(f'class="{MEI_DIGIT_TAG}"')
    ):
        msg = "Cannot identify printed digit groups"
        raise ValueError(msg)
    targets = [links[key] for key in ids]
    root = ET.fromstring(svg)  # noqa: S314 - native SVG output
    digits = [
        "".join(e.itertext()).strip()
        for e in root.iter()
        if e.get("class") == MEI_DIGIT_TAG
    ]
    if digits != [digit for _, _, digit in targets]:
        msg = "SVG digit text differs from MEI"
        raise ValueError(msg)
    codes = {key: i for i, key in enumerate(ids, 1)}

    def tint(m: re.Match[str]) -> str:
        color = f"#ff{codes[m[2]]:02x}00"
        return f'{m[1]} fill="{color}" color="{color}">'

    tagged = _FINGER.sub(tint, svg).replace(
        '<g class="notehead">',
        '<g class="notehead" fill="#00ff00" color="#00ff00">',
    )
    return tagged, _FINGER.sub(r'\1 opacity="0">', svg), targets


def _rasterizer(fonts: str) -> Callable[[str], bytes]:
    resvg = import_module("resvg")
    options = resvg.usvg.Options.default()

    def draw(svg: str) -> bytes:
        tree = resvg.usvg.Tree.from_str(svg, options)
        return bytes(
            resvg.render(
                tree,
                (1.0, 0.0, 0.0, 0.0, 1.0, 0.0),
                bg_color=(255, 255, 255, 255),
            )
        )

    if fonts:
        load_fonts(options, Path(fonts))
        verify_text_ink(draw)
    else:
        options.load_system_fonts()
    return draw


def _layouts(opts: str, path: Path) -> Callable[..., Any]:
    verovio = import_module("verovio")
    try:
        raw = json.loads(opts)
    except json.JSONDecodeError as exc:
        msg = "Invalid Verovio options"
        raise ValueError(msg) from exc
    source = path.read_text(encoding="utf-8")

    def layout(*, boxes: bool) -> Any:  # noqa: ANN401
        tool = verovio.toolkit()
        settings = dict(
            raw, svgBoundingBoxes=boxes, svgContentBoundingBoxes=boxes
        )
        if not tool.setOptions(settings) or not tool.loadData(source):
            msg = "Verovio rejected the input"
            raise ValueError(msg)
        return tool

    return layout


def main() -> None:
    """Write geometry, MEI and numbered pages in the caller's scratch area."""
    opts, path, limit, vrv_version, svg_version, budget, fonts = sys.argv[1:]
    if version("verovio") != vrv_version or version("resvg") != svg_version:
        msg = "Unexpected renderer version"
        raise RuntimeError(msg)
    draw = _rasterizer(fonts)
    written = 0
    max_bytes = int(budget)

    def write(name: str, payload: bytes) -> None:
        nonlocal written
        written += len(payload)
        if max_bytes > 0 and written > max_bytes:
            sys.exit(93)
        Path(name).write_bytes(payload)

    layout = _layouts(opts, Path(path))
    geometry = layout(boxes=True)
    count = geometry.getPageCount()
    if not 0 < count <= int(limit):
        msg = "Unexpected renderer page count"
        raise ValueError(msg)
    for page in range(1, count + 1):
        write(f"score-{page}.svg", geometry.renderToSVG(page).encode())
    write("score.mei", geometry.getMEI().encode())
    clean = layout(boxes=False)
    if clean.getPageCount() != count:
        msg = "Native page counts differ"
        raise ValueError(msg)
    links = _links(clean.getMEI()) if fonts else {}
    for page in range(1, count + 1):
        svg = clean.renderToSVG(page)
        if fonts:
            svg = bind_text(svg)
            tagged, suppressed, targets = controls(svg, links)
            write(f"tag-{page}.png", draw(tagged))
            write(f"cut-{page}.png", draw(suppressed))
            write(f"marks-{page}.json", json.dumps(targets).encode())
        write(f"score-{page}.png", draw(svg))


if __name__ == "__main__":
    try:
        main()
    except FontError:
        sys.exit(FONT_FAILURE)
