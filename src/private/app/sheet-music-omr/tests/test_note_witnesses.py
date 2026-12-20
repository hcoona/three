"""Original miniature piano scenes and schematic paint, not renderer output."""

import io
from collections import Counter
from dataclasses import replace
from unittest.mock import Mock

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sheet_music_omr.harness.systems import SystemStart, split_score
from sheet_music_omr.model import AssembledScore
from sheet_music_omr.parser import parse_document
from sheet_music_omr.synthetic import degrade, ink, note_checks
from sheet_music_omr.synthetic import renderers as vr
from sheet_music_omr.synthetic.injector import inject_annotations
from sheet_music_omr.training import paired
from sheet_music_omr.writer import write_document


def _png(image):
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


def _use(code, x, y):
    return f'<use xlink:href="#{code}-test" transform="translate({x} {y})"/>'


def _box(kind, x, y):
    return (
        f'<g class="{kind} bounding-box"><rect x="{x}" y="{y - 5}" '
        'width="14" height="10"/></g>'
    )


class _Scene:
    """Black paper ink survives suppression. Only colored cues disappear."""

    def __init__(self, number=1, upper=(50, "E050", 80)):
        self.number = number
        self.cut = Image.new("RGB", (360, 200), "white")
        self.paint = Image.new("RGBA", self.cut.size)
        self.draw = ImageDraw.Draw(self.paint)
        self.heads = []
        self.digits = []
        self.staves = []
        for top, code, y in (upper, (120, "E062", 130)):
            paths = ""
            for line in range(top, top + 41, 10):
                paths += f'<path d="M20 {line} L340 {line}"/>'
                ImageDraw.Draw(self.cut).line((20, line, 339, line), "black", 2)
            self.staves.append(paths + self.symbol("clef", code, 30, y))

    def symbol(self, kind, code, x, y):
        self.draw.rectangle((x + 2, y - 4, x + 6, y + 3), "red")
        return f'<g class="{kind}">{_box(kind, x, y)}{_use(code, x, y)}</g>'

    def head(self, key, x, y, code="E0A4", extra=""):
        rect = (x, y - 5, x + 13, y + 4)
        self.heads.append((rect, code == "E0A4"))
        return (
            f'<g class="note" id="{key}">{_box("note", x, y)}'
            f'<g class="notehead">{_use(code, x, y)}</g>{extra}</g>'
        )

    def stem(self, x, y, end, flag=""):
        self.draw.line((x, y, x, end), "lime")
        return f'<g class="stem"><path d="M{x} {y} L{x} {end}"/>{flag}</g>'

    def render(self):
        n = self.number
        svg = (
            '<svg xmlns:xlink="http://www.w3.org/1999/xlink">'
            f'<g class="system"><g class="measure" id="omr-measure-{n}">'
            + "".join(f'<g class="staff">{s}</g>' for s in self.staves)
            + "</g></g></svg>"
        )
        tag = self.cut.copy()
        tag.paste(self.paint, mask=self.paint)
        base = tag.getchannel("B").convert("RGB")
        for rect, filled in self.heads:
            for plane, color in (
                (base, "lime"),
                (tag, "black"),
                (self.cut, "black"),
            ):
                ImageDraw.Draw(plane).ellipse(
                    rect, fill=color if filled else None, outline=color, width=3
                )
        if self.digits:
            for plane, color in (
                (base, (255, 1, 0)),
                (tag, "black"),
                (self.cut, "black"),
            ):
                ImageDraw.Draw(plane).rectangle((153, 30, 160, 40), color)
        box = (10, 8, 350, 192)
        geometry = vr.PageGeometry(
            360,
            200,
            (vr.RenderedSystem(n, 1, n, n, box, 10),),
            (vr.RenderedMeasure(n, box),),
        )
        page = vr.RenderedPage(_png(base.getchannel("B")), geometry)
        control = vr.PrintControl(
            _png(base),
            _png(base.getchannel("R")),
            tuple(self.digits),
            notes=vr.NotePaint(_png(tag), _png(self.cut)),
        )
        return svg, page, control


