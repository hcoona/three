"""Self-authored piano miniatures; symbolic checks do not establish ink."""

from xml.etree import ElementTree as ET

import pytest

from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.model import AssembledScore, Metronome, MetronomeUnit
from sheet_music_omr.musicxml_forward import ReviewRequiredError, to_musicxml
from sheet_music_omr.musicxml_reverse import from_musicxml_text
from sheet_music_omr.parser import parse_document
from sheet_music_omr.semantics import validate_document
from sheet_music_omr.synthetic.injector import inject_metronome_contrasts
from sheet_music_omr.writer import write_document

_HEADER = """format: text-score/2
key: 0
time: 2/4
clefs: G2 F4
carry: octave
"""
_UP = "F5/4[down] D5/4[down]"
_LOW = "A2/4[up] E3/4[up]"
_NATIVE = '<tempo "Lento"> '
_UNITS = (None, MetronomeUnit.HALF, MetronomeUnit.QUARTER, MetronomeUnit.EIGHTH)


def _score(upper=None, lower=None, *, bars=4, heading=False):
    text = _HEADER + ('heading: "Turning corners"\n' if heading else "")
    for bar in range(1, bars + 1):
        text += f"m {bar}\n1.1: {(upper or {}).get(bar, _UP)}\n"
        text += f"2.1: {(lower or {}).get(bar, _LOW)}\n"
    score = parse_document(text)
    assert isinstance(score, AssembledScore)
    return score


def _controls(score, *, seed="42", measure=2, rate=93):
    return inject_metronome_contrasts(
        score, seed=seed, measure=measure, per_minute=rate
    )


@pytest.mark.parametrize(
    "measure",
    [-1, 0, 5, True, False, 1.0, "1"],
    ids=["negative", "zero", "past-end", "true", "false", "float", "string"],
)
def test_rejects_invalid_measure(measure):
    """Do not clip a measure or accept an integer lookalike."""
    with pytest.raises(ValueError, match="measure"):
        _controls(_score(), measure=measure)


@pytest.mark.parametrize(
    "rate",
    [-1, 0, True, False, 93.0, "93"],
    ids=["negative", "zero", "true", "false", "float", "string"],
)
def test_rejects_invalid_per_minute(rate):
    """Only a positive integer is a valid printed rate."""
    with pytest.raises(ValueError, match="per_minute"):
        _controls(_score(), rate=rate)


def test_rejects_invalid_score():
    """Reject an underfilled measure outside the focus."""
    with pytest.raises(TextScoreError):
        _controls(_score({4: "E5/4"}))


def test_rejects_review_marker():
    """Do not bypass unresolved review elsewhere in the piece."""
    with pytest.raises(ReviewRequiredError):
        _controls(_score({1: "<?> " + _UP}))


@pytest.mark.parametrize(
    ("bar", "rate", "attack"),
    [(1, 1, _UP), (4, 93, "D5+F5/2")],
    ids=["first-minimum", "last-chord"],
)
def test_ordered_metronome_editions(bar, rate, attack):
    """Pin the metadata and the actual opening, including the control."""
    score = _score({bar: attack})
    cells = _controls(score, measure=bar, rate=rate)
    assert isinstance(cells, tuple)
    assert [(cell.measure, cell.mark) for cell in cells] == [
        (bar, Metronome(unit, rate) if unit else None) for unit in _UNITS
    ]
    for cell, beat in zip(cells, (None, "h", "q", "e"), strict=True):
        prefix = f'<tempo "" {beat}={rate}> ' if beat else ""
        assert cell.variant.score == _score({bar: prefix + attack})
    assert cells == _controls(score, measure=bar, rate=rate)


@pytest.mark.parametrize(
    ("bars", "seed", "native", "eligible"),
    [
        (4, "beat", 0, False),
        (4, "42", 0, True),
        (4, "42", 1, False),
        (16, "direction", 2, True),
        (16, "direction", 3, False),
        (16, "direction", 4, False),
    ],
    ids=["zero", "one", "filled", "below", "equal", "above"],
)
def test_requires_positive_n4_gap(bars, seed, native, eligible):
    """The isolated draws request zero, one and three tempos respectively."""
    upper = dict.fromkeys(range(3, 3 + native), _NATIVE + _UP)
    cells = _controls(_score(upper, bars=bars), seed=seed)
    if eligible:
        assert [
            cell.mark.unit if cell.mark else None for cell in cells
        ] == list(_UNITS)
    else:
        assert cells == ()


@pytest.mark.parametrize(
    ("upper", "lower"),
    [
        (_NATIVE + _UP, _LOW),
        ('F5/4 <tempo "" (q=78)> D5/4', _LOW),
        (_UP, 'A2/4 <tempo "Largo"> E3/4'),
    ],
    ids=["opening", "later-beat", "later-bass-text"],
)
def test_native_tempo_blocks_requested_measure(upper, lower):
    """A spare global budget cannot displace a local tempo."""
    score = _score({2: upper}, {2: lower}, bars=16)
    assert _controls(score, seed="direction") == ()


