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