def _source(notes):
    return (
        '<score-partwise><part><measure id="omr-measure-1"><attributes>'
        "<key><fifths>0</fifths></key>"
        "<clef><sign>G</sign><line>2</line></clef>"
        '<clef number="2"><sign>F</sign><line>4</line></clef>'
        f"</attributes>{notes}</measure></part></score-partwise>"
    )


def _trace(xml, svg, page, control):
    source = ink.measure_index(xml)
    marks = ink.trace_page(source, svg, page, control)
    (row,) = note_checks.trace_notes(source, svg, page, control, marks)
    return row


_F4 = "<pitch><step>F</step><octave>4</octave></pitch>"


def _rhythm(**options):
    s = _Scene(**options)
    flag = s.symbol("flag", "E240", 114, 45)
    s.staves[0] += s.head("a", 100, 85, extra=s.stem(114, 85, 45, flag))
    s.staves[0] += s.head("b", 160, 85, "E0A3", s.stem(160, 85, 112))
    s.draw.rectangle((239, 72, 244, 77), "red")
    rest = s.symbol("rest", "E4E5", 211, 75).replace(
        '<g class="rest">', '<g class="rest" id="r">'
    )
    s.staves[0] += rest[:-4] + (
        '<g class="dots"><ellipse cx="242" cy="75" rx="3" ry="3"/></g></g>'
    )
    xml = _source(
        f'<note id="a">{_F4}<type>eighth</type><stem>up</stem></note>'
        f'<note id="b">{_F4}<type>half</type><stem>down</stem></note>'
        '<note id="r"><rest/><type>quarter</type><dot/></note>'
    )
    return xml, *s.render()


def test_written_duration_witnesses():
    """Separate an eighth flag, descending half stem and dotted rest."""
    row = _trace(*_rhythm())
    assert Counter(
        (m.note_id, m.notation_kind)
        for m in row
        if m.note_id in ("a", "b", "r")
    ) == Counter(
        [
            ("a", None),
            ("b", None),
            ("a", "stem"),
            ("a", "flag"),
            ("b", "stem"),
            ("b", "open"),
            ("r", "rest"),
            ("r", "dot"),
        ]
    )
    shaft = next(
        m for m in row if m.notation_kind == "stem" and m.note_id == "a"
    )
    assert set(shaft.foreground[0]) == {114.5}
    assert set(shaft.foreground[1]) == {
        y + 0.5 for y in range(50, 80) if y % 10 not in (0, 1)
    }


@pytest.fixture
def prepare(tmp_path, monkeypatch):
    """Use authored pitch spaces and the known ten-pixel staff scale."""
    score = parse_document(
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\n"
        "carry: octave\nm 1\n1.1: F4f2/1\n2.1: A2/1\n"
        "m 2\n1.1: F4f2/1\n2.1: A2/1\n"
    )
    assert isinstance(score, AssembledScore)
    variant = inject_annotations(score, seed="fixture", enabled_categories=())
    style = vr.sample_layout_and_style(1, 2)
    encoded, ids = vr._labeled_xml(  # noqa: SLF001
        vr.encode_layout_breaks(variant.musicxml.decode(), style.layout)
    )
    starts = (SystemStart(0, 1, 1), SystemStart(1, 2, 1))
    texts = tuple(map(write_document, split_score(score, starts)))
    pages = []
    for n in (1, 2):
        s = _Scene(n)
        key = f"omr-event-{n}-1"
        s.staves[0] += s.head(key, 150, 85, "E0A2")
        s.staves[1] += s.head(f"omr-event-{n}-2", 150, 155, "E0A2")
        s.digits.append((key, "1", "2"))
        pages.append(s.render())
    verified = vr.RenderResult(
        "verovio", vr.RenderGate("passed"), tuple(p for _, p, _ in pages), texts
    )
    monkeypatch.setattr(vr, "verify_verovio_outputs", lambda *_: verified)

    def run(*, notes=True, digit=None, fault=""):
        def stage(*_args, **kwargs):
            assert kwargs.get("note_controls", False) is notes
            rendered = []
            controls = []
            for n, entry in enumerate(pages, 1):
                svg, page, control = entry
                if not notes or (n == len(pages) and fault == "missing"):
                    control = replace(control, notes=None)
                if n == len(pages) and fault == "step":
                    svg = svg.replace("translate(150 85)", "translate(150 80)")
                rendered.append((svg, page.png))
                controls.append(control)
            return vr.StagedVerovio(
                encoded, ids, frozenset(), "", tuple(rendered), tuple(controls)
            )

        monkeypatch.setattr(vr, "stage_verovio_subprocess", stage)
        probe = Mock()
        probe.read.return_value = digit
        monkeypatch.setattr(paired, "FingeringProbe", lambda _: probe)
        return paired.prepare_verovio_pairs(
            variant,
            style,
            tmp_path,
            tmp_path,
            vr.RenderGateLedger("verovio"),
            text_fonts=tmp_path,
            run_seed=7,
            layout_round=2,
            view=1,
            max_pages=2,
            max_scratch_bytes=100000,
            verify_notes=notes,
            verify_fingerings=digit is not None,
        )

    return run


