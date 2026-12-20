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
# Verovio 6.4.1 wheel: <family>.xml advances in thousandths of an em,
# and SHA-256 of <family>/<codepoint>.xml. No fonts are redistributed.
_BEAT_GLYPHS = {
    ("Leipzig", "ECA3"): (
        310,
        "fd7bae0f0a96efdeaeb26cf3e24a8340f240e9ea7a4188ef67d8e983dce6e085",
    ),
    ("Leipzig", "ECA5"): (
        302,
        "274082fbe79d78a75498481b88d840fd4f8f093d8caee9a126a6e50376af5d3f",
    ),
    ("Leipzig", "ECA7"): (
        502,
        "e0a00dc5abb02c50e3a4d6180e358d30624ba5b76b7c71b18aea6f1f3b2cc938",
    ),
    ("Bravura", "ECA3"): (
        341,
        "96fc59f89353d006319faf4c156e1af7b5d2cf4214d6e205aed7a7e746c0871b",
    ),
    ("Bravura", "ECA5"): (
        332,
        "4ea91c01f85ddddaadf6c3a8dc39f0ea7c0e00a31dde9216fee05456c6aa5cf6",
    ),
    ("Bravura", "ECA7"): (
        534,
        "a3c66922df4563703bcf6b663a2208940fbf61416fbded2cfc6005b0d5cee74d",
    ),
    ("Leland", "ECA3"): (
        425,
        "10367e4dcd3ef8035cd11f5959df7dd7bc8b4bc296106b615dffd18f50c5085f",
    ),
    ("Leland", "ECA5"): (
        425,
        "491e955e7da48c09f8e29ad6219ef1b66a09485a880e56695c6ff9e41441f5bf",
    ),
    ("Leland", "ECA7"): (
        712,
        "e50c0d6cf13d6d029fc1c55c9e3566e8903afc5aaa7213b6848d52dea150315c",
    ),
    ("Petaluma", "ECA3"): (
        311,
        "129df408ffdda0cc4c1bfac83c5fbd82e7da5669c1ad8c6d03330bfcf6f6db77",
    ),
    ("Petaluma", "ECA5"): (
        310,
        "60dfc24f257a4028a1a34d6d42d3d8ca205c3bb1cf54de811c0d2b4568ee49ce",
    ),
    ("Petaluma", "ECA7"): (
        482,
        "ca7f9cb062f14d8ccfac3f0c216b3c65f16406f39967590f2bd8fc71d09b2bb4",
    ),
}
_UNITS = {"\ueca3": "half", "\ueca5": "quarter", "\ueca7": "eighth"}
_MUSIC = re.compile(r"[\ue000-\uf8ff]")
# Match only native, unboxed, left-aligned numeric metronome runs. Preserve
# the suffix including the engraver's spaces, ordinary digits and sizes.
_METRONOME = re.compile(
    r'(?P<tag><g id="(?P<id>\w+)" class="tempo")>\s*'
    r'<text x="(?P<x>-?\d+)" y="(?P<y>-?\d+)" font-size="0px">\s*'
    r'<tspan id="\w+" class="rend">\s*<tspan id="\w+" class="text">\s*'
    r'<tspan font-family="(?P<font>\w+)" font-size="(?P<size>[1-9]\d*)px">'
    r"(?P<beat>[\ueca3\ueca5\ueca7])</tspan>\s*</tspan>\s*</tspan>"
    r'(?P<suffix>\s*<tspan id="\w+" class="text">\s*'
    r'<tspan font-size="[1-9]\d*px">\s*=\s*</tspan>\s*</tspan>\s*'
    r'<tspan id="\w+" class="text">\s*<tspan font-size="[1-9]\d*px">'
    r"(?P<rate>[1-9][0-9]*)</tspan>\s*</tspan>\s*</text>\s*</g>)"
)
_BEAT_TAG = 'data-omr-beat="true"'


