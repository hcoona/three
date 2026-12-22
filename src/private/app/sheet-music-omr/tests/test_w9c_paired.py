"""Original test-only piano fragment and schematic pixels, not corpus data."""

import io
import json
from dataclasses import replace
from hashlib import sha256

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sheet_music_omr.harness.systems import SystemStart, split_score
from sheet_music_omr.model import AssembledScore
from sheet_music_omr.parser import parse_document
from sheet_music_omr.synthetic import degrade, ink
from sheet_music_omr.synthetic import renderers as vr
from sheet_music_omr.synthetic.injector import inject_annotations
from sheet_music_omr.training import paired
from sheet_music_omr.training.paired import prepare_verovio_pairs
from sheet_music_omr.writer import write_document

_KEY = degrade.PairedScanKey(
    run_seed=0, canonical_sha256="a" * 64, layout_round=0, page=1, view=1
)


def test_paired_scan_seeds_bind_variant_and_view():
    """Separate the two random streams for every key dimension."""
    keys = [
        _KEY,
        replace(_KEY, run_seed=1),
        replace(_KEY, canonical_sha256="b" * 64),
        replace(_KEY, layout_round=1),
        replace(_KEY, page=2),
        replace(_KEY, view=2),
    ]
    draws = [n for key in keys for n in key.seeds()]
    assert len(set(draws)) == 2 * len(keys)
    assert tuple(draws[:2]) == _KEY.seeds()


@pytest.mark.parametrize(
    "change",
    [
        {"run_seed": -1},
        {"layout_round": -1},
        {"page": 0},
        {"view": 0},
        {"view": True},
        {"canonical_sha256": "a" * 63},
        {"canonical_sha256": "G" * 64},
    ],
    ids=["seed", "round", "page", "view", "boolean", "short", "nonhex"],
)
def test_paired_scan_rejects_invalid_identity(change):
    """Reject ambiguous identities before any raster work."""
    with pytest.raises(ValueError, match="paired scan key"):
        replace(_KEY, **change).seeds()


def test_paired_scan_replays_across_page_widths():
    """Replay the same exposure and resolve alpha before scanning."""
    dark = 128
    page = Image.new("RGBA", (180, 100), (0, 0, 0, 0))
    page.paste("black", (35, 35, 60, 60))
    page.putpixel((70, 70), (0, 0, 0, 128))
    paper = degrade.on_white_paper(page).convert("L")
    assert [paper.getpixel((n, n)) for n in (0, 40, 70)] == [255, 0, 127]
    boxes = [(12, 12, 145, 85)]

    def scan(im, key=_KEY):
        return degrade.apply_paired_scan(im, boxes, boxes, key=key)

    original = scan(page)
    narrow = scan(page.crop((0, 0, 150, 100)))
    assert replace(narrow.displacement, width=180) == original.displacement
    assert scan(paper).image.tobytes() == original.image.tobytes()
    assert (
        scan(page, replace(_KEY, view=2)).image.tobytes()
        != original.image.tobytes()
    )
    assert np.asarray(original.image.convert("L"))[40, 40] < dark


def test_strict_overlay_detects_single_shared_or_clipped_pixel():
    """Do not tolerate minority overlap on the paired path."""
    page = Image.new("L", (40, 20), 255)
    page.paste(0, (4, 5, 10, 10))
    page.paste(0, (24, 5, 30, 10))
    field = degrade.Displacement(40, 20, 0, 0, 0, 0, 0)
    boxes = [(0, 0, 20, 20), (20, 0, 40, 20)]
    page.putpixel((19, 5), 0)
    warped = [(0, 0, 19, 20), (19, 0, 40, 20)]
    assert degrade.verify_warped_overlay(
        page, page, boxes, warped, field, reject_shared_ink=True
    ) == degrade.OverlayCheck(0, 1, 1)
    with pytest.raises(ValueError, match="overlay rejected"):
        degrade.apply_paired_scan(
            Image.new("L", page.size, 255), boxes, boxes, key=_KEY
        )
    with pytest.raises(ValueError, match="requires"):
        degrade.apply_paired_scan(page, boxes, [], key=_KEY)