def test_verified_pairs_preserve_answers(prepare):
    """Keep annotation, provenance and prompt intact with both gates."""
    ordinary = prepare(notes=False)
    assert not any(m.notation_kind for p in ordinary for m in p.traces)
    for pairs in (prepare(), prepare(digit="2")):
        assert [(p.prompt, p.target_text_v2, p.xml_sha256) for p in pairs] == [
            (p.prompt, p.target_text_v2, p.xml_sha256) for p in ordinary
        ]
        assert [p.source_measure_ordinals for p in pairs] == [(1, 1), (2, 2)]
        for n, p in enumerate(pairs, 1):
            assert "F4f2/1" in p.target_text_v2
            assert [
                m.note_id for m in p.traces if m.notation_kind == "open"
            ] == [f"omr-event-{n}-1", f"omr-event-{n}-2"]
            assert Counter(m.notation_kind for m in p.traces) == Counter(
                {None: 3, "staff": 10, "clef": 2, "open": 2}
            )
    with pytest.raises(vr.RenderRejected, match="shape differs"):
        prepare(digit="3")


@pytest.mark.parametrize(
    ("fault", "reason"),
    [("missing", "Missing note controls"), ("step", "written pitch")],
)
def test_bad_final_note_withholds_candidate(prepare, fault, reason):
    """No prefix may escape when the second page is invalid."""
    with pytest.raises(vr.RenderRejected, match=reason):
        prepare(fault=fault)


def _erase_clef(image, box, field):
    # The clef at x=32..36 is separate from both the digit and head.
    left, top, right, bottom = box
    x, y = field.forward(34.0, 80.0)
    cx = (x - left) * image.width / (right - left)
    cy = (y - top) * image.height / (bottom - top)
    changed = image.copy()
    ImageDraw.Draw(changed).rectangle(
        (cx - 9, cy - 10, cx + 9, cy + 10), "white"
    )
    return changed


@pytest.mark.parametrize(
    "surface", ["clean-page", "scan-page", "clean-crop", "scan-crop"]
)
def test_note_evidence_required_on_each_view(prepare, monkeypatch, surface):
    """Erase just the last treble clef at a single check boundary."""
    check = ink.check_ink

    def substitute(traces, image, box, field, **kwargs):
        if any(m.note_id == "omr-event-2-1" for m in traces):
            identity = degrade.Displacement(
                field.width, field.height, 0, 0, 0, 0, 0
            )
            side = "clean" if field == identity else "scan"
            kind = (
                "page" if box == (0, 0, field.width, field.height) else "crop"
            )
            if surface == f"{side}-{kind}":
                image = _erase_clef(image, box, field)
                check(
                    [m for m in traces if m.notation_kind != "clef"],
                    image,
                    box,
                    field,
                )
        check(traces, image, box, field, **kwargs)

    monkeypatch.setattr(ink, "check_ink", substitute)
    with pytest.raises(vr.RenderRejected, match="local ink contrast"):
        prepare()