class FontError(RuntimeError):
    """A required font or text control was unavailable."""


def _face(directory: Path, filename: str) -> bytes:
    digest = _FACES[filename]
    try:
        data = (directory / filename).read_bytes()
    except OSError as exc:
        raise FontError(filename) from exc
    if hashlib.sha256(data).hexdigest() != digest:
        raise FontError(filename)
    return data


def fingering_font(directory: Path) -> bytes:
    """Return the pinned face for the independent fingering shape check."""
    return _face(directory, "DejaVuSerif-Bold.ttf")


def load_fonts(options: Any, directory: Path) -> None:  # noqa: ANN401
    """Use verified font bytes, not a second lookup via the host database."""
    for filename in _FACES:
        options.load_font_data(_face(directory, filename))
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
    if _MUSIC.search(printed):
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


def _outline(data: Path, family: str, symbol: str) -> tuple[str, int]:
    code = f"{ord(symbol):04X}"
    # The installed Gootville has none of these three SMuFL glyphs.
    if family == "Gootville":
        family = "Leipzig"
    metric = _BEAT_GLYPHS.get((family, code))
    if metric is None:
        msg = "Unsupported metronome font or beat"
        raise ValueError(msg)
    advance, digest = metric
    try:
        blob = (data / family / f"{code}.xml").read_bytes()
    except OSError as exc:
        msg = "Unavailable Verovio beat outline"
        raise FontError(msg) from exc
    if hashlib.sha256(blob).hexdigest() != digest:
        msg = "Changed Verovio beat outline"
        raise FontError(msg)
    # Insert only the pinned paths, not a second copy of the glyph ID.
    path = (
        blob.decode()
        .strip()
        .removeprefix(f'<g id="{code}">')
        .removesuffix("</g>")
    )
    return path, advance


def outline_beat(
    svg: str,
    links: Mapping[str, tuple[str, ET.Element]],
    data: Path,
) -> tuple[str, tuple[str, str, str]]:
    """Draw one simple SMuFL beat and move the suffix by its advance."""
    matches = list(_METRONOME.finditer(svg))
    if len(matches) != 1 or len(_MUSIC.findall(svg)) != 1:
        msg = "Unsupported inline music layout"
        raise ValueError(msg)
    mark = matches[0]
    if mark["id"] not in links:
        msg = "Missing metronome link"
        raise ValueError(msg)
    bar, tempo = links[mark["id"]]
    unit = _UNITS[mark["beat"]]
    if (
        tempo.get("mm.unit")
        != {"half": "2", "quarter": "4", "eighth": "8"}[unit]
        or tempo.get("mm.dots", "0") != "0"
        or tempo.get("mm") != mark["rate"]
        or "".join("".join(tempo.itertext()).split())
        != mark["beat"] + "=" + mark["rate"]
    ):
        msg = "Different metronome in native MEI and drawing"
        raise ValueError(msg)
    path, advance = _outline(data, mark["font"], mark["beat"])
    scale = int(mark["size"]) / 1000
    end = int(mark["x"]) + advance * scale
    group = (
        f"{mark['tag']} {_BEAT_TAG}>"
        f'<g transform="translate({mark["x"]} {mark["y"]}) '
        f'scale({scale:.12g})">'
        f'{path}</g><text x="{end:.12g}" y="{mark["y"]}" font-size="0px">'
        f"{mark['suffix']}"
    )
    return (
        svg[: mark.start()] + group + svg[mark.end() :],
        (bar, unit, mark["rate"]),
    )


def _tempo_links(root: ET.Element) -> dict[str, tuple[str, ET.Element]]:
    links = {}
    for bar in root.findall(".//{*}measure"):
        for tempo in bar.findall("{*}tempo"):
            key = tempo.attrib[_XML_ID]
            if key in links:
                msg = "Duplicate metronome identity"
                raise ValueError(msg)
            links[key] = (bar.attrib[_XML_ID], tempo)
    return links