@pytest.mark.parametrize(
    ("upper", "lower"),
    [
        ("r/4 D5/4", _LOW),
        ("3:2{F5/8 E5/8 D5/8} E5/4", _LOW),
        (_UP + "\n1.2: G4/2", _LOW),
        ('<"calmo"> ' + _UP, _LOW),
        (_UP, "<mf> " + _LOW),
        ("E5/8[grace] " + _UP, _LOW),
        (_UP, "B2/8[grace] " + _LOW),
        ("F5/4[xs2] D5/4", _LOW),
        (_UP, "A2/4[xs1] E3/4"),
    ],
    ids=[
        "rest",
        "tuplet",
        "polyphony",
        "upper-word",
        "lower-dynamic",
        "upper-grace",
        "lower-grace",
        "cross-out",
        "cross-in",
    ],
)
def test_rejects_ambiguous_opening(upper, lower):
    """Do not fall forward to another attack or measure."""
    assert _controls(_score({2: upper}, {2: lower})) == ()


def test_requires_upper_voice_one():
    """A lone upper voice two is not voice one."""
    text = write_document(_score()).replace("1.1:", "1.2:")
    assert _controls(parse_document(text)) == ()


@pytest.mark.parametrize("extra", ["", "+A5"], ids=["single", "partial-chord"])
def test_rejects_incoming_tie(extra):
    """Even one continued pitch disqualifies the opening."""
    score = _score(
        {1: "E5/4 F5{tie@r1:start}/4", 2: f"F5{{tie@r1:end}}{extra}/2"}
    )
    assert _controls(score) == ()


def _edition(prefix=""):
    return _score(
        {
            1: '<"quieto"> E5/2[down]',
            2: prefix + "G5/4[down] <p> E5/4[down]",
            7: '<tempo "Andante" q=84> ' + _UP,
        },
        {3: "B2f4/4[up] D3/4[up]"},
        bars=16,
        heading=True,
    )


def test_preserves_whole_edition():
    """Change only the selected opening, even with room for two additions."""
    score = _edition()
    cells = _controls(score, seed="direction")
    prefixes = ("", '<tempo "" h=93> ', '<tempo "" q=93> ', '<tempo "" e=93> ')
    for cell, prefix in zip(cells, prefixes, strict=True):
        result = cell.variant
        expected = _edition(prefix)
        assert result.canonical_v2 == write_document(expected)
        assert result.score == expected
        assert validate_document(result.score) == ()
        assert result.musicxml == to_musicxml(expected)
        assert parse_document(from_musicxml_text(result.musicxml)) == expected
    assert score == _edition()


def test_metronome_musicxml():
    """Keep the printed rate fixed, not the quarter-note playback rate."""
    cells = _controls(_score())
    expected = (None, ("half", "186"), ("quarter", "93"), ("eighth", "46.5"))
    for cell, beat in zip(cells, expected, strict=True):
        result = cell.variant
        root = ET.fromstring(result.musicxml)  # noqa: S314 - own generated XML
        assert (
            parse_document(from_musicxml_text(result.musicxml)) == result.score
        )
        if beat is None:
            assert root.findall(".//direction") == []
            continue
        unit, sound = beat
        (direction,) = root.findall(".//direction")
        assert root.findall("./part/measure")[1][0] is direction
        assert direction.findtext("voice") == "1"
        assert direction.findtext("staff") == "1"
        assert direction.find(".//words") is None
        (mark,) = direction.findall("direction-type/metronome")
        assert mark.attrib == {}
        assert [(child.tag, child.text) for child in mark] == [
            ("beat-unit", unit),
            ("per-minute", "93"),
        ]
        (playback,) = direction.findall("sound")
        assert playback.get("tempo") == sound


def test_independent_metronome_logs():
    """Separate native marks from each edition's sole possible addition."""
    logs = []
    cells = _controls(_edition(), seed="direction")
    for cell, added in zip(cells, (0, 1, 1, 1), strict=True):
        result = cell.variant
        assert {k: v for k, v in result.native_counts.items() if v} == {
            "N1": 1,
            "N3": 1,
            "N4": 1,
            "N6": 1,
        }
        assert result.injected_counts["N4"] == added
        assert sum(result.injected_counts.values()) == added
        assert result.injected_by_measure == ({2: {"N4": 1}} if added else {})
        logs.extend(
            (
                result.native_counts,
                result.injected_counts,
                result.injected_by_measure,
                *result.injected_by_measure.values(),
            )
        )
    assert len({id(log) for log in logs}) == len(logs)