@pytest.mark.parametrize("side", [0, 1], ids=["clean", "scan"])
def test_processor_requires_each_note_view(prepare, side):
    """Neither actual resized input can borrow the stored pixels."""
    pair = prepare()[-1]
    views = (pair.clean, pair.scan)
    images = [Image.open(io.BytesIO(v.png)).resize((330, 184)) for v in views]
    pair.check_processor_images(*images)
    view = views[side]
    images[side] = _erase_clef(images[side], view.box, view.displacement)
    replace(
        pair, traces=tuple(m for m in pair.traces if m.notation_kind != "clef")
    ).check_processor_images(*images)
    with pytest.raises(vr.RenderRejected, match="local ink contrast"):
        pair.check_processor_images(*images)


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        pytest.param("M20 60 L340 60", "", "five-line", id="four-lines"),
        pytest.param(
            "M20 60 L340 60", "M20 61 L340 61", "Irregular", id="uneven"
        ),
        pytest.param("E050", "E062", "clef glyph", id="bass-for-treble"),
        pytest.param(
            "translate(30 130)",
            "translate(30 120)",
            "Displaced clef",
            id="wrong-line",
        ),
        pytest.param(
            'class="clef"',
            'class="meterSig"',
            "printed clef",
            id="meter-not-clef",
        ),
        pytest.param(
            "translate(100 85)",
            "translate(100 87)",
            "written pitch",
            id="at-limit",
        ),
        pytest.param(
            "translate(100 85)",
            "translate(100 88)",
            "written pitch",
            id="outside-limit",
        ),
        pytest.param(
            'x="100" y="80" width="14" height="10"',
            'x="100" y="75" width="14" height="15"',
            "head box",
            id="box-only",
        ),
        pytest.param(
            'id="a"', 'id="other"', "Unexpected note ID", id="foreign-head"
        ),
        pytest.param("E0A3", "E0A4", "notehead glyph", id="half-as-quarter"),
        pytest.param(
            "M114 85 L114 45",
            "M114 85 L114 112",
            "stem direction",
            id="reverse",
        ),
        pytest.param(
            "M114 85 L114 45",
            "M160 85 L160 45",
            "does not join",
            id="other-head",
        ),
        pytest.param(
            "M114 85 L114 45",
            "M114 76 L114 45",
            "stem extent",
            id="short-shaft",
        ),
        pytest.param(
            'class="flag"', 'class="other"', "ambiguous flag", id="lost-flag"
        ),
        pytest.param("E240", "E242", "flag glyph", id="extra-tail"),
        pytest.param(
            "translate(114 45)",
            "translate(119 45)",
            "Displaced flag",
            id="detached-flag",
        ),
        pytest.param("E4E5", "E4E6", "rest glyph", id="short-rest"),
        pytest.param(
            'class="rest"',
            'class="mRest"',
            "Wrong rest identity",
            id="measure-rest",
        ),
        pytest.param(
            'class="dots"', 'class="other"', "augmentation dots", id="lost-dot"
        ),
        pytest.param(
            'cy="75"', 'cy="90"', "Detached augmentation", id="displaced-dot"
        ),
        pytest.param('x="211"', 'x="350"', "outside the page", id="overflow"),
    ],
)
def test_wrong_drawing_rejected(old, new, reason):
    """Keep the source and paint fixed; do not accept the wrong SVG."""
    xml, svg, page, control = _rhythm()
    assert old in svg
    with pytest.raises(vr.RenderRejected, match=reason):
        _trace(xml, svg.replace(old, new, 1), page, control)


def test_written_pitch_uses_staff_frame():
    """The same space means F4 in treble but G3 in alto."""
    xml, svg, page, control = _rhythm()
    row = _trace(
        xml,
        svg.replace("translate(100 85)", "translate(100 86)"),
        page,
        control,
    )
    assert [m.note_id for m in row if m.head_site] == ["a", "b"]
    alto = xml.replace("<sign>G</sign><line>2", "<sign>C</sign><line>3")
    alto = alto.replace(_F4, "<pitch><step>G</step><octave>3</octave></pitch>")
    _, svg, page, control = _rhythm(upper=(50, "E05C", 70))
    row = _trace(alto, svg, page, control)
    assert [m.note_id for m in row if m.notation_kind == "clef"] == [
        "omr-measure-1:1",
        "omr-measure-1:2",
    ]
    with pytest.raises(vr.RenderRejected, match="written pitch"):
        _trace(alto.replace("<step>G", "<step>A"), svg, page, control)


