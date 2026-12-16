"""Opening credit controls on self-authored synthetic piano scores."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import replace

import pytest

from sheet_music_omr.model import AssembledScore
from sheet_music_omr.musicxml_reverse import from_musicxml_text
from sheet_music_omr.parser import parse_document
from sheet_music_omr.synthetic.headings import stack_opening_subtitles
from sheet_music_omr.synthetic.injector import inject_annotations


def _sample(*lines: str, later: bool = False):
    headings = "".join(f"heading: {json.dumps(s)}\n" for s in lines)
    late = 'heading: "Coda"\n' if later else ""
    source = (
        'format: text-score/2\ntitle: "Example"\ncomposer: "Fixture"\n'
        "key: 0\ntime: 4/4\nclefs: G2 F4\ncarry: octave\n"
        f"{headings}m 1\n1.1: C5f3/1\n2.1: C3/1\n"
        f"{late}m 2\n1.1: D5/1\n2.1: D3/1\n"
    )
    score = parse_document(source)
    assert isinstance(score, AssembledScore)
    return inject_annotations(score, seed="fixture", enabled_categories={"N6"})


@pytest.mark.parametrize("lines", [(), ("Song",), ("Song", "No. 4")])
def test_no_multiple_subtitles_preserves_original_bytes(lines):
    """Preserve exact historical input whenever there is no collision."""
    original = _sample(*lines)
    assert stack_opening_subtitles(original) is original


@pytest.mark.parametrize(
    "subtitles",
    [("No. 3", "Lento"), ("Duo & Trio", "Édition <2>", "Duo & Trio")],
)
def test_subtitles_share_one_block_without_changing_the_score(subtitles):
    """Keep repeats, order, escaping, notation and note attachments."""
    original = _sample("Prelude", *subtitles)
    result = stack_opening_subtitles(original)
    assert replace(result, musicxml=original.musicxml) == original
    old = ET.fromstring(original.musicxml)  # noqa: S314
    new = ET.fromstring(result.musicxml)  # noqa: S314
    assert len(old.findall("credit")) == 1 + len(subtitles)
    assert [c.text for c in new.findall("credit/credit-type")] == [
        "title",
        "subtitle",
    ]
    assert [c.text for c in new.findall("credit/credit-words")] == [
        "Prelude",
        "\n".join(subtitles),
    ]
    (old_part,) = old.findall("part")
    (new_part,) = new.findall("part")
    assert ET.tostring(old_part) == ET.tostring(new_part)
    assert from_musicxml_text(result.musicxml) == original.canonical_v2


def test_subtitles_cannot_relocate_a_later_heading():
    """Keep any non-opening heading attached to its measure."""
    with pytest.raises(ValueError, match="later heading"):
        stack_opening_subtitles(_sample("Song", "No. 2", "Andante", later=True))


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (b"Andante", b"Presto"),
        (b"subtitle", b"composer"),
        (b'page="1"', b'page="2"'),
        (b"Andante", b"Andante</credit-words><credit-words>extra"),
    ],
)
def test_ambiguous_credit_cannot_be_flattened(before, after):
    """Reject divergent text, page, role or multiplicity."""
    original = _sample("Song", "No. 2", "Andante")
    assert before in original.musicxml
    damaged = original.musicxml.replace(before, after, 1)
    with pytest.raises(ValueError, match="unambiguous"):
        stack_opening_subtitles(replace(original, musicxml=damaged))