def _png(im):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def _page(number, rows):
    # Each 160px bar has two heads. Unrelated numeral and pen strokes
    # remain black in all three views. Red indices restart on each page.
    tag = Image.new("RGB", (360, 200 * len(rows)), "white")
    draw = ImageDraw.Draw(tag)
    systems, measures, marks = [], [], []
    svg = "<svg>"
    for sy, bars in enumerate(rows, 1):
        y = 200 * (sy - 1)
        box = (10, y + 8, 350, y + 192)
        systems.append(
            vr.RenderedSystem(number, sy, bars[0], bars[-1], box, 10)
        )
        svg += '<g class="system">'
        # Bar and tuplet-like numerals drawn as unrelated black strokes.
        for left in (53, 131):
            draw.line(
                (
                    left,
                    y + 30,
                    left + 5,
                    y + 30,
                    left + 5,
                    y + 35,
                    left,
                    y + 35,
                    left + 5,
                    y + 35,
                    left + 5,
                    y + 40,
                    left,
                    y + 40,
                ),
                fill="black",
            )
        draw.line((21, y + 17, 40, y + 29, 44, y + 22), fill="black")
        for col, bar in enumerate(bars):
            x = 20 + 160 * col
            measures.append(
                vr.RenderedMeasure(bar, (x, y + 8, x + 160, y + 192))
            )
            svg += f'<g class="measure" id="omr-measure-{bar}">'
            for staff, top in enumerate((y + 48, y + 120), 1):
                for line in range(top, top + 41, 10):
                    draw.line((x, line, x + 159, line), fill="black", width=2)
                note = f"omr-event-{bar}-{staff}"
                draw.ellipse((x + 70, top + 11, x + 82, top + 19), fill="lime")
                svg += (
                    f'<g class="staff"><g class="note" id="{note}">'
                    '<g class="note bounding-box">'
                    f'<rect x="{x + 68}" y="{top + 10}" width="18"'
                    ' height="10"/>'
                    '</g><g class="notehead"/></g></g>'
                )
                digit = {(1, 1): "2", (1, 2): "4", (4, 1): "3"}.get(
                    (bar, staff)
                )
                if digit:
                    marks.append((note, str(staff), digit))
                    draw.rectangle(
                        (x + 73, top - 18, x + 79, top - 9),
                        fill=(255, len(marks), 0),
                    )
            svg += "</g>"
        svg += "</g>"
    geometry = vr.PageGeometry(*tag.size, tuple(systems), tuple(measures))
    page = vr.RenderedPage(_png(tag.getchannel("B")), geometry)
    return (
        page,
        svg + "</svg>",
        vr.PrintControl(_png(tag), _png(tag.getchannel("R")), tuple(marks)),
    )


@pytest.fixture
def scene(request):
    """Stage a tied score with two native breaks and one unmarked system."""
    tempo = getattr(request, "param", "")
    score = parse_document(
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "m 1\n1.1: C5f2/1\n2.1: C3f4/1\n"
        "m 2 time=3/4\n1.1: D5{tie@r1:start}/2.\n2.1: D3/2.\n"
        "m 3\n1.1: D5{tie@r1:end}/2.\n2.1: E3/2.\n"
        f"m 4\n1.1: {tempo}E5f3/2.\n2.1: F3/2.\n"
    )
    assert isinstance(score, AssembledScore)
    variant = inject_annotations(score, seed="fixture", enabled_categories=())
    style = vr.sample_layout_and_style(1, 4)
    xml, ids = vr._labeled_xml(  # noqa: SLF001
        vr.encode_layout_breaks(variant.musicxml.decode(), style.layout)
    )
    starts = (SystemStart(0, 1, 1), SystemStart(2, 1, 2), SystemStart(3, 2, 1))
    texts = tuple(map(write_document, split_score(score, starts)))
    p1, s1, c1 = _page(1, ((1, 2), (3,)))
    p2, s2, c2 = _page(2, ((4,),))
    if tempo:
        p2, c2 = _tempo_page(p2, c2)
    staged = vr.StagedVerovio(
        xml,
        ids,
        frozenset(),
        "",
        ((s1, p1.png), (s2, p2.png)),
        (c1, c2),
    )
    return (
        variant,
        style,
        staged,
        vr.RenderResult("verovio", vr.RenderGate("passed"), (p1, p2), texts),
    )


@pytest.fixture
def prepare(scene, monkeypatch, tmp_path):
    """Substitute only the native staging and verification boundaries."""
    variant, style, staged, result = scene

    def run(source=variant, stage=staged, verified=result):
        def render(xml, *_args, **kwargs):
            assert xml.encode() == variant.musicxml
            assert kwargs["text_fonts"] == tmp_path
            return stage

        monkeypatch.setattr(vr, "stage_verovio_subprocess", render)
        monkeypatch.setattr(vr, "verify_verovio_outputs", lambda *_: verified)
        return prepare_verovio_pairs(
            source,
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
        )

    return run