def _links(root: ET.Element) -> dict[str, tuple[str, str, str]]:
    links = {}
    for node in root.iter():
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
    # Yellow shares zero blue with the green heads and red digit tags.
    # The reserved green value 255 keeps beat components out of the digit map.
    tagged = tagged.replace(_BEAT_TAG, 'fill="#ffff00" color="#ffff00"')
    suppressed = _FINGER.sub(r'\1 opacity="0">', svg)
    return tagged, suppressed.replace(_BEAT_TAG, 'opacity="0"'), targets


_NOTE_MARK = re.compile(
    r'(<g id="[^"]+" class="(accid|keyAccid|clef|rest|mRest|dots|flag|stem)")>'
)
_BEAM_STRIPS = re.compile(
    r'(<g id="[^"]+" class="beam">)((?:\s*<polygon [^<>]*/>)+)'
)


def note_drawings(svg: str) -> tuple[str, str]:
    """Retain heads and staff lines while isolating other printed cues.

    Operate on Verovio's unboxed output without rewriting text, transforms
    or definitions. Only the beam polygons, not the enclosing group with
    its notes, may disappear in the suppressed copy.
    """
    green = 'fill="#00ff00" color="#00ff00"'
    red = 'fill="#ff0000" color="#ff0000"'

    def paint(m: re.Match[str]) -> str:
        color = green if m[2] == "stem" else red
        return f"{m[1]} {color}>"

    def strips(text: str, attributes: str) -> str:
        return _BEAM_STRIPS.sub(
            lambda m: (
                m[1] + m[2].replace("<polygon ", f"<polygon {attributes} ")
            ),
            text,
        )

    tagged = strips(_NOTE_MARK.sub(paint, svg), green)
    hidden = _NOTE_MARK.sub(r'\1 opacity="0">', svg)
    return tagged, strips(hidden, 'opacity="0"')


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
    opts, path, limit, vrv_version, svg_version, budget, fonts, *extra = (
        sys.argv[1:]
    )
    if extra and (not fonts or extra != ["--note-controls"]):
        msg = "Unexpected Verovio control mode"
        raise ValueError(msg)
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
    _paint(clean, count, draw, write, controlled=bool(fonts), notes=bool(extra))


def _paint(  # noqa: PLR0913 - two opt-in layers share the same layout
    tool: Any,  # noqa: ANN401
    count: int,
    draw: Callable[[str], bytes],
    write: Callable[[str, bytes], None],
    *,
    controlled: bool,
    notes: bool = False,
) -> None:
    links: dict[str, tuple[str, str, str]] = {}
    tempos: dict[str, tuple[str, ET.Element]] = {}
    if controlled:
        root = ET.fromstring(tool.getMEI())  # noqa: S314 - native MEI
        links = _links(root)
        tempos = _tempo_links(root)
    for page in range(1, count + 1):
        svg = tool.renderToSVG(page)
        if controlled:
            beat = None
            if _MUSIC.search(svg):
                if tool.getOptions().get("fontFallback") != "Leipzig":
                    msg = "Unsupported music font fallback"
                    raise FontError(msg)
                svg, beat = outline_beat(
                    svg, tempos, Path(tool.getResourcePath())
                )
            svg = bind_text(svg)
            tagged, suppressed, targets = controls(svg, links)
            write(f"tag-{page}.png", draw(tagged))
            write(f"cut-{page}.png", draw(suppressed))
            payload = {"fingers": targets, "beat": beat}
            write(f"marks-{page}.json", json.dumps(payload).encode())
            if notes:
                colored, hidden = note_drawings(svg)
                write(f"notes-{page}.png", draw(colored))
                write(f"hidden-{page}.png", draw(hidden))
        write(f"score-{page}.png", draw(svg))


if __name__ == "__main__":
    try:
        main()
    except FontError:
        sys.exit(FONT_FAILURE)
