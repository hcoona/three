"""Original toy numerals and note sites; no installed fonts or score assets."""

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
from unittest.mock import Mock

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from sheet_music_omr.synthetic import degrade, ink
from sheet_music_omr.synthetic import fingering_ink as fi
from sheet_music_omr.synthetic import verovio_worker as worker
from sheet_music_omr.synthetic.renderers import RenderRejected

_FACE = "DejaVuSerif-Bold.ttf"
_BYTES = b"invented bold face"
_FIELD = degrade.Displacement(100, 100, 0, 0, 0, 0, 0)


def test_pinned_bold_bytes(tmp_path, monkeypatch):
    """Do not substitute a regular face or trust altered bytes."""
    (tmp_path / "DejaVuSerif.ttf").write_bytes(b"regular")
    monkeypatch.setattr(worker, "_FACES", {_FACE: sha256(_BYTES).hexdigest()})
    path = tmp_path / _FACE
    for data in (None, b"changed"):
        if data:
            path.write_bytes(data)
        with pytest.raises(worker.FontError, match="DejaVuSerif-Bold"):
            worker.fingering_font(tmp_path)
        with pytest.raises(worker.FontError, match="DejaVuSerif-Bold"):
            fi.FingeringProbe(tmp_path)
    path.write_bytes(_BYTES)
    assert worker.fingering_font(tmp_path) == _BYTES
    with pytest.raises(OSError, match=r"broken file|font"):
        fi.FingeringProbe(tmp_path)


def _glyph(number):
    rows = {
        "1": (2, 6, 2, 2, 7),
        "2": (7, 1, 7, 4, 7),
        "3": (7, 1, 7, 1, 7),
        "4": (5, 5, 7, 1, 1),
        "5": (7, 4, 7, 1, 7),
    }
    return np.array(
        [
            [0 if row & bit else 255 for bit in (4, 2, 1)]
            for row in rows[number]
        ],
        dtype=np.uint8,
    )


@pytest.fixture
def probe(tmp_path, monkeypatch):
    """Substitute only Pillow lettering; exercise the real reference builder."""
    monkeypatch.setattr(worker, "_FACES", {_FACE: sha256(_BYTES).hexdigest()})
    (tmp_path / _FACE).write_bytes(_BYTES)
    face = object()

    def load(stream, **_kwargs):
        assert stream.read() == _BYTES
        return face

    def draw(canvas, xy, text, *, font, fill):
        assert font is face
        for y, x in zip(*np.nonzero(_glyph(text) == 0), strict=True):
            canvas.point((xy[0] + int(x), xy[1] + int(y)), fill=fill)

    monkeypatch.setattr(ImageFont, "truetype", load)
    monkeypatch.setattr(ImageDraw.ImageDraw, "text", draw)
    return fi.FingeringProbe(tmp_path)


@pytest.mark.parametrize("number", list("12345"))
def test_probe_reads_drawn_digits(probe, number):
    """Read actual gray pixels with extra paper, without an expected label."""
    gray = np.maximum(_glyph(number), 48)
    assert probe.read(np.pad(gray, 2, constant_values=244)) == number


def test_probe_abstains(probe):
    """Hold blank, undersampled, faint and unrecognizable patches."""
    assert probe.read(np.maximum(_glyph("3"), 164)) == "3"
    for patch in (
        np.empty((0, 0)),
        np.full((5, 3), 255),
        np.zeros((2, 4)),
        np.zeros((5, 1)),
        255 - np.eye(3) * 255,
        np.maximum(_glyph("3"), 165),
        255 - _glyph("4"),
    ):
        assert probe.read(patch.astype(np.uint8)) is None


@pytest.mark.parametrize(
    ("best", "runner", "result"),
    [
        (0.819, 0.6, None),
        (0.82, 0.6, "4"),
        (0.821, 0.6, "4"),
        (0.9, 0.866, None),
        # Float subtraction rounds 0.9 - 0.865 slightly above the cutoff.
        (Fraction(1), 1 - Fraction(0.035), "4"),
        (0.9, 0.864, "4"),
        (0.9, 0.9, None),
    ],
    ids=["weak", "minimum", "strong", "close", "minimum-lead", "clear", "tie"],
)
def test_probe_score_boundaries(best, runner, result):
    """Isolate the two thresholds from raster quantization."""
    scores = np.array([0.3, runner, 0.45, best, 0.2])
    assert fi._winner(scores) == result  # noqa: SLF001


def _row(x, y):
    return np.arange(4) + x - 1.5, np.full(4, y)


def _head(key="a", x=40, y: float = 60, **changes):
    site = replace(fi.HeadSite("1", "a", 0, 10, "2", None), **changes)
    return ink.InkTrace(key, None, _row(x, y), _row(x, y + 2), head_site=site)