def _key_scene():
    s = _Scene()
    # One sharp at F5 on the treble staff, F3 on the bass staff.
    for i, y in enumerate((50, 130)):
        s.draw.rectangle((54, y - 4, 58, y + 3), "red")
        s.staves[i] += (
            f'<g class="keySig">{_box("keySig", 52, y)}'
            f'<g class="keyAccid">{_use("E262", 52, y)}</g></g>'
        )
    natural = s.symbol("accid", "E261", 135, 85)
    s.staves[0] += s.head("a", 100, 85, "E0A2") + s.head(
        "b", 155, 85, "E0A2", natural
    )
    sharp = _F4.replace("<octave>", "<alter>1</alter><octave>")
    xml = _source(
        f'<note id="a">{sharp}<type>whole</type></note>'
        f'<note id="b">{_F4}<type>whole</type>'
        "<accidental>natural</accidental></note>"
    )
    return xml.replace("fifths>0", "fifths>1"), *s.render()


def test_key_and_explicit_sign_are_independent():
    """The altered F has no new sign; the unaltered F needs its natural."""
    row = _trace(*_key_scene())
    assert [m.note_id for m in row if m.notation_kind == "key"] == [
        "omr-measure-1:1",
        "omr-measure-1:2",
    ]
    assert [m.note_id for m in row if m.notation_kind == "accidental"] == ["b"]


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        pytest.param("E262", "E260", "keyAccid glyph", id="flat-key"),
        pytest.param(
            "translate(52 50)",
            "translate(52 55)",
            "key signature position",
            id="wrong-key-step",
        ),
        pytest.param(
            'class="keyAccid"',
            'class="other"',
            "key signature count",
            id="missing-key",
        ),
        pytest.param(
            'class="accid"',
            'class="other"',
            "printed accidental",
            id="missing-sign",
        ),
        pytest.param("E261", "E262", "accid glyph", id="wrong-sign"),
        pytest.param(
            "translate(135 85)",
            "translate(135 90)",
            "Displaced accidental",
            id="wrong-height",
        ),
        pytest.param(
            "translate(135 85)",
            "translate(95 85)",
            "Detached accidental",
            id="six-spaces",
        ),
    ],
)
def test_wrong_written_sign_rejected(old, new, reason):
    """Keep both sounding pitches fixed and change one printed cue."""
    xml, svg, page, control = _key_scene()
    with pytest.raises(vr.RenderRejected, match=reason):
        _trace(xml, svg.replace(old, new, 1), page, control)


def test_added_sign_rejected():
    """An extra printed natural is not licensed by the pitch alone."""
    xml, svg, page, control = _key_scene()
    with pytest.raises(
        vr.RenderRejected, match="Unexpected or unsupported explicit"
    ):
        _trace(
            xml.replace("<accidental>natural</accidental>", ""),
            svg,
            page,
            control,
        )


@pytest.mark.parametrize("chord", [True, False], ids=["shared", "separate"])
def test_chord_and_attacks_are_distinct(chord):
    """Exchange the grouping without changing either written pitch or ID."""
    s = _Scene()
    a = s.head("a", 100, 85, "E0A2")
    b = s.head("b", 100 if chord else 160, 75, "E0A2")
    s.staves[0] += f'<g class="chord">{a}{b}</g>' if chord else a + b
    xml = _source(
        f'<note id="a">{_F4}<type>whole</type></note>'
        '<note id="b"><chord/><pitch><step>A</step><octave>4</octave>'
        "</pitch><type>whole</type></note>"
    )
    separate = xml.replace("<chord/>", "")
    drawing = s.render()
    row = _trace(xml if chord else separate, *drawing)
    assert [m.head_site.column for m in row if m.head_site] == [
        "a",
        "a" if chord else "b",
    ]
    with pytest.raises(vr.RenderRejected, match="chord membership"):
        _trace(separate if chord else xml, *drawing)