def test_prepare_verovio_pairs_preserves_native_systems(scene, prepare):
    """Preserve source order, carry state and independent view geometry."""
    variant = scene[0]
    first, middle, last = pairs = prepare()
    assert [
        (
            p.system_index,
            p.expected_systems,
            p.source_measure_ordinals,
            p.prompt.page_system_tuple,
        )
        for p in pairs
    ] == [
        (0, 3, (1, 2), (1, 1)),
        (1, 3, (3, 3), (1, 2)),
        (2, 3, (4, 4), (2, 1)),
    ]
    assert (
        first.prompt.carry_in_text
        == first.prompt.incoming_header_state_text
        == ""
    )
    assert (
        middle.prompt.incoming_header_state_text
        == "key: 0\ntime: 3/4\nclefs: G2 F4"
    )
    assert json.loads(middle.prompt.carry_in_text)["open"][0]["id"] == "r1"
    assert not json.loads(last.prompt.carry_in_text)["open"]
    assert "C5f2/1" in first.target_text_v2
    assert "E5f3/2." in last.target_text_v2
    assert first.category_supervision_mask["fingering"]
    assert not first.category_supervision_mask["cross_staff"]
    assert first.xml_sha256 == sha256(variant.musicxml).hexdigest()
    assert (
        first.key
        == middle.key
        == degrade.PairedScanKey(
            run_seed=7,
            canonical_sha256=sha256(variant.canonical_v2.encode()).hexdigest(),
            layout_round=2,
            page=1,
            view=1,
        )
    )
    assert last.key == replace(first.key, page=2)
    assert [(m.note_id, m.digit) for m in first.traces if m.digit] == [
        ("omr-event-1-1", "2"),
        ("omr-event-1-2", "4"),
    ]
    assert [m.digit for m in middle.traces] == [None, None]
    assert first.clean.measure_boxes == ((20, 8, 180, 192), (180, 8, 340, 192))
    assert (
        first.scan.page_sha256
        == middle.scan.page_sha256
        != first.clean.page_sha256
    )
    assert first.clean.png != first.scan.png
    assert first.clean.box != first.scan.box
    assert first.scan.measure_boxes != first.clean.measure_boxes
    head_y = 63
    for box, x in zip(first.scan.measure_boxes, (96, 256), strict=True):
        assert box[0] <= x < box[2]
        assert box[1] <= head_y < box[3]


def test_prepare_verovio_pairs_rejects_valid_wrong_target(scene, prepare):
    """Reject a well-formed substitution even after symbolic success."""
    result = scene[-1]
    first, *rest = result.system_texts
    wrong = first.replace("C5f2", "C5f5")
    assert wrong != first
    assert write_document(parse_document(wrong)) == wrong
    with pytest.raises(vr.RenderRejected, match="Native system labels"):
        prepare(verified=replace(result, system_texts=(wrong, *rest)))


def test_prepare_verovio_pairs_requires_exact_source_and_controls(
    scene, prepare
):
    """Require a single source and the intended verified engine."""
    variant, _, stage, result = scene
    with pytest.raises(vr.RenderRejected, match="one exact answer"):
        prepare(
            source=replace(
                variant,
                musicxml=variant.musicxml.replace(
                    b">2</fingering>", b">5</fingering>"
                ),
            )
        )
    for bad in (
        replace(stage, controls=()),
        replace(stage, encoded=stage.encoded + " "),
    ):
        with pytest.raises(vr.RenderRejected, match="Missing print controls"):
            prepare(stage=bad)
    for bad in (
        replace(result, engine="musescore"),
        replace(result, gate=vr.RenderGate("dropped")),
        replace(result, gate=vr.RenderGate("passed", {"pitch": 1})),
    ):
        with pytest.raises(vr.RenderRejected, match="Native export rejected"):
            prepare(verified=bad)


def test_prepare_verovio_pairs_requires_complete_native_order(scene, prepare):
    """Reject incomplete or repeated coverage before cropping."""
    result = scene[-1]
    first, last = result.pages
    g = last.geometry
    with pytest.raises(vr.RenderRejected, match="Incomplete"):
        prepare(verified=replace(result, pages=(first,)))
    for geometry, reason in [
        (replace(g, systems=()), "Blank"),
        (
            replace(g, systems=(replace(g.systems[0], first_ordinal=3),)),
            "sequence",
        ),
        (replace(g, measures=()), "coverage"),
        (replace(g, systems=(replace(g.systems[0], page=1),)), "sequence"),
    ]:
        with pytest.raises(vr.RenderRejected, match=reason):
            prepare(
                verified=replace(
                    result, pages=(first, replace(last, geometry=geometry))
                )
            )