def _digit(key="a", x: float = 40, y=30, value="2"):
    points = _row(x, y)
    return ink.InkTrace(key, value, points, _row(x, y + 2), digit_pixels=points)


def test_projected_column_ownership():
    """Include unmarked same-staff rivals but not the other staff."""
    marks = [_head(), _digit(x=44)]
    rival = _head("b", 44, column="b", digit=None)
    fi.check_columns(
        [*marks, _head("b", 44, column="b", staff="2", digit=None)], _FIELD
    )
    fi.check_columns([*marks, _head("b", 52, column="b", digit=None)], _FIELD)
    for x in (44, 48, 51.5):
        with pytest.raises(RenderRejected, match="column"):
            fi.check_columns(
                [*marks, replace(rival, foreground=_row(x, 60))], _FIELD
            )
    fi.check_columns([_head(), _digit(x=48.9)], _FIELD)
    with pytest.raises(RenderRejected, match="displaced"):
        fi.check_columns([_head(), _digit(x=49)], _FIELD)
    with pytest.raises(RenderRejected, match="displaced"):
        fi.check_columns(marks, replace(_FIELD, amplitude_x=6))


@pytest.mark.parametrize("side", ["above", "below"])
def test_stack_order_and_placement(side):
    """Match from the outermost pitch inward, not in trace order."""
    heads = [
        _head(k, y=60 - 10 * i, member=i, digit=d, side=side)
        for i, (k, d) in enumerate(zip("abc", "234", strict=True))
    ]
    ys = (30, 20, 10) if side == "above" else (90, 80, 70)
    a, b, c = (
        _digit(k, y=y, value=d)
        for k, y, d in zip("abc", ys, "234", strict=True)
    )
    fi.check_columns([b, c, a, *reversed(heads)], _FIELD)
    with pytest.raises(RenderRejected, match="stack order"):
        fi.check_columns(
            [
                *heads,
                replace(a, foreground=b.foreground),
                replace(b, foreground=a.foreground),
                c,
            ],
            _FIELD,
        )
    for y in (ys[2], ys[0] - 5.5):
        with pytest.raises(RenderRejected, match="stack order"):
            fi.check_columns(
                [*heads, a, replace(b, foreground=_row(40, y)), c], _FIELD
            )
    with pytest.raises(RenderRejected, match="wrong side"):
        fi.check_columns(
            [
                *heads,
                replace(a, foreground=_row(40, 80 if side == "above" else 20)),
                b,
                c,
            ],
            _FIELD,
        )
    with pytest.raises(RenderRejected, match="outside"):
        fi.check_columns(
            [
                *heads,
                replace(a, foreground=_row(40, 35 if side == "above" else 65)),
                b,
                c,
            ],
            _FIELD,
        )


def test_missing_trace_evidence_rejected():
    """A tempo fragment is neither a head nor a spare digit."""
    h, d = _head(), _digit()
    tempo = replace(h, head_site=None, tempo_part="bpm-0:2")
    fi.check_columns([tempo, h, d], _FIELD)
    for marks, reason in [
        ([h], "source heads"),
        ([d], "source heads"),
        ([h, replace(d, digit="5")], "source heads"),
        ([h, d, d], "Repeated"),
        ([h, h, d], "duplicate"),
        ([replace(h, head_site=None), d], "Missing"),
        ([replace(h, tempo_part="beat"), d], "Conflicting"),
        ([_head(member=1), d], "members"),
        ([_head(space=0), d], "head order"),
        ([_head(space=float("nan")), d], "head order"),
    ]:
        with pytest.raises(RenderRejected, match=reason):
            fi.check_columns(marks, _FIELD)


def test_xml_membership():
    """Chord rank comes from XML, not the numeral or the SVG order."""
    (bar,) = ink.measure_index(
        "<score-partwise><part><measure>"
        '<note id="a"><pitch/><staff>2</staff></note>'
        '<note id="b"><chord/><pitch/><staff>2</staff><notations>'
        '<technical><fingering placement="below">4</fingering></technical>'
        "</notations></note><note><rest/></note>"
        '<note id="c"><pitch/></note></measure></part></score-partwise>'
    )
    assert fi.head_sites(bar, 12) == {
        "a": fi.HeadSite("2", "a", 0, 12, None, None),
        "b": fi.HeadSite("2", "a", 1, 12, "4", "below"),
        "c": fi.HeadSite("1", "c", 0, 12, None, None),
    }


_BOX = (0, 0, 100, 100)


