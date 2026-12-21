"""Exercise the isolated print path with invented SVG, MEI and font bytes."""

import runpy
import sys
from hashlib import sha256
from unittest.mock import Mock

import pytest

from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.model import AssembledScore
from sheet_music_omr.musicxml_forward import to_musicxml_text
from sheet_music_omr.parser import parse_document
from sheet_music_omr.synthetic import renderers as vr
from sheet_music_omr.synthetic import verovio_worker as worker

_TAG = "f" + "ing"  # Verovio's MEI fingering element and SVG class
_MARK = f'class="{_TAG}"'
_SVG = (
    '<svg class="definition-scale" font-family="Times, serif">'
    '<g class="notehead"><path d="M2 4"/></g>'
    f'<g id="a" {_MARK}><text x="4">2</text></g></svg>'
)
_MEI = f'<mei><{_TAG} xml:id="a" startid="#n" staff="1">2</{_TAG}></mei>'


def test_worker_import_defers_native_tools(monkeypatch):
    """Allow the caller to import the worker without its isolated runtime."""
    for name in ("resvg", "verovio"):
        monkeypatch.setitem(sys.modules, name, None)
    assert runpy.run_path(worker.__file__)["FONT_FAILURE"] == 94  # noqa: PLR2004


def test_load_fonts_requires_verified_bytes_and_family(tmp_path, monkeypatch):
    """Reject missing, altered and unexpected fonts instead of falling back."""
    options = Mock()
    data = b"fixture face"
    monkeypatch.setattr(
        worker, "_FACES", {"face.ttf": sha256(data).hexdigest()}
    )
    path = tmp_path / "face.ttf"
    with pytest.raises(worker.FontError, match="face"):
        worker.load_fonts(options, tmp_path)
    path.write_bytes(b"changed")
    with pytest.raises(worker.FontError, match="face"):
        worker.load_fonts(options, tmp_path)
    options.load_font_data.assert_not_called()
    path.write_bytes(data)
    options.list_fonts.return_value = ["DejaVu Serif"]
    worker.load_fonts(options, tmp_path)
    options.load_font_data.assert_called_once_with(data)
    assert options.font_family == "DejaVu Serif"
    options.list_fonts.return_value = ["DejaVu Serif", "Fallback"]
    with pytest.raises(worker.FontError, match="database"):
        worker.load_fonts(options, tmp_path)


def test_text_probe_requires_distinct_blank_digits_and_italic():
    """Exercise each distinguishable startup signal and the bound family."""

    def draw(svg):
        assert 'font-family="DejaVu Serif"' in svg
        return "".join(
            s for s in ("1", "4", "cantabile") if f">{s}<" in svg
        ).encode()

    worker.verify_text_ink(draw)
    for lost in (b"1", b"4", b"cantabile"):
        with pytest.raises(worker.FontError, match="indistinguishable"):
            worker.verify_text_ink(
                lambda svg, lost=lost: draw(svg).replace(lost, b"")
            )
    with pytest.raises(worker.FontError, match="declaration"):
        worker.bind_text("<svg/>")
    with pytest.raises(ValueError, match="music font"):
        worker.bind_text(_SVG.replace(">2<", ">\ue001<"))


def test_controls_enforce_index_limit_and_mei_identity():
    """Require distinct groups, supported indices and literal SVG digits."""
    links = {str(i): (f"n{i}", "1", "2") for i in range(255)}
    groups = [f'<g id="{i}" {_MARK}>2</g>' for i in links]
    tagged, _, targets = worker.controls(
        "<svg>" + "".join(groups[:-1]) + "</svg>", links
    )
    assert 'fill="#fffe00"' in tagged
    assert targets == list(links.values())[:-1]
    for bad in (groups, groups[:1] * 2, [f"<g {_MARK}>2</g>"]):
        with pytest.raises(ValueError, match="identify"):
            worker.controls("<svg>" + "".join(bad) + "</svg>", links)
    with pytest.raises(ValueError, match="differs"):
        worker.controls(_SVG, {"a": ("n", "1", "3")})