def test_prepare_verovio_pairs_withholds_prefix_on_final_missing_digit(
    scene, prepare
):
    """Fail the entire variant even when earlier pages are valid."""
    _, _, stage, result = scene
    page, svg, control = _page(2, ((4,),))
    # Consistently erase the digit in both native and tagged images.
    tag = Image.open(io.BytesIO(control.tagged))
    tag.paste("white", (93, 30, 100, 40))
    control = replace(control, tagged=_png(tag))
    page = replace(page, png=control.suppressed)
    with pytest.raises(vr.RenderRejected, match="Missing or extra"):
        prepare(
            stage=replace(
                stage,
                controls=(stage.controls[0], control),
                rendered=(stage.rendered[0], (svg, page.png)),
            ),
            verified=replace(result, pages=(result.pages[0], page)),
        )


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ("staff", "source note"),
        ("digit", "source note"),
        ("event", "source note"),
        ("extra", "Missing or extra"),
        ("unrelated", "changed the page"),
        ("merged", "Merged"),
        ("displaced", "Displaced"),
        ("id", "Unexpected note"),
        ("head", "Missing opaque"),
        ("missing", "Source notes missing"),
        ("edge", "page edge"),
    ],
    ids=[
        "staff",
        "substitution",
        "attachment",
        "extra",
        "unrelated",
        "merged",
        "displaced",
        "id",
        "head",
        "missing",
        "edge",
    ],
)
def test_trace_page_rejects_false_evidence(scene, change, reason):
    """Distinguish source linkage from independent pixel evidence."""
    _, _, stage, result = scene
    svg = stage.rendered[0][0]
    page = result.pages[0]
    control = stage.controls[0]
    tag = Image.open(io.BytesIO(control.tagged))
    first, second = control.fingers
    if change in {"staff", "digit", "event"}:
        note, staff, digit = first
        bad = {
            "staff": (note, "2", digit),
            "digit": (note, staff, "5"),
            "event": ("other", staff, digit),
        }
        control = replace(control, fingers=(bad[change], second))
    elif change == "unrelated":
        cut = Image.open(io.BytesIO(control.suppressed))
        cut.putpixel((1, 1), 0)
        control = replace(control, suppressed=_png(cut))
    elif change == "id":
        svg = svg.replace("omr-event-1-1", "other")
    elif change == "missing":
        svg = svg.replace('class="note"', 'class="ignored"', 1)
    else:
        if change == "head":
            tag.paste("white", (90, 59, 103, 68))
        elif change in {"edge", "displaced"}:
            tag.paste("white", (93, 30, 100, 40))
            tag.paste(
                (255, 1, 0),
                (93, 0, 100, 10) if change == "edge" else (120, 30, 127, 40),
            )
        else:
            tag.paste(
                (255, 3, 0), (100 if change == "merged" else 105, 30, 112, 40)
            )
        page = replace(page, png=_png(tag.getchannel("B")))
        control = replace(
            control, tagged=_png(tag), suppressed=_png(tag.getchannel("R"))
        )
    with pytest.raises(vr.RenderRejected, match=reason):
        ink.trace_page(stage.encoded, svg, page, control)


def test_processor_images_require_both_resized_views(prepare):
    """Detect local erasure on either side after full-frame resizing."""
    pair = prepare()[-1]
    clean, scan = (
        Image.open(io.BytesIO(v.png)).resize((330, 184))
        for v in (pair.clean, pair.scan)
    )
    pair.check_processor_images(clean, scan)
    for side in (clean, scan):
        faded = side.copy()
        faded.paste("white", (75, 16, 98, 39))
        with pytest.raises(vr.RenderRejected, match="contrast"):
            pair.check_processor_images(
                faded if side is clean else clean,
                faded if side is scan else scan,
            )


def test_check_ink_contrast_and_crop_boundaries():
    """Accept four samples at 64 contrast but not clipping or 63."""
    field = degrade.Displacement(10, 10, 0, 0, 0, 0, 0)
    x = np.arange(4) + 1.5
    trace = ink.InkTrace("n", "3", (x, np.full(4, 3.5)), (x, np.full(4, 4.5)))
    image = Image.new("L", (10, 10), 255)
    image.paste(191, (1, 3, 5, 4))
    ink.check_ink([trace], image, (0, 0, 10, 10), field)
    with pytest.raises(vr.RenderRejected, match="clipped"):
        ink.check_ink([trace], image, (0, 0, 4, 10), field)
    with pytest.raises(vr.RenderRejected, match="contrast"):
        ink.check_ink([trace], image.resize((2, 2)), (0, 0, 10, 10), field)
    image.paste(192, (1, 3, 5, 4))
    with pytest.raises(vr.RenderRejected, match="contrast"):
        ink.check_ink([trace], image, (0, 0, 10, 10), field)