def _triad(owner="c"):
    image = Image.new("L", (100, 100), 255)
    heads = []
    for i, k in enumerate("abc"):
        y = 60 - 10 * i
        image.paste(0, (38, y, 42, y + 1))
        heads.append(_head(k, y=y, member=i, digit="2" if k == owner else None))
    glyph = _glyph("2")
    image.paste(Image.fromarray(glyph), (39, 20))
    yy, xx = np.nonzero(glyph == 0)
    paint = xx + 39.5, yy + 20.5
    digit = ink.InkTrace(owner, "2", paint, _row(40, 26), digit_pixels=paint)
    return [*heads, digit], image


def test_top_digit_cannot_label_bottom(probe):
    """Change only the claimed owner, not the ink or the legible 2."""
    marks, image = _triad()
    ink.check_ink(marks, image, _BOX, _FIELD, fingerings=probe)
    wrong, same = _triad("a")
    assert same.tobytes() == image.tobytes()
    ink.check_ink(wrong, same, _BOX, _FIELD)
    with pytest.raises(RenderRejected, match="stack order"):
        ink.check_ink(wrong, same, _BOX, _FIELD, fingerings=probe)


@pytest.mark.parametrize(
    ("observed", "reason"), [("3", "differs"), (None, "Uncertain")]
)
def test_wrong_or_uncertain_ink_rejected(probe, observed, reason):
    """Preserve substantial overlap with the source 2, not its answer."""
    marks, image = _triad()
    patch = _glyph("3") if observed else np.maximum(_glyph("2"), 175)
    assert probe.read(patch) == observed
    image.paste(Image.fromarray(patch), (39, 20))
    ink.check_ink(marks, image, _BOX, _FIELD)
    with pytest.raises(RenderRejected, match=reason):
        ink.check_ink(marks, image, _BOX, _FIELD, fingerings=probe)


def test_probe_sees_unmodified_projected_window():
    """Include the distant gray tip and interior but not the neighbor."""
    marks, image = _triad()
    digit = marks.pop()
    x, y = digit.foreground
    tip = (np.r_[x, 42.5, 43.5, 44.5], np.r_[y, 20.5, 20.5, 20.5])
    marks.append(replace(digit, digit_pixels=tip))
    image.paste(147, (42, 20, 45, 21))
    image.putpixel((43, 23), 56)
    image.putpixel((45, 23), 0)
    reader = Mock()
    reader.read.return_value = "2"
    # Left/top offset of 10; each native centre lands at odd indices.
    crop = image.crop((10, 10, 90, 90)).resize(
        (160, 160), Image.Resampling.NEAREST
    )
    ink.check_ink(marks, crop, (10, 10, 90, 90), _FIELD, fingerings=reader)
    np.testing.assert_array_equal(
        reader.read.call_args.args[0], np.asarray(crop)[21:30, 59:70]
    )
    for right, intact in [(45, True), (44, False)]:
        box = (0, 0, right, 100)
        clipped = image.crop(box)
        ink.check_ink(marks, clipped, box, _FIELD)
        if intact:
            ink.check_ink(marks, clipped, box, _FIELD, fingerings=reader)
        else:
            with pytest.raises(RenderRejected, match="clipped"):
                ink.check_ink(marks, clipped, box, _FIELD, fingerings=reader)


def test_missing_footprint_rejected(probe):
    """An opaque-only fallback cannot replace missing evidence."""
    marks, image = _triad()
    digit = marks.pop()
    for pixels, reason in [(None, "Missing"), (_row(40, 20), "Incomplete")]:
        bad = [*marks, replace(digit, digit_pixels=pixels)]
        ink.check_ink(bad, image, _BOX, _FIELD)
        with pytest.raises(RenderRejected, match=reason):
            ink.check_ink(bad, image, _BOX, _FIELD, fingerings=probe)


def test_probe_cannot_bypass_contrast():
    """Keep four distinct references and a median difference of at least 64."""
    reader = Mock()
    reader.read.return_value = "2"
    marks, image = _triad()
    digit = marks.pop()
    x, y = digit.foreground
    for contrast, valid in [(65, True), (64, True), (63, False)]:
        for px, py in zip(x, y, strict=True):
            image.putpixel((int(px), int(py)), 255 - contrast)
        if valid:
            ink.check_ink(
                [*marks, digit], image, _BOX, _FIELD, fingerings=reader
            )
        else:
            with pytest.raises(RenderRejected, match="contrast"):
                ink.check_ink(
                    [*marks, digit], image, _BOX, _FIELD, fingerings=reader
                )
    marks, image = _triad()
    sparse = marks.pop()
    few = replace(
        sparse, background=(np.array([38, 39, 40, 40]), np.full(4, 26))
    )
    with pytest.raises(RenderRejected, match="contrast"):
        ink.check_ink([*marks, few], image, _BOX, _FIELD, fingerings=reader)