def _beamed(*, secondary: int | None = 0, top=35, level=43):
    s = _Scene()

    def strip(x, right, y):
        s.draw.rectangle((x, y - 2, right, y + 1), "lime")
        return (
            f'<polygon points="{x},{y - 2} {right},{y - 2} '
            f'{right},{y + 2} {x},{y + 2}"/>'
        )

    group = strip(100, 200, top)
    if secondary is not None:
        group += strip(100 + secondary, 150 + secondary, level)
    notes = ""
    for key, x, primary, second in [
        ("a", 100, "begin", "begin"),
        ("b", 150, "continue", "end"),
        ("c", 200, "end", ""),
    ]:
        group += s.head(key, x - 14, 85, extra=s.stem(x, 85, 35))
        duration = "16th" if second else "eighth"
        extra = f'<beam number="2">{second}</beam>' if second else ""
        notes += (
            f'<note id="{key}">{_F4}<type>{duration}</type><stem>up</stem>'
            f'<beam number="1">{primary}</beam>{extra}</note>'
        )
    s.staves[0] += f'<g class="beam">{group}</g>'
    return _source(notes), *s.render()


def test_beam_links_follow_stems():
    """Two strips link a to b, only the primary continues to c."""
    row = _trace(*_beamed())
    assert Counter(m.note_id for m in row if m.notation_kind == "beam") == {
        "a:b": 2,
        "b:c": 1,
    }
    with pytest.raises(vr.RenderRejected, match="beam links"):
        _trace(*_beamed(secondary=50))
    with pytest.raises(vr.RenderRejected, match="beam links"):
        _trace(*_beamed(secondary=None))
    with pytest.raises(vr.RenderRejected, match="Detached primary"):
        _trace(*_beamed(top=30))


def test_beams_cannot_borrow_flags():
    """Eighth duration needs either the declared beam or its own flag."""
    xml, svg, page, control = _beamed()
    extra = svg.replace(
        '</g></g><g class="note"', '<g class="flag"/></g></g><g class="note"', 1
    )
    with pytest.raises(vr.RenderRejected, match="Extra flag"):
        _trace(xml, extra, page, control)
    with pytest.raises(vr.RenderRejected, match="beam levels"):
        _trace(xml.replace("16th", "eighth", 1), svg, page, control)


def _patch(data, box, color):
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im.paste(color, box)
    return _png(im)


@pytest.mark.parametrize(
    "fault", ["tag-size", "cut-size", "neighbor", "darker", "chromatic"]
)
def test_inconsistent_planes_rejected(fault):
    """Do not accept the right symbols on a different page or background."""
    xml, svg, page, control = _rhythm()
    notes = control.notes
    assert notes is not None
    tag, cut = notes.tagged, notes.suppressed
    if fault == "tag-size":
        tag = _png(Image.new("RGB", (359, 200), "white"))
    elif fault == "cut-size":
        cut = _png(Image.new("RGB", (360, 201), "white"))
    elif fault == "neighbor":
        tag = _patch(tag, (270, 50, 290, 52), "white")
    else:
        cut = _patch(
            cut, (270, 53, 290, 54), "black" if fault == "darker" else "red"
        )
    with pytest.raises(vr.RenderRejected, match="Inconsistent note control"):
        _trace(xml, svg, page, replace(control, notes=vr.NotePaint(tag, cut)))


@pytest.mark.parametrize(
    ("kind", "box"),
    [
        ("stem", (114, 50, 115, 80)),
        ("flag", (116, 41, 121, 49)),
        ("rest", (213, 71, 218, 79)),
        ("dot", (239, 72, 245, 78)),
        ("beam", (115, 33, 135, 37)),
    ],
    ids=["stem", "flag", "rest", "dot", "beam"],
)
def test_note_points_require_local_contrast(kind, box):
    """The tag alone is insufficient when suppression exposes no paper."""
    xml, svg, page, control = _beamed() if kind == "beam" else _rhythm()
    notes = control.notes
    assert notes is not None
    cut = _patch(notes.suppressed, box, "black")
    with pytest.raises(vr.RenderRejected, match=f"Missing {kind} ink"):
        _trace(
            xml,
            svg,
            page,
            replace(control, notes=replace(notes, suppressed=cut)),
        )


def test_staff_needs_horizontal_ink():
    """SVG lines and isolated vertical crossings do not prove a staff."""
    s = _Scene()
    s.cut.paste("white", (20, 50, 340, 52))
    ImageDraw.Draw(s.cut).line((110, 42, 110, 56), "black", 2)
    with pytest.raises(vr.RenderRejected, match="Missing staff line ink"):
        _trace(_source(""), *s.render())