@pytest.fixture
def stage(tmp_path, monkeypatch):
    """Run the actual adapter and worker in process with stub native tools."""
    score = parse_document(
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "m 1\n1.1: G4f2/1\n2.1: B2/1\n"
    )
    assert isinstance(score, AssembledScore)
    tool = Mock()
    tool.getPageCount.return_value = 1
    tool.renderToSVG.return_value = _SVG
    tool.getMEI.return_value = _MEI
    monkeypatch.setattr(worker, "_layouts", lambda *_: lambda **_: tool)
    monkeypatch.setattr(worker, "_rasterizer", lambda _: str.encode)
    monkeypatch.setattr(vr, "_reap_verovio_process", lambda _: True)

    def run(*, enabled=True, fault="", disabled=False):
        def launch(cmd, *, cwd, **_kwargs):
            assert not disabled
            assert cmd[1] == "-IB"
            assert cmd[-1] == (str(tmp_path) if enabled else "")
            with monkeypatch.context() as ctx:
                ctx.chdir(cwd)
                ctx.setattr(sys, "argv", cmd[2:])
                ctx.setattr(
                    worker,
                    "version",
                    {
                        "verovio": vr.VEROVIO_VERSION,
                        "resvg": vr.RESVG_VERSION,
                    }.__getitem__,
                )
                worker.main()
            if fault == "missing":
                (cwd / "cut-1.png").rename(cwd / "absent")
            if fault == "malformed":
                (cwd / "marks-1.json").write_bytes(b"[[1,2,3]]")
            return Mock(
                returncode=worker.FONT_FAILURE if fault == "font" else 0
            )

        monkeypatch.setattr(vr.subprocess, "Popen", launch)
        ledger = vr.RenderGateLedger("verovio")
        if disabled:
            ledger.disabled_categories.add("fingering")
        return vr.stage_verovio_subprocess(
            to_musicxml_text(score),
            vr.sample_layout_and_style(1, 1),
            tmp_path,
            tmp_path,
            ledger,
            text_fonts=tmp_path if enabled else None,
        )

    return run


def test_verovio_controls_are_opt_in(stage):
    """Compare each controlled scene with the original, including positions."""
    original = stage(enabled=False)
    assert original.rendered == ((_SVG, _SVG.encode()),)
    assert original.controls == ()
    controlled = stage()
    bound = _SVG.replace("Times, serif", "DejaVu Serif")
    tagged = bound.replace(
        'class="notehead"', 'class="notehead" fill="#00ff00" color="#00ff00"'
    ).replace(_MARK, f'{_MARK} fill="#ff0100" color="#ff0100"')
    cut = bound.replace(_MARK, f'{_MARK} opacity="0"')
    assert controlled.rendered == ((_SVG, bound.encode()),)
    assert controlled.controls == (
        vr.PrintControl(tagged.encode(), cut.encode(), (("n", "1", "2"),)),
    )


def test_verovio_staging_fails_closed(stage):
    """Distinguish sample rejection from mandatory font calibration stops."""
    assert stage(disabled=True).gate.status == "excluded"
    for fault in ("missing", "malformed"):
        result = stage(fault=fault)
        assert result.gate.status == "dropped"
        assert result.pages == ()
    with pytest.raises(StopConditionError, match="pinned font"):
        stage(fault="font")


def test_stacked_fingers_follow_svg_order_not_link_order():
    """Retain each chord member's identity without inferring it from height."""
    svg = (
        f'<svg><g id="high" {_MARK}><text x="8" y="2">5</text></g>'
        f'<g id="low" {_MARK}><text x="8" y="9">1</text></g></svg>'
    )
    links = {"low": ("c", "1", "1"), "high": ("g", "1", "5")}
    tagged, cut, targets = worker.controls(svg, links)
    assert targets == [("g", "1", "5"), ("c", "1", "1")]
    assert f'id="high" {_MARK} fill="#ff0100"' in tagged
    assert f'id="low" {_MARK} fill="#ff0200"' in tagged
    assert cut == svg.replace(_MARK, f'{_MARK} opacity="0"')


@pytest.mark.parametrize(
    "fault", ["", "missing"], ids=["complete", "incomplete"]
)
@pytest.mark.parametrize("failure", ["error", "leftover"])
def test_controlled_scratch_cleanup_must_finish(
    stage, monkeypatch, fault, failure
):
    """Neither a successful sample nor a dropped one may hide leftover files."""
    cleanup = Mock()
    if failure == "error":
        cleanup.rmtree.side_effect = OSError("cannot delete")
    monkeypatch.setattr(vr, "shutil", cleanup)
    with pytest.raises(StopConditionError, match="scratch cleanup"):
        stage(fault=fault)