def test_check_ink_uses_only_in_crop_references():
    """Exterior samples must not wrap into other rows of a resized crop."""
    field = degrade.Displacement(24, 24, 0, 0, 0, 0, 0)
    box = (4, 4, 20, 20)
    image = Image.new("L", (8, 8), 255)
    image.paste(191, (0, 2, 4, 3))
    x = np.arange(4) * 2 + 4.5
    front = (x, np.full(4, 8.5))

    def check(bx, by):
        trace = ink.InkTrace("n", "3", front, (bx, by))
        ink.check_ink([trace], image, box, field)

    # Exactly four references at contrast 64 despite losing all four margins.
    bx = np.r_[x, 1.5, 20.5, 5.5, 5.5]
    by = np.r_[np.full(6, 12.5), 3.5, 20.5]
    check(bx, by)
    image.paste(192, (0, 2, 4, 3))
    with pytest.raises(vr.RenderRejected, match="contrast"):
        check(bx, by)
    image.paste(191, (0, 2, 4, 3))
    # None of these can supply the fourth distinct nonforeground pixel.
    for extra in ((1.5, 12.5), (20, 12.5), (5.5, 12.5), (5.5, 9.5)):
        with pytest.raises(vr.RenderRejected, match="contrast"):
            check(np.r_[x[:3], extra[0]], np.r_[np.full(3, 12.5), extra[1]])


def test_check_ink_rejects_any_clipped_foreground():
    """Four surviving black pixels cannot excuse losing one more."""
    field = degrade.Displacement(12, 12, 0, 0, 0, 0, 0)
    image = Image.new("L", (8, 8), 255)
    image.paste(0, (0, 0, 4, 1))
    x = np.arange(4) + 2
    for a, b in ((1.5, 5), (10, 5), (5, 1.5), (5, 10)):
        front = (np.r_[x, a], np.r_[np.full(4, 2), b])
        trace = ink.InkTrace("n", "3", front, (x, np.full(4, 6)))
        with pytest.raises(vr.RenderRejected, match="clipped"):
            ink.check_ink([trace], image, (2, 2, 10, 10), field)


def _scan(mode, page, systems, measures):
    if mode == "paired":
        return degrade.apply_paired_scan(page, systems, measures, key=_KEY)
    return degrade.apply_tier_r_degradation(
        page,
        systems,
        measures,
        seed=1,
        enable_clutter=False,
        mirror_im=page if mode == "mirror" else None,
    )


@pytest.mark.parametrize("mode", ["paired", "legacy", "mirror"])
@pytest.mark.parametrize("label", ["system", "measure"])
def test_invalid_labels_precede_raster_work(monkeypatch, mode, label):
    """Reject even a late bad label before touching pixels."""
    page = Image.new("RGB", (100, 100))

    def unexpected(*_args, **_kwargs):
        pytest.fail("Raster work before label validation")

    for name in ("on_white_paper", "_resample", "_resample_images"):
        monkeypatch.setattr(degrade, name, unexpected)
    monkeypatch.setattr(Image.Image, "resize", unexpected)
    monkeypatch.setattr(
        degrade.Displacement, "forward", lambda _, x, y: (x + 2, y)
    )
    good = [(10, 10, 60, 60)]
    for bad, reason in (
        ((0, 0, 101, 10), "invalid clean"),
        ((0, 5, 10, 5), "invalid clean"),
        ((0, 0, np.nan, 10), "invalid clean"),
        ((99, 0, 100, 10), "entirely outside"),
    ):
        boxes = [*good, bad]
        systems, measures = (
            (boxes, good) if label == "system" else (good, boxes)
        )
        with pytest.raises(ValueError, match=reason):
            _scan(mode, page, systems, measures)


@pytest.mark.parametrize("mode", ["paired", "legacy"])
def test_valid_labels_follow_projection(monkeypatch, mode):
    """Both paths retain partially clipped extents and ordered label classes."""
    page = Image.new("RGB", (100, 100), "white")
    page.paste("black", (30, 30, 60, 60))
    monkeypatch.setattr(
        degrade.Displacement, "forward", lambda _, x, y: (x + 2, y)
    )
    systems = [(8, 10, 100, 90)]
    measures = [(8, 20, 48, 80), (48, 20, 100, 80)]
    result = _scan(mode, page, systems, measures)
    assert result.system_boxes == ((10, 10, 100, 90),)
    assert result.measure_boxes == ((10, 20, 50, 80), (50, 20, 100, 80))
    assert result.yolo_rows == (
        "0 0.550000000000 0.500000000000 0.900000000000 0.800000000000",
        "1 0.300000000000 0.500000000000 0.400000000000 0.600000000000",
        "1 0.750000000000 0.500000000000 0.500000000000 0.600000000000",
    )
    assert result.overlay_check == degrade.OverlayCheck(0, 0, 0)