def test_head_paint_cannot_move_within_a_large_box():
    """A correct glyph origin and box cannot substitute for a painted step."""
    xml, svg, page, control = _rhythm()
    # The original black silhouette remains but only its bottom is head ink.
    im = Image.open(io.BytesIO(control.tagged))
    for y in range(80, 86):
        for x in range(100, 114):
            if im.getpixel((x, y)) == (0, 255, 0):
                im.putpixel((x, y), (0, 0, 0))
    with pytest.raises(vr.RenderRejected, match="Displaced painted head"):
        _trace(xml, svg, page, replace(control, tagged=_png(im)))


@pytest.mark.parametrize("kind", ["stem", "staff", "open"])
def test_thin_ink_and_aperture_survive_projection(kind):
    """Check physical strokes, clipped samples and the half note's hole."""
    xml, svg, page, control = _rhythm()
    row = _trace(xml, svg, page, control)
    mark = next(m for m in row if m.notation_kind == kind)
    field = degrade.Displacement(360, 200, 0, 0, 0, 0, 0)
    image = Image.open(io.BytesIO(page.png))
    box = (0, 0, 360, 200)
    ink.check_ink([mark], image, box, field)
    if kind == "open":
        image.paste(0, (160, 80, 174, 90))
    elif kind == "stem":
        image.paste(255, (114, 50, 115, 80))
    else:
        image.paste(255, (20, 50, 340, 52))
    with pytest.raises(vr.RenderRejected, match="local ink contrast"):
        ink.check_ink([mark], image, box, field)
    clipped = (int(min(mark.foreground[0])) + 1, 0, 360, 200)
    with pytest.raises(vr.RenderRejected, match="Projected mark clipped"):
        ink.check_ink([mark], image.crop(clipped), clipped, field)


@pytest.mark.parametrize(
    "level",
    [15, 100, 35, 37],
    ids=["beyond-tip", "past-head", "duplicate", "overlap"],
)
def test_secondary_beam_must_join_its_own_shafts(level):
    """Move polygon AND green paint, retaining the expected horizontal links."""
    with pytest.raises(vr.RenderRejected, match=r"[Bb]eam"):
        _trace(*_beamed(level=level))


def test_suppression_cannot_erase_unrelated_staff():
    """Change only the hidden plane on a stretch without a tagged symbol."""
    xml, svg, page, control = _rhythm()
    notes = control.notes
    assert notes is not None
    cut = _patch(notes.suppressed, (270, 50, 290, 52), "white")
    with pytest.raises(vr.RenderRejected, match=r"control|suppression"):
        _trace(
            xml,
            svg,
            page,
            replace(control, notes=replace(notes, suppressed=cut)),
        )


def _profile(kind, contrast, *, center=5, count=4):
    # Four independent, exactly projected centers on gray paper. White
    # neighbors can give negative contrast, which must not be clamped away.
    paper = 192
    tile = np.full((12, 12), paper, dtype=np.uint8)
    for index, value in enumerate(contrast, center - 1):
        if 0 <= index < tile.shape[1]:
            tile[3:7, index] = paper - np.asarray(value)
    along = np.arange(3, 3 + count) + 0.5
    front = (np.full(count, center + 0.5), along)
    back = (np.full(4, 2.5), np.arange(7, 11) + 0.5)
    if kind == "staff":
        tile = tile.T
        front = (front[1], front[0])
        back = (back[1], back[0])
    mark = ink.InkTrace("cue", None, front, back, notation_kind=kind)
    field = degrade.Displacement(12, 12, 0, 0, 0, 0, 0)
    ink.check_ink([mark], Image.fromarray(tile), (0, 0, 12, 12), field)


@pytest.mark.parametrize("kind", ["stem", "staff"])
def test_thin_stroke_requires_center_and_signed_profile(kind):
    """A narrow antialiased stroke needs both local and integrated contrast."""
    _profile(kind, (16, 32, 16))
    # One dark outlier cannot make three weak center rows pass.
    with pytest.raises(vr.RenderRejected, match="contrast"):
        _profile(kind, (32, (31, 31, 31, 160), 32))
    with pytest.raises(vr.RenderRejected, match="contrast"):
        _profile(kind, (0, (56, 56, 56, 160), 0))
    _profile(kind, (0, 64, 0))
    for contrast in (
        (128, 0, 128),
        (0, 56, 0),
        (17, 31, 17),
        (16, 32, 15),
        (-1, 64, 0),
    ):
        with pytest.raises(vr.RenderRejected, match="contrast"):
            _profile(kind, contrast)
    with pytest.raises(vr.RenderRejected, match="contrast"):
        _profile(kind, (0, 128, 0), count=3)