@pytest.mark.parametrize("fault", ["font", "missing"])
def test_unconfirmed_worker_keeps_scratch(stage, monkeypatch, fault):
    """Do not remove a directory that an unreaped group may still use."""
    cleanup = Mock()
    monkeypatch.setattr(vr, "shutil", cleanup)
    monkeypatch.setattr(vr, "_reap_verovio_process", lambda _: False)
    with pytest.raises(StopConditionError, match="unconfirmed"):
        stage(fault=fault)
    cleanup.rmtree.assert_not_called()


def test_legacy_cleanup_remains_best_effort(stage, monkeypatch, tmp_path):
    """Controlled success deletes scratch; legacy still tolerates leftovers."""
    stage()
    assert not list(tmp_path.glob("vrv-*"))
    cleanup = Mock()
    monkeypatch.setattr(vr, "shutil", cleanup)
    assert stage(enabled=False).rendered == ((_SVG, _SVG.encode()),)
    (work,) = tmp_path.glob("vrv-*")
    cleanup.rmtree.assert_called_once_with(work, ignore_errors=True)


@pytest.fixture
def tempo_tool(tmp_path):
    """A schematic native text run; no installed font or renderer."""
    tool = Mock()
    tool.getOptions.return_value = {"fontFallback": "Leipzig"}
    tool.getResourcePath.return_value = str(tmp_path)
    tool.getMEI.return_value = (
        '<mei xmlns="urn:toy"><measure xml:id="bar">'
        '<tempo xml:id="t" mm.unit="4" mm="96">\ueca5 = 96</tempo>'
        f'</measure><{_TAG} xml:id="a" startid="#n" staff="1">2</{_TAG}></mei>'
    )
    tool.renderToSVG.return_value = _SVG.replace(
        "</svg>",
        '<g id="t" class="tempo"><text x="11" y="32" font-size="0px">'
        '<tspan id="r" class="rend"><tspan id="s" class="text">'
        '<tspan font-family="Leipzig" font-size="500px">\ueca5</tspan>'
        '</tspan></tspan><tspan id="e" class="text">'
        '<tspan font-size="23px"> = </tspan></tspan>'
        '<tspan id="n" class="text"><tspan font-size="21px">96</tspan>'
        "</tspan></text></g></svg>",
    )
    return tool


def _paint(tool, directory, *, controlled=True):
    def write(name, blob):
        (directory / name).write_bytes(blob)

    worker._paint(tool, 1, str.encode, write, controlled=controlled)  # noqa: SLF001
    return (directory / "score-1.png").read_text()