def test_ink_parses_labeled_score_once_per_variant(scene, prepare, monkeypatch):
    """Reuse the score across pages, not across preparation calls."""
    staged = scene[2]
    parse = ink._parse_xml  # noqa: SLF001
    scores = []

    def observe(xml):
        if xml == staged.encoded:
            scores.append(xml)
        return parse(xml)

    monkeypatch.setattr(ink, "_parse_xml", observe)
    for count in (1, 2):
        first, middle, last = prepare()
        assert len(scores) == count
        assert [p.source_measure_ordinals for p in (first, middle, last)] == [
            (1, 2),
            (3, 3),
            (4, 4),
        ]
        assert [(t.note_id, t.digit) for t in last.traces] == [
            ("omr-event-4-1", None),
            ("omr-event-4-1", "3"),
            ("omr-event-4-2", None),
        ]


def test_later_page_rejects_wrong_measure_identity(scene, prepare):
    """A valid first-page measure ID cannot identify the last bar."""
    stage = scene[2]
    first, (svg, png) = stage.rendered
    wrong = svg.replace("omr-measure-4", "omr-measure-1")
    with pytest.raises(vr.RenderRejected, match="Incorrect system measure"):
        prepare(stage=replace(stage, rendered=(first, (wrong, png))))


# Separate ink islands, not drawings of readable glyphs.
_TEMPO_BOXES = (
    (110, 13, 118, 26),
    (122, 15, 132, 18),
    (122, 21, 132, 24),
    (136, 13, 143, 26),
    (148, 13, 155, 26),
)
_WITH_TEMPO = pytest.mark.parametrize(
    "scene", ['<tempo "" q=96> '], indirect=True, ids=["quarter"]
)


def _tempo_page(page, control, boxes=_TEMPO_BOXES):
    tag = Image.open(io.BytesIO(control.tagged))
    for box in boxes:
        tag.paste((255, 255, 0), box)
    return replace(page, png=_png(tag.getchannel("B"))), replace(
        control, tagged=_png(tag), beat=("omr-measure-4", "quarter", "96")
    )


@_WITH_TEMPO
def test_metronome_ink_follows_own_system(prepare):
    """Trace independent parts, then erase each on either resized view."""
    first, middle, last = prepare()
    assert not any(t.tempo_part for p in (first, middle) for t in p.traces)
    assert "q=96" in last.target_text_v2
    parts = [t for t in last.traces if t.tempo_part]
    assert [(t.note_id, t.tempo_part) for t in parts] == [
        ("omr-measure-4", name)
        for name in (
            "quarter",
            "equals-top",
            "equals-bottom",
            "bpm-0:9",
            "bpm-1:6",
        )
    ]
    for part, (left, top, right, bottom) in zip(
        parts, _TEMPO_BOXES, strict=True
    ):
        x, y = part.foreground
        assert (x.min(), y.min(), x.max(), y.max()) == (
            left + 0.5,
            top + 0.5,
            right - 0.5,
            bottom - 0.5,
        )
    clean, scan = (
        Image.open(io.BytesIO(view.png)).resize((340, 184))
        for view in (last.clean, last.scan)
    )
    last.check_processor_images(clean, scan)
    for left, top, right, bottom in _TEMPO_BOXES:
        for side in (clean, scan):
            erased = side.copy()
            erased.paste("white", (left - 11, top - 9, right - 9, bottom - 7))
            with pytest.raises(vr.RenderRejected, match="contrast"):
                last.check_processor_images(
                    erased if side is clean else clean,
                    erased if side is scan else scan,
                )