@pytest.mark.parametrize("kind", ["stem", "staff"])
@pytest.mark.parametrize("center", [0, 11], ids=["first", "last"])
def test_thin_stroke_needs_both_neighbors(kind, center):
    """Do not wrap or duplicate a missing perpendicular pixel at the edge."""
    with pytest.raises(vr.RenderRejected, match=r"contrast|clipped|border"):
        _profile(kind, (0, 128, 0), center=center)


@pytest.mark.parametrize("kind", ["beam", "dot", "flag", "clef", "open"])
def test_other_marks_keep_center_contrast(kind):
    """Integrated contrast is not a substitute for glyph evidence."""
    _profile(kind, (0, 64, 0))
    with pytest.raises(vr.RenderRejected, match="contrast"):
        _profile(kind, (16, 32, 16))


def test_printed_order_is_per_voice():
    """Reverse the source attacks without moving either printed head."""
    xml, *drawing = _key_scene()
    prefix, notes = xml.split("</attributes>")
    first, second, suffix = notes.split("</note>")
    reversed_xml = f"{prefix}</attributes>{second}</note>{first}</note>{suffix}"
    independent = reversed_xml.replace(
        "<type>whole</type>", "<voice>2</voice><type>whole</type>", 1
    )
    for source in (xml, independent):
        row = _trace(source, *drawing)
        assert sorted(m.note_id for m in row if m.notation_kind == "open") == [
            "a",
            "b",
        ]
    with pytest.raises(vr.RenderRejected, match="voice order"):
        _trace(reversed_xml, *drawing)


def _two_sharps(missing=None):
    scene = _Scene()
    for staff, y in enumerate((50, 130)):
        # F5/C5 above, F3/C3 below. Keep both use anchors even when a
        # sign loses its ink in the native and controlled drawings.
        signature = (
            '<g class="keySig"><g class="keySig bounding-box">'
            f'<rect x="52" y="{y - 5}" width="30" height="25"/></g>'
        )
        for x, level in ((52, y), (68, y + 15)):
            signature += f'<g class="keyAccid">{_use("E262", x, level)}</g>'
            if level != missing:
                scene.draw.rectangle(
                    (x + 2, level - 4, x + 6, level + 3), "red"
                )
        scene.staves[staff] += signature + "</g>"
    xml = _source("").replace("fifths>0", "fifths>2")
    return _trace(xml, *scene.render())


def test_each_key_sign_has_its_own_paint():
    """Each staff has two distinct ink footprints, not one combined box."""
    row = _two_sharps()
    assert [
        (m.note_id, min(m.foreground[0]), max(m.foreground[0]))
        for m in row
        if m.notation_kind == "key"
    ] == [
        ("omr-measure-1:1", 54.5, 58.5),
        ("omr-measure-1:1", 70.5, 74.5),
        ("omr-measure-1:2", 54.5, 58.5),
        ("omr-measure-1:2", 70.5, 74.5),
    ]


@pytest.mark.parametrize(
    "level", [50, 65, 130, 145], ids=["F5", "C5", "F3", "C3"]
)
def test_key_sign_cannot_borrow_neighbor_ink(level):
    """The surviving sharp cannot stand in for its unpainted neighbor."""
    with pytest.raises(vr.RenderRejected, match="Missing key ink"):
        _two_sharps(missing=level)


def test_duplicate_printed_rest_id_rejected():
    """The real rest must not silently overwrite an earlier duplicate."""
    xml, svg, page, control = _rhythm()
    assert [
        m.note_id
        for m in _trace(xml, svg, page, control)
        if m.notation_kind == "rest"
    ] == ["r"]
    rest = '<g class="rest" id="r">'
    duplicate = svg.replace(rest, rest + "</g>" + rest)
    with pytest.raises(vr.RenderRejected, match="Repeated printed event ID"):
        _trace(xml, duplicate, page, control)