def test_chord_geometry_limits():
    """A narrow stagger is resolvable, but overlapping members are not."""
    low = _head(digit=None)
    high = _head("b", 44, 56.4, member=1)
    digit = _digit("b", 44)
    fi.check_columns([low, high, digit], _FIELD)
    for points in (_row(44.1, 56.4), _row(44, 56.5), _row(44, 65)):
        with pytest.raises(RenderRejected, match="head order"):
            fi.check_columns(
                [low, replace(high, foreground=points), digit], _FIELD
            )
    other = _head("b", 44, 56, member=1, staff="2")
    with pytest.raises(RenderRejected, match="members"):
        fi.check_columns([low, other, digit], _FIELD)


@pytest.mark.parametrize(
    ("observed", "message"),
    [
        ("3", "Fingering shape differs from the label"),
        (None, "Uncertain fingering shape"),
    ],
    ids=["wrong", "uncertain"],
)
def test_digit_rejection_snapshot(observed, message, tmp_path, monkeypatch):
    """Capture the actual projected window, including paper and faint paint."""
    marks, image = _triad()
    digit = marks.pop()
    x, y = digit.foreground
    tip = (np.r_[x, 44.5], np.r_[y, 20.5])
    marks.append(replace(digit, digit_pixels=tip))
    image.putpixel((44, 20), 147)
    image.putpixel((43, 23), 56)
    box = (10, 10, 90, 80)
    gray = image.crop(box).resize((160, 140), Image.Resampling.NEAREST)
    frame = gray.convert("RGBA")
    frame.putpixel((64, 25), (0, 0, 0, 0))
    gray.putpixel((64, 25), 255)
    reader = Mock()
    reader.read.return_value = observed
    monkeypatch.chdir(tmp_path)
    with pytest.raises(RenderRejected) as default:
        ink.check_ink(marks, frame, box, _FIELD, fingerings=reader)
    assert str(default.value) == message
    assert not list(tmp_path.iterdir())
    # A truthy response cannot release the sample.
    capture = Mock(return_value=True)

    with pytest.raises(RenderRejected) as error:
        ink.check_ink(
            marks,
            frame,
            box,
            _FIELD,
            fingerings=reader,
            on_digit_rejected=capture,
        )
    assert str(error.value) == message
    capture.assert_called_once()
    (event,) = capture.call_args.args
    assert isinstance(event, ink.DigitRejection)
    assert (event.note_id, event.expected, event.observed) == (
        "c",
        "2",
        observed,
    )
    assert event.box == (59, 21, 70, 30)
    assert isinstance(event.pixels, bytes)
    assert event.pixels == gray.crop(event.box).tobytes()
    assert event.image_size == gray.size
    assert event.gray_sha256 == sha256(gray.tobytes()).hexdigest()
    assert "note_id=" not in repr(event)
    assert repr(event.pixels) not in repr(event)
    assert event.gray_sha256 not in repr(event)
    with pytest.raises(AttributeError):
        setattr(event, "expected", "5")  # noqa: B010


def test_digit_rejection_excludes_other_outcomes(probe):
    """Neither successful reads nor unrelated failures produce a snapshot."""
    marks, image = _triad()
    events = []

    def check(traces, frame, box=_BOX, reader=probe):
        ink.check_ink(
            traces,
            frame,
            box,
            _FIELD,
            fingerings=reader,
            on_digit_rejected=events.append,
        )

    check(marks, image)
    wrong, same = _triad("a")
    with pytest.raises(RenderRejected, match="stack order"):
        check(wrong, same)
    missing = replace(marks[-1], digit_pixels=None)
    with pytest.raises(RenderRejected, match="Missing digit footprint"):
        check([*marks[:-1], missing], image)
    box = (0, 21, 100, 100)
    with pytest.raises(RenderRejected, match="clipped"):
        check(marks, image.crop(box), box)
    image.paste(Image.fromarray(_glyph("3")), (39, 20))
    check(marks, image, reader=None)
    image.paste(255, (39, 20, 42, 25))
    with pytest.raises(RenderRejected, match="contrast"):
        check(marks, image)
    assert events == []


def test_digit_rejection_sink_error(probe):
    """A broken sink must not silently accept or replace its own failure."""
    marks, image = _triad()
    image.paste(Image.fromarray(_glyph("3")), (39, 20))
    failure = OSError("sink unavailable")
    sink = Mock(side_effect=failure)
    with pytest.raises(OSError, match="sink unavailable") as error:
        ink.check_ink(
            marks,
            image,
            _BOX,
            _FIELD,
            fingerings=probe,
            on_digit_rejected=sink,
        )
    assert error.value is failure
    sink.assert_called_once()
