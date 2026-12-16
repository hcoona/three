"""Optional engraving of opening headings on synthetic piano scores."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .injector import InjectionResult


def stack_opening_subtitles(result: InjectionResult) -> InjectionResult:
    """Put multiple opening subtitles in one multiline engraving block.

    MuseScore can co-locate independent subtitle credits even if their
    input coordinates differ. Apply this once to generated MusicXML before
    freezing the shared renderer input. Verify each engine's output separately.
    """
    opening, *rest = result.score.blocks
    if any(block.headings for block in rest):
        msg = "a later heading cannot be moved to the opening"
        raise ValueError(msg)
    headings = [h.text for h in opening.headings]
    subtitles = headings[1:]
    if len(subtitles) <= 1:
        return result

    root = ET.fromstring(result.musicxml)  # noqa: S314 - injector output
    blocks = root.findall("credit")
    words = []
    for i, (credit, text) in enumerate(zip(blocks, headings, strict=True)):
        role = "title" if i == 0 else "subtitle"
        word = credit.find("credit-words")
        if (
            credit.attrib != {"page": "1"}
            or [child.tag for child in credit]
            != ["credit-type", "credit-words"]
            or credit.findtext("credit-type") != role
            or word is None
            or len(word)
            or word.text != text
            or text != text.strip()
            or text.splitlines() != [text]
        ):
            msg = "expected one unambiguous generated credit per opening line"
            raise ValueError(msg)
        words.append(word)

    words[1].text = "\n".join(subtitles)
    for credit in blocks[2:]:
        root.remove(credit)
    declaration, doctype, _ = result.musicxml.split(b"\n", 2)
    xml = b"\n".join(
        (declaration, doctype, ET.tostring(root, encoding="utf-8"), b"")
    )
    return replace(result, musicxml=xml)