@_WITH_TEMPO
@pytest.mark.parametrize("side", ["clean", "scan"])
def test_metronome_erasure_rejects_pair(prepare, monkeypatch, side):
    """Erasing only the beat during crop normalization rejects the variant."""
    crop = paired._resample_blind_crop_14px  # noqa: SLF001

    def erase(image, box, spacing):
        result = crop(image, box, spacing)
        # The short page has one system. Its clean box starts at (10, 8).
        view = "clean" if box == (10, 8, 350, 192) else "scan"
        if image.size == (360, 200) and view == side:
            w, h = result.size
            result.paste(
                "white",
                (w * 98 // 340, h * 3 // 184, w * 110 // 340, h * 20 // 184),
            )
        return result

    monkeypatch.setattr(paired, "_resample_blind_crop_14px", erase)
    with pytest.raises(vr.RenderRejected, match="contrast"):
        prepare()


@_WITH_TEMPO
@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ("no-control", "Missing or ambiguous"),
        ("no-source", "Missing or ambiguous"),
        ("duplicate", "Missing or ambiguous"),
        ("dotted", "mismatch"),
        ("measure", "mismatch"),
        ("unit", "mismatch"),
        ("rate", "mismatch"),
        ("split-beat", "mismatch"),
        ("missing-stroke", "mismatch"),
        ("joined-numbers", "mismatch"),
        ("outside", "Ambiguous"),
        ("offset-strokes", "Ambiguous"),
        ("stacked-numbers", "Ambiguous"),
    ],
)
def test_metronome_rejects_false_evidence(scene, change, reason):
    """Keep native and suppressed layers consistent while challenging links."""
    stage = scene[2]
    page, svg, control = _page(2, ((4,),))
    boxes = list(_TEMPO_BOXES)
    if change == "split-beat":
        boxes[0:1] = [(110, 13, 118, 18), (110, 21, 118, 26)]
    elif change == "missing-stroke":
        del boxes[2]
    elif change == "joined-numbers":
        boxes[3] = (136, 13, 148, 26)
    elif change == "outside":
        boxes[0] = (12, 13, 19, 26)
    elif change == "offset-strokes":
        boxes[2] = (132, 21, 135, 24)
    elif change == "stacked-numbers":
        boxes[3:] = [(136, 13, 143, 18), (136, 21, 143, 26)]
    page, control = _tempo_page(page, control, boxes)
    beats = {
        "no-control": None,
        "measure": ("omr-measure-1", "quarter", "96"),
        "unit": ("omr-measure-4", "half", "96"),
        "rate": ("omr-measure-4", "quarter", "69"),
    }
    control = replace(control, beat=beats.get(change, control.beat))
    source = stage.encoded
    if change == "no-source":
        source = source.replace("metronome", "ignored")
    elif change == "duplicate":
        source = source.replace("</metronome>", "</metronome><metronome/>")
    elif change == "dotted":
        source = source.replace("</beat-unit>", "</beat-unit><beat-unit-dot/>")
    with pytest.raises(vr.RenderRejected, match=reason):
        ink.trace_page(source, svg, page, control)


@_WITH_TEMPO
def test_trace_keeps_painted_centres_and_sites(scene):
    """The same-SVG color difference includes a three-pixel gray tail."""
    _, _, stage, result = scene
    control = stage.controls[1]
    tag = Image.open(io.BytesIO(control.tagged))
    tag.paste((255, 151, 150), (100, 30, 103, 31))
    page = replace(result.pages[1], png=_png(tag.getchannel("B")))
    (traces,) = ink.trace_page(
        stage.encoded,
        stage.rendered[1][0],
        page,
        replace(control, tagged=_png(tag)),
    )
    (digit,) = (m for m in traces if m.digit)
    core = {(x + 0.5, y + 0.5) for x in range(93, 100) for y in range(30, 40)}
    assert set(zip(*digit.foreground, strict=True)) == core
    assert digit.digit_pixels is not None
    assert set(zip(*digit.digit_pixels, strict=True)) == core | {
        (100.5, 30.5),
        (101.5, 30.5),
        (102.5, 30.5),
    }
    assert all(m.digit_pixels is None for m in traces if not m.digit)
    assert all(m.head_site is None for m in traces if m.tempo_part)
    assert [
        (m.note_id, s.staff, s.column, s.member, s.space, s.digit, s.side)
        for m in traces
        if (s := m.head_site)
    ] == [
        ("omr-event-4-1", "1", "omr-event-4-1", 0, 10, "3", None),
        ("omr-event-4-2", "2", "omr-event-4-2", 0, 10, None, None),
    ]


class _RectangleProbe:
    """A tiny invented alphabet: narrow 2, medium 3, wide 4, gray 5."""

    @staticmethod
    def read(gray):
        h, w = gray.shape
        gray_floor = 55
        if np.min(gray) >= gray_floor:
            return "5"
        if 2 * w < h:
            return "2"
        return "4" if w > h else "3"


@pytest.fixture
def screened(scene, monkeypatch, tmp_path):
    """Distinguish the first page's two numerals by their aspect ratios."""
    variant, style, stage, result = scene
    control = stage.controls[0]
    tag = Image.open(io.BytesIO(control.tagged))
    tag.paste("white", (93, 30, 100, 40))
    tag.paste((255, 1, 0), (95, 30, 98, 40))
    tag.paste((255, 2, 0), (90, 102, 103, 112))
    control = replace(control, tagged=_png(tag))
    page = replace(result.pages[0], png=_png(tag.getchannel("B")))
    stage = replace(
        stage,
        controls=(control, stage.controls[1]),
        rendered=((stage.rendered[0][0], page.png), stage.rendered[1]),
    )
    result = replace(result, pages=(page, result.pages[1]))

    def run(**options):
        monkeypatch.setattr(
            vr, "stage_verovio_subprocess", lambda *_args, **_kwargs: stage
        )
        monkeypatch.setattr(vr, "verify_verovio_outputs", lambda *_args: result)
        monkeypatch.setattr(
            paired, "FingeringProbe", lambda _fonts: _RectangleProbe()
        )

        return prepare_verovio_pairs(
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
            verify_fingerings=True,
            **options,
        )

    return run


