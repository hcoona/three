"""Read the selected systems of a two-reader W8 export before W9 scoring.

These are post-decoding results, including recovery. They are not the first
beams. In particular, the export does not record rejected beams, token counts
or every implicit repair. Never interpret defaults on reconstructed objects
as observations of those fields.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from typing import TYPE_CHECKING, cast

from sheet_music_omr.assembly import AssemblyStatus, validate_system_prefix
from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.edition import rebase_segment_to_origin
from sheet_music_omr.model import (
    FromOption,
    KeyOption,
    LenOption,
    Note,
    Rest,
    Spacer,
    SystemDocument,
    TimeOption,
    TimeSymbol,
    TimeSymbolOption,
    ToOption,
    Tuplet,
)
from sheet_music_omr.parser import parse_document
from sheet_music_omr.review import review_markers
from sheet_music_omr.semantics import carry_out, validate_document
from sheet_music_omr.timeline import build_timeline
from sheet_music_omr.training.asset_locks import TRAINDEV_GOLD_IDS
from sheet_music_omr.training.decoding import SystemDecodeResult
from sheet_music_omr.writer import write_carry_state, write_document

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from sheet_music_omr.model import Event
    from sheet_music_omr.timeline import Frame
    from sheet_music_omr.training.decoding import AbstentionReason

type Coordinate = tuple[int, int]
type SelectedSystems = dict[str, tuple[SystemDecodeResult, ...]]

_ARMS = ("arma_resumed", "armb_resumed")
_FLAGS = ("valid", "needs_person", "salvaged", "preceded_by_gap")
_FIELDS = frozenset(
    {
        *_FLAGS,
        "segment_id",
        "text",
        "carry_out_text",
        "raw_logprob",
        "abstention_reason",
    }
)
_FAILURES = (
    "length_cap",
    "parse_invalid",
    "duration_invalid",
    "assembly_prefix_invalid",
)


def _check(message: str, *, condition: bool) -> None:
    if not condition:
        raise ValueError(message)


def _event_content(event: Event) -> object:
    # Only flags on the same owner commute. Do not flatten tuplets, sort
    # chord members, or move a relation from one event to another.
    if isinstance(event, (Note, Rest)):
        return replace(event, flags=()), Counter(event.flags)
    if isinstance(event, Spacer):
        return replace(event, beams=()), Counter(event.beams)
    if isinstance(event, Tuplet):
        return replace(event, items=()), tuple(map(_event_content, event.items))
    return event


def _block_content(frame: Frame) -> object:
    block = frame.block
    # The timeline already resolved these options, including inherited
    # state. The remaining symbols, repeats, endings and barlines matter.
    effective = (KeyOption, TimeOption, LenOption, FromOption, ToOption)
    options = Counter(
        opt
        for opt in block.options
        if not isinstance(opt, effective)
        and not (
            isinstance(opt, TimeSymbolOption)
            and opt.symbol is TimeSymbol.NUMERIC
        )
    )
    lines = sorted(block.voices, key=lambda v: (v.staff, v.voice))
    return (
        replace(frame, block=replace(block, options=(), voices=())),
        options,
        tuple(
            (replace(v, events=()), tuple(map(_event_content, v.events)))
            for v in lines
        ),
    )


def _preserves_reading(doc: SystemDocument) -> bool:
    written = write_document(doc)
    other = parse_document(written)
    if not isinstance(other, SystemDocument) or validate_document(other):
        return False
    if write_document(other) != written:
        return False
    if doc == other:
        return True
    # A fixed point alone would also accept a writer that dropped a mark.
    return (
        replace(doc, blocks=()) == replace(other, blocks=())
        and tuple(map(_block_content, build_timeline(doc).frames))
        == tuple(map(_block_content, build_timeline(other).frames))
        and carry_out(doc) == carry_out(other)
    )


def _read_row(row: object) -> SystemDecodeResult:
    if not isinstance(row, dict) or row.keys() != _FIELDS:
        msg = "Expected all and only the saved system fields"
        raise ValueError(msg)
    _check(
        "Invalid system flag",
        condition=all(type(row[k]) is bool for k in _FLAGS),
    )
    prob = row["raw_logprob"]
    if prob is not None:
        _check(
            "Expected a finite system score",
            condition=type(prob) in (int, float) and math.isfinite(prob),
        )
    reason = row["abstention_reason"]
    if not row["valid"]:
        _check(
            "Inconsistent resumed abstention",
            condition=reason in _FAILURES
            and (prob is not None or reason == "parse_invalid")
            and all(
                row[k] is None for k in ("text", "carry_out_text", "segment_id")
            )
            and not any(row[k] for k in _FLAGS),
        )
        return SystemDecodeResult(
            valid=False,
            raw_logprob=prob,
            abstention_reason=cast("AbstentionReason", reason),
        )

    text = row["text"]
    _check(
        "Incomplete selected system",
        condition=isinstance(text, str)
        and reason is None
        and prob is not None
        and type(row["segment_id"]) is int,
    )
    doc = parse_document(text)
    if not isinstance(doc, SystemDocument) or validate_document(doc):
        msg = "Invalid selected system document"
        raise ValueError(msg)
    # Ordinary beams retain their original spelling. Verify the canonical
    # projection without replacing or requiring byte equality with that text.
    _check(
        "Inconsistent canonical notation",
        condition=_preserves_reading(doc),
    )
    _check(
        "Selected carry mismatch",
        condition=row["carry_out_text"] == write_carry_state(carry_out(doc)),
    )
    # W8 exported the reconstructed result: any local review marker had
    # already set the salvage flag. A later system can inherit review state.
    _check(
        "Inconsistent saved review state",
        condition=bool(review_markers(doc)) == row["salvaged"]
        and (not row["salvaged"] or row["needs_person"]),
    )
    return SystemDecodeResult(
        valid=True,
        document=doc,
        text=text,
        raw_logprob=prob,
        needs_person=row["needs_person"],
        salvaged=row["salvaged"],
        carry_out_text=row["carry_out_text"],
        segment_id=row["segment_id"],
        preceded_by_gap=row["preceded_by_gap"],
    )


def _check_restart(doc: SystemDocument) -> None:
    start = doc.carry_in
    _check(
        "Resumed segment must start at a barline",
        condition=start.measure == doc.blocks[0].number
        and not (start.offset or start.event_counts or start.open)
        and not start.accidentals,
    )


def _read_piece(
    rows: object, coords: tuple[Coordinate, ...], *, allow_salvage: bool
) -> tuple[SystemDecodeResult, ...]:
    if not isinstance(rows, list) or len(rows) != len(coords):
        msg = "Saved system count differs from blind crops"
        raise ValueError(msg)
    results = tuple(_read_row(row) for row in rows)
    segment: list[SystemDocument] = []
    number = 0
    for index, (result, coord) in enumerate(zip(results, coords, strict=True)):
        doc = result.document
        if doc is None:
            segment.clear()
            continue
        restart = index > 0 and not segment
        if restart:
            _check_restart(doc)
            number += 1
        _check(
            "Selected system order or segment mismatch",
            condition=(doc.page, doc.system) == coord
            and result.preceded_by_gap == restart
            and result.segment_id == number,
        )
        segment.append(doc)
        # The first visible crop can be on a later page. Only recovery
        # can rebase that first crop; ordinary decoding needs measure one.
        late_salvage = allow_salvage and result.salvaged and coord != (1, 1)
        prefix = (
            rebase_segment_to_origin(segment)
            if index or late_salvage
            else segment
        )
        status = validate_system_prefix(
            prefix[:-1], prefix[-1], is_final_system=index == len(rows) - 1
        ).status
        review = result.salvaged or status is AssemblyStatus.NEEDS_PERSON
        accepted = (AssemblyStatus.SUCCESS, AssemblyStatus.NEEDS_PERSON)
        _check(
            "Inconsistent selected prefix or review state",
            condition=status in accepted and result.needs_person == review,
        )
    return results


def _coordinates(coords: Sequence[Coordinate]) -> tuple[Coordinate, ...]:
    ordered = tuple(coords)
    last_page = last_system = 0
    for page, system in ordered:
        _check(
            "Expected ordered, one-based blind page and system numbers",
            condition=type(page) is int
            and type(system) is int
            and page > 0
            and page >= last_page
            and system == (last_system + 1 if page == last_page else 1),
        )
        last_page, last_system = page, system
    return ordered


def read_selected_systems(
    raw: bytes,
    *,
    expected_sha256: str,
    coordinates: Mapping[str, Sequence[Coordinate]],
) -> dict[str, SelectedSystems]:
    """Check both resumed readers against an independent pin and blind layout.

    The caller authenticates the report, settings and ordered crop digests.
    An abstention has no document coordinates; only the external pins bind
    those rows to their slots. Keep even pieces with no blind detections.
    This in-memory check grants no access to references or run directories.

    Raises:
        ValueError: If the export or its binding is inconsistent.
    """
    _check(
        "Saved digest mismatch",
        condition=isinstance(raw, bytes)
        and sha256(raw).hexdigest() == expected_sha256,
    )
    layout: dict[str, tuple[Coordinate, ...]] = {}
    for gid, coords in coordinates.items():
        _check("Repeated blind piece", condition=gid not in layout)
        layout[gid] = _coordinates(coords)
    _check(
        "Incomplete blind roster",
        condition=layout.keys() == TRAINDEV_GOLD_IDS,
    )
    try:
        data = json.loads(raw)
        # Require the original W8 writer's exact envelope, including the LF.
        # A duplicate JSON key cannot survive this round trip.
        encoded = json.dumps(data, indent=2, sort_keys=True, allow_nan=False)
    except ValueError, RecursionError:
        msg = "Invalid saved system JSON"
        raise ValueError(msg) from None
    _check(
        "Expected a two-reader W8 export",
        condition=(encoded + "\n").encode() == raw
        and isinstance(data, dict)
        and data.keys() == set(_ARMS),
    )
    result: dict[str, SelectedSystems] = {}
    for arm in _ARMS:
        pieces = data[arm]
        _check(
            "Saved reader roster mismatch",
            condition=isinstance(pieces, dict)
            and pieces.keys() == layout.keys(),
        )
        try:
            result[arm] = {
                gid: _read_piece(
                    pieces[gid], coords, allow_salvage=arm == "arma_resumed"
                )
                for gid, coords in layout.items()
            }
        except TextScoreError, OverflowError:
            msg = "Invalid saved notation or score"
            raise ValueError(msg) from None
    return result