@pytest.mark.parametrize(
    "font",
    [
        ("Leipzig", (310, 302, 502)),
        ("Bravura", (341, 332, 534)),
        ("Leland", (425, 425, 712)),
        ("Petaluma", (311, 310, 482)),
        ("Gootville", (310, 302, 502)),
    ],
    ids=["leipzig", "bravura", "leland", "petaluma", "fallback"],
)
@pytest.mark.parametrize(
    "beat",
    [
        ("\ueca3", "half", "2", 0),
        ("\ueca5", "quarter", "4", 1),
        ("\ueca7", "eighth", "8", 2),
    ],
    ids=["half", "quarter", "eighth"],
)
def test_metronome_outline_and_advance(
    tempo_tool, tmp_path, monkeypatch, font, beat
):
    """Pin the resource choice, baseline, suffix and each half-em advance."""
    family, advances = font
    symbol, unit, number, index = beat
    tool = tempo_tool
    tool.getMEI.return_value = (
        tool.getMEI()
        .replace("\ueca5", symbol)
        .replace('unit="4"', f'unit="{number}"')
    )
    svg = (
        tool.renderToSVG().replace("\ueca5", symbol).replace("Leipzig", family)
    )
    tool.renderToSVG.return_value = svg
    code = f"{ord(symbol):04X}"
    source = "Leipzig" if family == "Gootville" else family
    folder = tmp_path / source
    folder.mkdir()
    path = '<path d="M1 2L3 4"/>'
    blob = f'<g id="{code}">{path}</g>'.encode()
    (folder / f"{code}.xml").write_bytes(blob)
    metrics = worker._BEAT_GLYPHS  # noqa: SLF001
    key = (source, code)
    monkeypatch.setitem(
        metrics, key, (metrics[key][0], sha256(blob).hexdigest())
    )

    assert _paint(tool, tmp_path, controlled=False) == svg
    assert not (tmp_path / "marks-1.json").exists()
    printed = _paint(tool, tmp_path)
    end = 11 + advances[index] / 2
    suffix = svg[svg.index('<tspan id="e"') :]
    prefix = svg[: svg.index('<g id="t"')].replace(
        "Times, serif", "DejaVu Serif"
    )
    assert printed == prefix + (
        '<g id="t" class="tempo" data-omr-beat="true">'
        f'<g transform="translate(11 32) scale(0.5)">{path}</g>'
        f'<text x="{end:g}" y="32" font-size="0px">{suffix}'
    )
    control = vr._read_control(tmp_path, 1)  # noqa: SLF001
    assert control.beat == ("bar", unit, "96")
    assert control.fingers == (("n", "1", "2"),)
    assert (
        control.tagged
        == printed.replace(
            'data-omr-beat="true"', 'fill="#ffff00" color="#ffff00"'
        )
        .replace(
            'class="notehead"',
            'class="notehead" fill="#00ff00" color="#00ff00"',
        )
        .replace(_MARK, f'{_MARK} fill="#ff0100" color="#ff0100"')
        .encode()
    )
    assert (
        control.suppressed
        == printed.replace('data-omr-beat="true"', 'opacity="0"')
        .replace(_MARK, f'{_MARK} opacity="0"')
        .encode()
    )


def test_metronome_requires_pinned_outline(tempo_tool, tmp_path):
    """Never substitute a host outline or an unverified fallback."""
    with pytest.raises(worker.FontError, match="Unavailable"):
        _paint(tempo_tool, tmp_path)
    folder = tmp_path / "Leipzig"
    folder.mkdir()
    (folder / "ECA5.xml").write_bytes(b"changed")
    with pytest.raises(worker.FontError, match="Changed"):
        _paint(tempo_tool, tmp_path)
    tempo_tool.getOptions.return_value = {"fontFallback": "Other"}
    with pytest.raises(worker.FontError, match="fallback"):
        _paint(tempo_tool, tmp_path)


@pytest.mark.parametrize(
    "change",
    [
        ("mei", "</measure>", '<tempo xml:id="t"/></measure>', "Duplicate"),
        ("mei", 'id="t"', 'id="other"', "Missing"),
        ("mei", 'unit="4"', 'unit="8"', "Different"),
        ("mei", 'mm="96"', 'mm="96" mm.dots="1"', "Different"),
        ("mei", 'mm="96"', 'mm="97"', "Different"),
        ("mei", "\ueca5", "\ueca7", "Different"),
        ("svg", "Leipzig", "Other", "Unsupported metronome"),
        ("svg", "\ueca5", "\ue001", "layout"),
        ("svg", ">96<", ">96.5<", "layout"),
        ("svg", ">96<", ">096<", "layout"),
        ("svg", "</svg>", "\ue001</svg>", "layout"),
    ],
    ids=[
        "duplicate",
        "id",
        "unit",
        "dotted",
        "rate",
        "text",
        "font",
        "unknown",
        "fraction",
        "leading-zero",
        "extra",
    ],
)
def test_metronome_rejects_unmatched_drawing(tempo_tool, tmp_path, change):
    """Reject disagreements and unsupported runs before loading a glyph."""
    side, old, new, reason = change
    method = tempo_tool.getMEI if side == "mei" else tempo_tool.renderToSVG
    method.return_value = method().replace(old, new)
    with pytest.raises(ValueError, match=reason):
        _paint(tempo_tool, tmp_path)


@pytest.mark.parametrize(
    "beat",
    ['["bar","quarter",96]', '["bar","quarter"]', '"abc"', "false"],
    ids=["numeric-rate", "short", "string", "boolean"],
)
def test_metronome_control_requires_typed_rows(tmp_path, beat):
    """Never coerce worker payloads into string triples."""
    (tmp_path / "marks-1.json").write_text('{"fingers":[],"beat":' + beat + "}")
    for name in ("tag", "cut"):
        (tmp_path / f"{name}-1.png").write_bytes(b"toy")
    with pytest.raises(vr.RenderRejected, match="Malformed"):
        vr._read_control(tmp_path, 1)  # noqa: SLF001