def test_opt_in_preserves_targets(prepare, screened):
    """Accept the same three targets, including a system without marks."""
    ordinary = prepare()
    checked = screened()
    assert [p.target_text_v2 for p in checked] == [
        p.target_text_v2 for p in ordinary
    ]
    first, middle, last = checked
    assert "C5f2/1" in first.target_text_v2
    assert not any(m.digit for m in middle.traces)
    assert "E5f3/2." in last.target_text_v2


def _gray_ink(image):
    # The invented "5" remains well above the ordinary contrast floor.
    return image.point(lambda level: max(55, level))


@pytest.mark.parametrize(
    "surface", ["clean-page", "scan-page", "clean-crop", "scan-crop"]
)
def test_bad_view_withholds_edition(screened, monkeypatch, surface):
    """Change only the last system at one image boundary, not later views."""
    last = screened()[-1]
    frames = []
    check = ink.check_ink

    def substitute(traces, image, box, field, **options):
        if any(m.note_id == "omr-event-4-1" for m in traces):
            identity = degrade.Displacement(
                field.width, field.height, 0, 0, 0, 0, 0
            )
            side = "clean" if field == identity else "scan"
            kind = (
                "page" if box == (0, 0, field.width, field.height) else "crop"
            )
            if f"{side}-{kind}" == surface:
                image = _gray_ink(image)
                frames.append(image)
                check(traces, image, box, field)
        check(traces, image, box, field, **options)

    monkeypatch.setattr(ink, "check_ink", substitute)
    with pytest.raises(vr.RenderRejected, match="shape differs"):
        screened()
    events = []
    with pytest.raises(vr.RenderRejected) as error:
        screened(on_digit_rejected=events.append)
    assert str(error.value) == "Fingering shape differs from the label"
    _assert_digit_rejection(events, last, surface, frames[-1])


@pytest.mark.parametrize("side", ["clean", "scan"])
def test_processor_checks_reconstructed_digits(screened, side):
    """A changed full-frame reconstruction must not borrow the stored crop."""
    pair = screened()[-1]
    clean, scan = (
        Image.open(io.BytesIO(view.png)).resize((330, 184))
        for view in (pair.clean, pair.scan)
    )
    pair.check_processor_images(clean, scan)
    if side == "clean":
        clean = _gray_ink(clean)
    else:
        scan = _gray_ink(scan)
    replace(pair, fingerings=None).check_processor_images(clean, scan)
    with pytest.raises(vr.RenderRejected, match="shape differs"):
        pair.check_processor_images(clean, scan)

    events = []
    with pytest.raises(vr.RenderRejected) as error:
        pair.check_processor_images(
            clean, scan, on_digit_rejected=events.append
        )
    assert str(error.value) == "Fingering shape differs from the label"
    frame = clean if side == "clean" else scan
    _assert_digit_rejection(events, pair, f"{side}-processor", frame)
    with pytest.raises(vr.RenderRejected, match="shape differs"):
        pair.check_processor_images(clean, scan)
    assert len(events) == 1


def _assert_digit_rejection(events, pair, surface, frame):
    (event,) = events
    assert isinstance(event, paired.FingeringRejection)
    assert event.key == pair.key
    assert (event.key.page, event.system) == (2, 1)
    assert (event.view, event.stage) == tuple(surface.split("-"))
    assert "omr-event-4-1" not in repr(event)
    assert pair.key.canonical_sha256 not in repr(event)
    digit = event.digit
    assert isinstance(digit, ink.DigitRejection)
    assert digit.note_id == "omr-event-4-1"
    assert (digit.expected, digit.observed) == ("3", "5")
    gray = frame.convert("L")
    assert digit.image_size == frame.size
    assert digit.gray_sha256 == sha256(gray.tobytes()).hexdigest()
    assert digit.pixels == gray.crop(digit.box).tobytes()


def test_digit_rejection_sink_is_not_retained(screened):
    """Successful preparation cannot subscribe to later processor calls."""
    events = []
    pair = screened(on_digit_rejected=events.append)[-1]
    clean = Image.open(io.BytesIO(pair.clean.png))
    scan = Image.open(io.BytesIO(pair.scan.png))
    with pytest.raises(vr.RenderRejected, match="shape differs"):
        pair.check_processor_images(_gray_ink(clean), scan)
    assert events == []