def test_note_controls_preserve_scene():
    """Only the two direct strips disappear, not the notes inside the beam."""
    marks = ("clef", "keyAccid", "accid", "flag", "rest", "mRest", "dots")

    def scene(red="", green=""):
        symbols = "".join(
            f'<g id="x{i}" class="{kind}"{red}><use/></g>'
            for i, kind in enumerate(marks)
        )
        return (
            f'<svg>{symbols}<g id="b" class="beam">\n'
            f'<polygon{green} points="1,2 3,4"/>'
            f'<polygon{green} points="4,5 6,7"/>'
            '<g class="note"><g class="notehead"><polygon points="2,3"/></g>'
            f'<g id="s" class="stem"{green}><path/></g></g></g>'
            '<g id="m" class="meterSig"><use/></g><text x="12">la</text></svg>'
        )

    tagged, cut = worker.note_drawings(scene())
    assert tagged == scene(
        ' fill="#ff0000" color="#ff0000"', ' fill="#00ff00" color="#00ff00"'
    )
    assert cut == scene(' opacity="0"', ' opacity="0"')


@pytest.mark.parametrize(
    "missing",
    ["", "notes", "hidden"],
    ids=["complete", "missing-tag", "missing-cut"],
)
def test_stage_requires_each_note_plane(tmp_path, monkeypatch, missing):
    """Encode drawing strings instead of invoking a rasterizer or renderer."""
    score = parse_document(
        "format: text-score/2\nkey: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        "m 1\n1.1: G4/1\n2.1: B2/1\n"
    )
    assert isinstance(score, AssembledScore)
    tool = Mock()
    tool.getPageCount.return_value = 2
    tool.getMEI.return_value = "<mei/>"

    # Every fresh drawing has new IDs. The controls must retain the IDs
    # on the clean page, not those of the geometry pass or a re-layout.
    def drawing(n):
        return (
            '<svg class="definition-scale" font-family="Times, serif">'
            f'<g id="c{n}" class="clef"><use/></g></svg>'
        )

    tool.renderToSVG.side_effect = (drawing(n) for n in range(1, 10))
    monkeypatch.setattr(worker, "_layouts", lambda *_: lambda **_: tool)
    monkeypatch.setattr(worker, "_rasterizer", lambda _: str.encode)
    monkeypatch.setattr(
        worker,
        "version",
        {"verovio": vr.VEROVIO_VERSION, "resvg": vr.RESVG_VERSION}.__getitem__,
    )
    monkeypatch.setattr(vr, "_reap_verovio_process", lambda _: True)

    def launch(cmd, *, cwd, **_kwargs):
        with monkeypatch.context() as ctx:
            ctx.chdir(cwd)
            ctx.setattr(sys, "argv", cmd[2:])
            worker.main()
        if missing:
            (cwd / f"{missing}-2.png").rename(cwd / "absent")
        return Mock(returncode=0)

    monkeypatch.setattr(vr.subprocess, "Popen", launch)
    args = (
        to_musicxml_text(score),
        vr.sample_layout_and_style(1, 1),
        tmp_path,
        tmp_path,
        vr.RenderGateLedger("verovio"),
    )
    with pytest.raises(ValueError, match="pinned text fonts"):
        vr.stage_verovio_subprocess(*args, note_controls=True)
    result = vr.stage_verovio_subprocess(
        *args, text_fonts=tmp_path, note_controls=True
    )
    if missing:
        assert isinstance(result, vr.RenderResult)
        assert result.gate.status == "dropped"
        assert result.pages == ()
    else:
        assert isinstance(result, vr.StagedVerovio)
        clean = [
            drawing(n).replace("Times, serif", "DejaVu Serif").encode()
            for n in (3, 4)
        ]
        assert [png for _, png in result.rendered] == clean
        assert [c.notes for c in result.controls] == [
            vr.NotePaint(
                svg.replace(
                    b'class="clef"',
                    b'class="clef" fill="#ff0000" color="#ff0000"',
                ),
                svg.replace(b'class="clef"', b'class="clef" opacity="0"'),
            )
            for svg in clean
        ]
