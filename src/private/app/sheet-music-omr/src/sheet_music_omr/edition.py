"""Immutable first-reading snapshots, whole-edition rebinding and segments.

Implements OMR-REQ-032(a) and (c) against ``ScoreObservations.tla``,
``ScoreMeaning.tla``, ``OMR.tla`` and ``Evaluation.tla``:

- ``FirstReading`` freezes the first-pass recognition output ``P0`` so later
  edits or review-marker resolutions never mutate blind evaluation evidence.
- ``rebind_score_edition`` applies system replacements and marker resolutions
  on a separate ``WorkingEdition``, recomputing ``(key, time, clefs)`` and
  ``carry-in`` headers across all systems ``1..N`` before running whole-score
  ``assemble`` and MusicXML round-trip validation (preventing both
  ``RevisionWitness`` cross-system accidental drift and ``EndingWitness``
  remote ``{tie-in}``/``arc`` invalidation).
- ``rebase_segment_to_origin`` and ``prune_segment_cut_tails`` normalize
  post-gap contiguous blind segments onto origin measure numbering so
  ``validate_system_prefix`` and ``assemble`` check segment-local invariants
  without weakening ``assembly.py``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import TYPE_CHECKING, cast

from sheet_music_omr.assembly import (
    AssemblyResult,
    AssemblyStatus,
    SourceDiagnostic,
    assemble,
    header_state_after,
    validate_system_prefix,
)
from sheet_music_omr.diagnostics import Location, TextScoreError, assembly
from sheet_music_omr.lexical import format_rational
from sheet_music_omr.model import (
    ArpeggioRelation,
    Beam,
    BeamState,
    CarryMode,
    CarryState,
    Clef,
    ClefChange,
    DashesEnd,
    DashesStart,
    EndpointRole,
    ExtendedTrillRelation,
    FromOption,
    Grace,
    HairpinEnd,
    HairpinStart,
    KeyOption,
    LenOption,
    LineEnd,
    LineStart,
    MeasureBlock,
    MeasureRest,
    Meter,
    Note,
    OttavaEnd,
    OttavaStart,
    PedalAction,
    PedalLine,
    Rest,
    SlurRelation,
    Spacer,
    SystemDocument,
    TimedReview,
    TimeOption,
    ToOption,
    TremoloRelation,
    TremoloRole,
    TrillEnd,
    Tuplet,
    UntimedReview,
    VoiceLine,
)
from sheet_music_omr.musicxml_forward import (
    ReviewRequiredError,
    to_musicxml_text,
)
from sheet_music_omr.musicxml_reverse import MusicXmlError, from_musicxml
from sheet_music_omr.parser import parse_document
from sheet_music_omr.relations import analyze_relations, new_order
from sheet_music_omr.semantics import carry_out, validate_document
from sheet_music_omr.timeline import Frame, build_timeline, event_duration
from sheet_music_omr.writer import (
    write_carry_state,
    write_document,
    write_event,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from sheet_music_omr.model import Event, MeasureOption, NoteFlag, TupletItem


@dataclass(frozen=True, slots=True)
class FirstReading:
    """Immutable first-pass recognition snapshot ``P0``."""

    systems: tuple[SystemDocument | None, ...]
    raw_texts: tuple[str | None, ...]
    abstention_reasons: tuple[str | None, ...]

    @classmethod
    def from_system_texts(
        cls,
        texts: Sequence[str | None],
        abstention_reasons: Sequence[str | None] | None = None,
    ) -> FirstReading:
        """Parse valid system texts and record abstentions without mutation."""
        reasons = (
            tuple(abstention_reasons)
            if abstention_reasons is not None
            else tuple(
                None if t is not None else "parse_invalid" for t in texts
            )
        )
        if len(reasons) != len(texts):
            msg = "abstention_reasons length must match texts length"
            raise ValueError(msg)
        parsed: list[SystemDocument | None] = []
        norm_reasons: list[str | None] = []
        raw_out: list[str | None] = []
        for txt, reason in zip(texts, reasons, strict=True):
            if txt is None:
                parsed.append(None)
                raw_out.append(None)
                norm_reasons.append(reason or "parse_invalid")
                continue
            doc = parse_document(txt)
            if not isinstance(doc, SystemDocument):
                msg = "FirstReading requires SystemDocument slices"
                raise TypeError(msg)
            parsed.append(doc)
            raw_out.append(write_document(doc))
            norm_reasons.append(None)
        return cls(
            systems=tuple(parsed),
            raw_texts=tuple(raw_out),
            abstention_reasons=tuple(norm_reasons),
        )


@dataclass(frozen=True, slots=True)
class WorkingEdition:
    """Whole-score rebound edition isolated from ``first_reading`` (``P0``)."""

    first_reading: FirstReading
    systems: tuple[SystemDocument, ...]
    status: AssemblyStatus
    assembly: AssemblyResult | None
    musicxml_text: str | None
    unresolved_abstentions: tuple[int, ...]
    diagnostics: tuple[SourceDiagnostic, ...]


def _render_events_with_resolutions(
    events: Sequence[Event | TupletItem],
    resolutions: Mapping[int, str],
    counter: list[int],
) -> list[str]:
    rendered: list[str] = []
    for ev in events:
        if isinstance(ev, TimedReview | UntimedReview):
            idx = counter[0]
            counter[0] += 1
            if idx in resolutions:
                rep = resolutions[idx].strip()
                if rep:
                    rendered.append(rep)
            else:
                rendered.append(write_event(ev))
        elif isinstance(ev, Tuplet):
            inner = " ".join(
                _render_events_with_resolutions(ev.items, resolutions, counter)
            )
            rendered.append(f"{ev.actual}:{ev.normal}{{{inner}}}")
        else:
            rendered.append(write_event(ev))
    return rendered


def _apply_marker_resolutions_to_system(  # noqa: C901, PLR0912
    sys_idx: int,
    doc: SystemDocument,
    marker_resolutions: Mapping[tuple[int, int, int, int, int], str],
    used_keys: set[tuple[int, int, int, int, int]],
) -> SystemDocument:
    """Rewrite targeted review markers in ``doc`` and re-parse canonically."""
    if not marker_resolutions:
        return doc
    canon_lines = write_document(doc).splitlines()
    block_lookup: dict[tuple[int, int, int], str] = {}
    changed = False
    for blk in doc.blocks:
        for vline in blk.voices:
            per_idx = {
                m_idx: rep
                for (
                    s_i,
                    m_no,
                    st,
                    vc,
                    m_idx,
                ), rep in marker_resolutions.items()
                if (s_i, m_no, st, vc)
                == (sys_idx, blk.number, vline.staff, vline.voice)
            }
            if not per_idx:
                continue
            counter = [0]
            pieces = _render_events_with_resolutions(
                vline.events, per_idx, counter
            )
            for m_idx in per_idx:
                if 0 <= m_idx < counter[0]:
                    used_keys.add(
                        (sys_idx, blk.number, vline.staff, vline.voice, m_idx)
                    )
            block_lookup[(blk.number, vline.staff, vline.voice)] = (
                f"{vline.staff}.{vline.voice}: {' '.join(pieces)}"
            )
            changed = True
    if not changed:
        return doc
    cur_m: int | None = None
    out_lines: list[str] = []
    for line in canon_lines:
        if line.startswith("m "):
            cur_m = int(line.split()[1])
            out_lines.append(line)
            continue
        if cur_m is not None and ": " in line:
            prefix = line.split(": ", 1)[0]
            if "." in prefix:
                s_str, v_str = prefix.split(".", 1)
                if s_str.isdigit() and v_str.isdigit():
                    key = (cur_m, int(s_str), int(v_str))
                    if key in block_lookup:
                        out_lines.append(block_lookup[key])
                        continue
        out_lines.append(line)
    reparsed = parse_document("\n".join(out_lines) + "\n")
    if not isinstance(reparsed, SystemDocument):
        msg = "marker resolution did not produce a SystemDocument"
        raise TypeError(msg)
    return replace(
        reparsed,
        blocks=tuple(
            replace(r_blk, options=orig_blk.options)
            for orig_blk, r_blk in zip(doc.blocks, reparsed.blocks, strict=True)
        ),
    )


def _rebind_system_header_and_carry(
    doc: SystemDocument,
    previous: SystemDocument | None,
) -> SystemDocument:
    """Recompute ``doc`` header, carry-in and bar numbers from ``previous``."""
    if previous is None:
        init_carry = CarryState(1, Fraction(0), (), doc.carry, (), ())
        expected_first_m = 1
        rebound = replace(doc, carry_in=init_carry)
    else:
        exp_key, exp_meter, exp_clefs = header_state_after(previous)
        exp_carry = carry_out(previous)
        expected_first_m = exp_carry.measure
        rebound = replace(
            doc,
            key=exp_key,
            time=exp_meter,
            clefs=exp_clefs,
            carry=exp_carry.accidental_scope,
            carry_in=exp_carry,
        )
    if doc.blocks and doc.blocks[0].number != expected_first_m:
        delta_m = expected_first_m - doc.blocks[0].number
        shifted_blocks = tuple(
            replace(blk, number=blk.number + delta_m) for blk in doc.blocks
        )
        rebound = replace(rebound, blocks=shifted_blocks)
    reparsed = parse_document(write_document(rebound))
    if not isinstance(reparsed, SystemDocument):
        msg = "rebound system slice is not a SystemDocument"
        raise TypeError(msg)
    return reparsed


def rebind_score_edition(  # noqa: C901, PLR0911, PLR0912
    first_reading: FirstReading,
    *,
    system_replacements: Mapping[int, str | SystemDocument] | None = None,
    marker_resolutions: Mapping[tuple[int, int, int, int, int], str]
    | None = None,
) -> WorkingEdition:
    """Recompute all downstream carries and revalidate the whole edition."""
    repls = system_replacements or {}
    resolutions = marker_resolutions or {}
    n_sys = len(first_reading.systems)
    for idx in repls:
        if not 0 <= idx < n_sys:
            msg = f"replacement system index {idx} out of range 0..{n_sys - 1}"
            raise IndexError(msg)

    working: list[SystemDocument | None] = list(first_reading.systems)
    diags: list[SourceDiagnostic] = []
    for idx, item in sorted(repls.items()):
        src_name = f"#{idx + 1}"
        try:
            doc = parse_document(item) if isinstance(item, str) else item
        except TextScoreError as exc:
            diags.extend(SourceDiagnostic(src_name, d) for d in exc.diagnostics)
            return WorkingEdition(
                first_reading=first_reading,
                systems=(),
                status=AssemblyStatus.FAILED,
                assembly=None,
                musicxml_text=None,
                unresolved_abstentions=(),
                diagnostics=tuple(diags),
            )
        if not isinstance(doc, SystemDocument):
            diag = assembly(
                "document_kind",
                "system replacement must be a SystemDocument",
                doc.location,
            )
            return WorkingEdition(
                first_reading=first_reading,
                systems=(),
                status=AssemblyStatus.FAILED,
                assembly=None,
                musicxml_text=None,
                unresolved_abstentions=(),
                diagnostics=(SourceDiagnostic(src_name, diag),),
            )
        working[idx] = doc

    unresolved = tuple(i for i, d in enumerate(working) if d is None)
    if unresolved:
        for i in unresolved:
            reason = first_reading.abstention_reasons[i] or "abstained"
            diag = assembly(
                "abstention_unresolved",
                f"system #{i + 1} remains abstained ({reason})",
                Location(1, 1),
            )
            diags.append(SourceDiagnostic(f"#{i + 1}", diag))
        return WorkingEdition(
            first_reading=first_reading,
            systems=(),
            status=AssemblyStatus.NEEDS_PERSON,
            assembly=None,
            musicxml_text=None,
            unresolved_abstentions=unresolved,
            diagnostics=tuple(diags),
        )

    used_keys: set[tuple[int, int, int, int, int]] = set()
    rebound_systems: list[SystemDocument] = []
    for idx, doc_opt in enumerate(working):
        assert doc_opt is not None  # noqa: S101
        src_name = f"#{idx + 1}"
        try:
            resolved_doc = _apply_marker_resolutions_to_system(
                idx, doc_opt, resolutions, used_keys
            )
            prev_doc = rebound_systems[-1] if rebound_systems else None
            rebound_doc = _rebind_system_header_and_carry(
                resolved_doc, prev_doc
            )
        except (TextScoreError, ValueError) as exc:
            if isinstance(exc, TextScoreError):
                diags.extend(
                    SourceDiagnostic(src_name, d) for d in exc.diagnostics
                )
            else:
                diags.append(
                    SourceDiagnostic(
                        src_name,
                        assembly("rebind", str(exc), Location(1, 1)),
                    )
                )
            return WorkingEdition(
                first_reading=first_reading,
                systems=tuple(rebound_systems),
                status=AssemblyStatus.FAILED,
                assembly=None,
                musicxml_text=None,
                unresolved_abstentions=(),
                diagnostics=tuple(diags),
            )
        val_errs = validate_document(rebound_doc)
        if val_errs:
            diags.extend(SourceDiagnostic(src_name, d) for d in val_errs)
            return WorkingEdition(
                first_reading=first_reading,
                systems=tuple(rebound_systems),
                status=AssemblyStatus.FAILED,
                assembly=None,
                musicxml_text=None,
                unresolved_abstentions=(),
                diagnostics=tuple(diags),
            )
        rebound_systems.append(rebound_doc)

    unused = sorted(set(resolutions) - used_keys)
    if unused:
        diag = assembly(
            "unknown_marker",
            f"unmatched review-marker resolution target: {unused[0]!r}",
            Location(1, 1),
        )
        return WorkingEdition(
            first_reading=first_reading,
            systems=tuple(rebound_systems),
            status=AssemblyStatus.FAILED,
            assembly=None,
            musicxml_text=None,
            unresolved_abstentions=(),
            diagnostics=(SourceDiagnostic("#1", diag),),
        )

    joined = assemble(rebound_systems)
    if joined.status is not AssemblyStatus.SUCCESS or joined.score is None:
        return WorkingEdition(
            first_reading=first_reading,
            systems=tuple(rebound_systems),
            status=joined.status,
            assembly=joined,
            musicxml_text=None,
            unresolved_abstentions=(),
            diagnostics=joined.diagnostics,
        )

    try:
        xml_text = to_musicxml_text(joined.score)
        _ = from_musicxml(xml_text)
    except (ReviewRequiredError, MusicXmlError, TextScoreError) as exc:
        diag = assembly("interchange", str(exc), Location(1, 1))
        return WorkingEdition(
            first_reading=first_reading,
            systems=tuple(rebound_systems),
            status=AssemblyStatus.FAILED,
            assembly=joined,
            musicxml_text=None,
            unresolved_abstentions=(),
            diagnostics=(*joined.diagnostics, SourceDiagnostic("#1", diag)),
        )

    return WorkingEdition(
        first_reading=first_reading,
        systems=tuple(rebound_systems),
        status=AssemblyStatus.SUCCESS,
        assembly=joined,
        musicxml_text=xml_text,
        unresolved_abstentions=(),
        diagnostics=joined.diagnostics,
    )


def rebase_segment_to_origin(
    segment: Sequence[SystemDocument],
) -> tuple[SystemDocument, ...]:
    """Shift a barline-rooted contiguous segment onto measure ``1`` origin."""
    if not segment:
        return ()
    first = segment[0]
    if not first.blocks:
        return tuple(segment)
    delta = first.blocks[0].number - 1
    out: list[SystemDocument] = []
    for idx, doc in enumerate(segment, start=1):
        cin = doc.carry_in
        shifted_open = tuple(
            replace(
                op,
                start=replace(
                    op.start, measure=max(1, op.start.measure - delta)
                ),
            )
            for op in cin.open
        )
        shifted_cin = replace(
            cin,
            measure=max(1, cin.measure - delta),
            open=shifted_open,
        )
        shifted_blocks = tuple(
            replace(blk, number=max(1, blk.number - delta))
            for blk in doc.blocks
        )
        out.append(
            replace(
                doc,
                page=1,
                system=idx,
                carry_in=shifted_cin,
                blocks=shifted_blocks,
            )
        )
    return tuple(out)


def _strip_open_starts_in_flags(
    flags: tuple[NoteFlag, ...],
    open_labels: frozenset[int],
) -> tuple[NoteFlag, ...]:
    kept: list[NoteFlag] = []
    for fl in flags:
        if (
            isinstance(fl, SlurRelation | ExtendedTrillRelation)
            and fl.role is EndpointRole.START
            and fl.label in open_labels
        ):
            continue
        if (
            isinstance(fl, TremoloRelation)
            and fl.role is TremoloRole.TWO_START
            and fl.label in open_labels
        ):
            continue
        kept.append(fl)
    return tuple(kept)


def _strip_open_starts_in_event(
    ev: Event | TupletItem,
    open_labels: frozenset[int],
) -> Event | TupletItem | None:
    if isinstance(ev, Note):
        pitches = tuple(
            replace(
                p,
                tie_start=(None if p.tie_start in open_labels else p.tie_start),
                arc_starts=tuple(
                    a for a in p.arc_starts if a not in open_labels
                ),
            )
            for p in ev.pitches
        )
        had_open_trem = any(
            isinstance(fl, TremoloRelation)
            and fl.role is TremoloRole.TWO_START
            and fl.label in open_labels
            for fl in ev.flags
        )
        new_dur = (
            replace(ev.duration, base=ev.duration.base * 2)
            if had_open_trem
            else ev.duration
        )
        return replace(
            ev,
            duration=new_dur,
            pitches=pitches,
            flags=_strip_open_starts_in_flags(ev.flags, open_labels),
        )
    if isinstance(ev, Tuplet):
        items = tuple(
            cast("TupletItem", rew)
            for it in ev.items
            if (rew := _strip_open_starts_in_event(it, open_labels)) is not None
        )
        return replace(ev, items=items)
    if isinstance(ev, HairpinStart | OttavaStart | DashesStart | LineStart):
        return None if ev.label in open_labels else ev
    if (
        isinstance(ev, PedalLine)
        and ev.action in {PedalAction.LINE_START, PedalAction.LINE_CHANGE}
        and ev.label in open_labels
    ):
        return None
    return ev


def prune_segment_cut_tails(
    segment: Sequence[SystemDocument],
) -> tuple[SystemDocument, ...]:
    """Close right-edge open spanners/fragments before an abstained cut."""
    rebased = list(rebase_segment_to_origin(segment))
    if not rebased:
        return ()
    last = rebased[-1]
    tl = build_timeline(last)
    # Drop an unclosed trailing split-measure fragment when complete bars exist
    if tl.frames and not tl.frames[-1].owns_end and len(last.blocks) > 1:
        last = replace(last, blocks=last.blocks[:-1])
        rebased[-1] = last
    elif tl.frames and not tl.frames[-1].owns_end:
        # Single incomplete bar fragment cannot close on its own
        return tuple(rebased[:-1])
    # Strip any relation start in ``last`` that remains open at ``carry_out``
    for _ in range(3):
        val_errs = validate_document(last)
        if val_errs:
            return tuple(rebased[:-1])
        cout = carry_out(last)
        if not cout.open:
            break
        open_labels = frozenset(op.label for op in cout.open)
        new_blocks: list[MeasureBlock] = []
        for blk in last.blocks:
            opts = tuple(o for o in blk.options if not isinstance(o, ToOption))
            new_voices = []
            for vl in blk.voices:
                evs = tuple(
                    rew
                    for ev in vl.events
                    if (rew := _strip_open_starts_in_event(ev, open_labels))
                    is not None
                )
                new_voices.append(replace(vl, events=evs))
            new_blocks.append(
                replace(blk, options=opts, voices=tuple(new_voices))
            )
        cand_last = replace(last, blocks=tuple(new_blocks))
        # Renumber remaining local relation labels canonically via round-trip
        try:
            last = _renumber_local_relations(cand_last)
        except TextScoreError, ValueError:
            return tuple(rebased[:-1])
        rebased[-1] = last
    return tuple(rebased)


def _renumber_local_relations(doc: SystemDocument) -> SystemDocument:  # noqa: C901
    """Compact remaining ``@rN`` labels in semantic relation order."""
    analysis = analyze_relations(doc, build_timeline(doc))
    relations = analysis.relations.values()
    used = {r.label for r in relations if r.carried is not None}
    mapping: dict[int, int] = {lbl: lbl for lbl in used}
    for relation in sorted(
        (r for r in relations if r.carried is None), key=new_order
    ):
        expected = next(n for n in range(1, len(used) + 2) if n not in used)
        used.add(expected)
        mapping[relation.label] = expected
    next_fallback = (max(used) + 1) if used else 1

    def map_lbl(old: int) -> int:
        nonlocal next_fallback
        if old not in mapping:
            mapping[old] = next_fallback
            next_fallback += 1
        return mapping[old]

    def rw_ev(ev: Event | TupletItem) -> Event | TupletItem:
        if isinstance(ev, Note):
            ps = tuple(
                replace(
                    p,
                    tie_end=(None if p.tie_end is None else map_lbl(p.tie_end)),
                    tie_start=(
                        None if p.tie_start is None else map_lbl(p.tie_start)
                    ),
                    arc_starts=tuple(map_lbl(a) for a in p.arc_starts),
                )
                for p in ev.pitches
            )
            fls: list[NoteFlag] = []
            for fl in ev.flags:
                if isinstance(
                    fl,
                    SlurRelation
                    | TremoloRelation
                    | ArpeggioRelation
                    | ExtendedTrillRelation,
                ):
                    fls.append(replace(fl, label=map_lbl(fl.label)))
                else:
                    fls.append(fl)
            return replace(ev, pitches=ps, flags=tuple(fls))
        if isinstance(ev, Tuplet):
            return replace(
                ev,
                items=tuple(cast("TupletItem", rw_ev(it)) for it in ev.items),
            )
        if isinstance(
            ev,
            HairpinStart
            | HairpinEnd
            | OttavaStart
            | OttavaEnd
            | PedalLine
            | DashesStart
            | DashesEnd
            | LineStart
            | LineEnd
            | TrillEnd,
        ):
            return replace(ev, label=map_lbl(ev.label))
        return ev

    blocks = tuple(
        replace(
            blk,
            voices=tuple(
                replace(vl, events=tuple(rw_ev(e) for e in vl.events))  # type: ignore[arg-type]
                for vl in blk.voices
            ),
        )
        for blk in doc.blocks
    )
    rebuilt = replace(doc, blocks=blocks)
    parsed = parse_document(write_document(rebuilt))
    if not isinstance(parsed, SystemDocument):
        msg = "expected SystemDocument after relation compaction"
        raise TypeError(msg)
    return parsed


_RAW_MEASURE_HDR_RE = re.compile(r"^m ([1-9][0-9]*)(?:\s+(.*))?$")


def _fmt_clef(c: Clef) -> str:
    return f"{c.sign.value}{c.line}" + {1: "+8", -1: "-8"}.get(
        c.octave_change, ""
    )


def _split_raw_system_text(
    raw_txt: str,
) -> tuple[list[str], list[tuple[int, str, list[str]]]] | None:
    lines = [ln.rstrip() for ln in raw_txt.splitlines()]
    hdr: list[str] = []
    blocks: list[tuple[int, str, list[str]]] = []
    cur_m: int | None = None
    cur_opt = ""
    cur_body: list[str] = []
    for ln in lines:
        if not ln:
            continue
        m = _RAW_MEASURE_HDR_RE.match(ln)
        if m is not None:
            if cur_m is not None:
                blocks.append((cur_m, cur_opt, cur_body))
            cur_m = int(m.group(1))
            cur_opt = (m.group(2) or "").strip()
            cur_body = []
        elif cur_m is None:
            hdr.append(ln)
        else:
            cur_body.append(ln)
    if cur_m is not None:
        blocks.append((cur_m, cur_opt, cur_body))
    if not blocks:
        return None
    return hdr, blocks


_ASCII_SPACE = 0x20
_ASCII_DEL = 0x7F


def _sanitize_candidate_body(body_lines: Sequence[str]) -> str:
    joined = " | ".join(ln.strip() for ln in body_lines if ln.strip())
    ascii_clean = "".join(
        ch for ch in joined if _ASCII_SPACE <= ord(ch) < _ASCII_DEL
    )
    compact = " ".join(ascii_clean.split())
    return compact[:180]


def _collect_block_started_labels(blk: MeasureBlock) -> set[int]:  # noqa: C901
    started: set[int] = set()

    def scan(ev: Event | TupletItem) -> None:
        if isinstance(ev, Note):
            for p in ev.pitches:
                if p.tie_start is not None:
                    started.add(p.tie_start)
                started.update(p.arc_starts)
            for fl in ev.flags:
                if (
                    isinstance(fl, SlurRelation | ExtendedTrillRelation)
                    and fl.role is EndpointRole.START
                ) or (
                    isinstance(fl, TremoloRelation)
                    and fl.role is TremoloRole.TWO_START
                ):
                    started.add(fl.label)
        elif isinstance(ev, Tuplet):
            for it in ev.items:
                scan(it)
        elif isinstance(
            ev, HairpinStart | OttavaStart | DashesStart | LineStart
        ) or (
            isinstance(ev, PedalLine) and ev.action is PedalAction.LINE_START
        ):
            started.add(ev.label)

    for vl in blk.voices:
        for ev in vl.events:
            scan(ev)
    return started


def _strip_dangling_left_ends_in_block(
    blk: MeasureBlock,
) -> MeasureBlock:
    """Drop relation ends and cross-bar beam tails lacking a local start."""
    local_starts = _collect_block_started_labels(blk)

    def rw_item(ev: Event | TupletItem) -> Event | TupletItem | None:
        if isinstance(ev, Note):
            ps = tuple(
                replace(
                    p,
                    tie_end=(p.tie_end if p.tie_end in local_starts else None),
                )
                for p in ev.pitches
            )
            had_dangling_trem = any(
                isinstance(fl, TremoloRelation)
                and fl.role is TremoloRole.TWO_END
                and fl.label not in local_starts
                for fl in ev.flags
            )
            new_dur = (
                replace(ev.duration, base=ev.duration.base * 2)
                if had_dangling_trem
                else ev.duration
            )
            fls = tuple(
                fl
                for fl in ev.flags
                if not (
                    (
                        isinstance(fl, SlurRelation | ExtendedTrillRelation)
                        and fl.role is not EndpointRole.START
                        and fl.label not in local_starts
                    )
                    or (
                        isinstance(fl, TremoloRelation)
                        and fl.role is TremoloRole.TWO_END
                        and fl.label not in local_starts
                    )
                )
            )
            return replace(ev, duration=new_dur, pitches=ps, flags=fls)
        if isinstance(ev, Tuplet):
            its = tuple(
                cast("TupletItem", r)
                for it in ev.items
                if (r := rw_item(it)) is not None
            )
            return replace(ev, items=its)
        if isinstance(
            ev, HairpinEnd | OttavaEnd | DashesEnd | LineEnd | TrillEnd
        ):
            return ev if ev.label in local_starts else None
        if (
            isinstance(ev, PedalLine)
            and ev.action is not PedalAction.LINE_START
        ):
            return ev if ev.label in local_starts else None
        return ev

    rel_cleaned = replace(
        blk,
        voices=tuple(
            replace(
                vl,
                events=tuple(
                    cast("Event", r)
                    for ev in vl.events
                    if (r := rw_item(ev)) is not None
                ),
            )
            for vl in blk.voices
        ),
    )
    return _strip_subrun_boundary_beams(
        (rel_cleaned,), strip_left=True, strip_right=False
    )[0]


def _prune_doc_open_right_edge(  # noqa: PLR0911
    doc: SystemDocument, *, compact_labels: bool = True
) -> SystemDocument | None:
    """Close open right-edge relations and beams before a ``?(R)`` bar."""
    if not doc.blocks:
        return doc
    cur = replace(
        doc,
        blocks=tuple(
            _strip_subrun_boundary_beams(
                doc.blocks, strip_left=False, strip_right=True
            )
        ),
    )
    carry_in_labels = {op.label for op in cur.carry_in.open}
    for _ in range(3):
        try:
            compacted = _renumber_local_relations(cur)
        except TextScoreError, ValueError:
            return None
        if validate_document(compacted):
            return None
        open_labels = (
            _open_labels_entering_block(cur, len(cur.blocks)) - carry_in_labels
        )
        if not open_labels:
            return compacted if compact_labels else cur
        new_blocks: list[MeasureBlock] = []
        for blk in cur.blocks:
            opts = tuple(o for o in blk.options if not isinstance(o, ToOption))
            vls = tuple(
                replace(
                    vl,
                    events=tuple(
                        cast("Event", rew)
                        for ev in vl.events
                        if (rew := _strip_open_starts_in_event(ev, open_labels))
                        is not None
                    ),
                )
                for vl in blk.voices
            )
            new_blocks.append(replace(blk, options=opts, voices=vls))
        cur = replace(cur, blocks=tuple(new_blocks))
    try:
        final_compacted = _renumber_local_relations(cur)
    except TextScoreError, ValueError:
        return None
    if validate_document(final_compacted):
        return None
    return final_compacted if compact_labels else cur


def _max_relation_label_in_doc(doc: SystemDocument) -> int:  # noqa: C901
    max_lbl = max((op.label for op in doc.carry_in.open), default=0)

    def scan(ev: Event | TupletItem) -> None:
        nonlocal max_lbl
        if isinstance(ev, Note):
            for p in ev.pitches:
                for t_l in (p.tie_end, p.tie_start, *p.arc_starts):
                    if t_l is not None and t_l > max_lbl:
                        max_lbl = t_l
            for fl in ev.flags:
                if isinstance(
                    fl,
                    SlurRelation
                    | TremoloRelation
                    | ArpeggioRelation
                    | ExtendedTrillRelation,
                ):
                    max_lbl = max(max_lbl, fl.label)
        elif isinstance(ev, Tuplet):
            for it in ev.items:
                scan(it)
        elif isinstance(
            ev,
            HairpinStart
            | HairpinEnd
            | OttavaStart
            | OttavaEnd
            | PedalLine
            | DashesStart
            | DashesEnd
            | LineStart
            | LineEnd
            | TrillEnd,
        ):
            max_lbl = max(max_lbl, ev.label)

    for blk in doc.blocks:
        for vl in blk.voices:
            for ev in vl.events:
                scan(ev)
    return max_lbl


def _shift_block_relation_labels(
    blk: MeasureBlock,
    offset: int,
    *,
    only_labels: frozenset[int] | None = None,
) -> MeasureBlock:
    if offset <= 0:
        return blk

    def sh(lbl: int) -> int:
        return (
            lbl + offset if only_labels is None or lbl in only_labels else lbl
        )

    def rw(ev: Event | TupletItem) -> Event | TupletItem:
        if isinstance(ev, Note):
            ps = tuple(
                replace(
                    p,
                    tie_end=(None if p.tie_end is None else sh(p.tie_end)),
                    tie_start=(
                        None if p.tie_start is None else sh(p.tie_start)
                    ),
                    arc_starts=tuple(sh(a) for a in p.arc_starts),
                )
                for p in ev.pitches
            )
            fls = tuple(
                replace(fl, label=sh(fl.label))
                if isinstance(
                    fl,
                    SlurRelation
                    | TremoloRelation
                    | ArpeggioRelation
                    | ExtendedTrillRelation,
                )
                else fl
                for fl in ev.flags
            )
            return replace(ev, pitches=ps, flags=fls)
        if isinstance(ev, Tuplet):
            return replace(
                ev, items=tuple(cast("TupletItem", rw(it)) for it in ev.items)
            )
        if isinstance(
            ev,
            HairpinStart
            | HairpinEnd
            | OttavaStart
            | OttavaEnd
            | PedalLine
            | DashesStart
            | DashesEnd
            | LineStart
            | LineEnd
            | TrillEnd,
        ):
            return replace(ev, label=sh(ev.label))
        return ev

    return replace(
        blk,
        voices=tuple(
            replace(vl, events=tuple(cast("Event", rw(e)) for e in vl.events))
            for vl in blk.voices
        ),
    )


def _build_salvage_header_doc(  # noqa: C901, PLR0911, PLR0912, PLR0915
    hdr_lines: Sequence[str],
    m_start: int,
    segment_systems: Sequence[SystemDocument],
    *,
    expected_page_system: tuple[int, int],
    allow_self_header_restamp: bool,
) -> SystemDocument | None:
    if segment_systems:
        prev = segment_systems[-1]
        if expected_page_system <= (prev.page, prev.system):
            return None
        cout = carry_out(prev)
        key, meter, clefs = header_state_after(prev)
        prev_len_opt = (
            next(
                (
                    o
                    for o in prev.blocks[-1].options
                    if isinstance(o, LenOption)
                ),
                None,
            )
            if cout.offset > 0 and prev.blocks
            else None
        )
        split_tot = (
            prev_len_opt.value
            if prev_len_opt is not None
            else Fraction(meter.numerator, meter.denominator)
        )
        rem_len = split_tot - cout.offset
        if rem_len <= 0:
            return None
        from_sfx = (
            f" from={format_rational(cout.offset)}" if cout.offset > 0 else ""
        )
        len_sfx = (
            f" len={format_rational(prev_len_opt.value)}"
            if prev_len_opt is not None
            else ""
        )
        r_str = format_rational(rem_len)
        hdr_prefix = (
            "format: text-score/2\n"
            f"key: {key}\n"
            f"time: {meter.numerator}/{meter.denominator}\n"
            f"clefs: {' '.join(_fmt_clef(c) for c in clefs)}\n"
            f"carry: {cout.accidental_scope.value}\n"
            f"page: {expected_page_system[0]}\n"
            f"system: {expected_page_system[1]}\n"
        )
        base_hdr = hdr_prefix + f"carry-in: {write_carry_state(cout)}\n"
        probe_hdr = (
            hdr_prefix
            + f"carry-in: {write_carry_state(replace(cout, open=()))}\n"
        )
        v_pairs = (
            sorted({(vl.staff, vl.voice) for vl in prev.blocks[-1].voices})
            if cout.offset > 0 and prev.blocks and prev.blocks[-1].voices
            else [(1, 1), (2, 1)]
        )
        v_lines = "".join(f"{st}.{vc}: ?({r_str})\n" for st, vc in v_pairs)
        hdgs = [ln for ln in hdr_lines if ln.startswith("heading: ")]
        valid_hdgs: list[str] = []
        tail = f"m {cout.measure}{from_sfx}{len_sfx}\n{v_lines}"
        for h_ln in hdgs:
            trial_block = "".join(f"{h}\n" for h in [*valid_hdgs, h_ln])
            try:
                t_doc = parse_document(probe_hdr + trial_block + tail)
            except TextScoreError:
                continue
            if isinstance(t_doc, SystemDocument) and not validate_document(
                t_doc
            ):
                valid_hdgs.append(h_ln)
        final_hdg = "".join(f"{h}\n" for h in valid_hdgs)
        try:
            probe_doc = parse_document(probe_hdr + final_hdg + tail)
            doc = parse_document(base_hdr + final_hdg + tail)
        except TextScoreError:
            return None
        if (
            not isinstance(probe_doc, SystemDocument)
            or validate_document(probe_doc)
            or not isinstance(doc, SystemDocument)
        ):
            return None
        return doc

    carry_mode = "octave"
    time_frac = Fraction(4, 4)
    rebuilt_hdr: list[str] = []
    saw_pg = False
    saw_sys = False
    parsed_pg = 0
    parsed_sys = 0
    for ln in hdr_lines:
        if ln.startswith("carry: "):
            val = ln[7:].strip()
            if val in {"octave", "letter"}:
                carry_mode = val
            rebuilt_hdr.append(ln)
        elif ln.startswith("time: "):
            parts = ln[6:].strip().split("/")
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():  # noqa: PLR2004
                den = int(parts[1])
                if den > 0:
                    time_frac = Fraction(int(parts[0]), den)
            rebuilt_hdr.append(ln)
        elif ln.startswith("page: ") and ln[6:].strip().isdigit():
            parsed_pg = int(ln[6:].strip())
            saw_pg = True
            rebuilt_hdr.append(ln)
        elif ln.startswith("system: ") and ln[8:].strip().isdigit():
            parsed_sys = int(ln[8:].strip())
            saw_sys = True
            rebuilt_hdr.append(ln)
        elif ln.startswith("carry-in: "):
            cin_str = (
                f'{{"measure":{m_start},"offset":"0","event_counts":{{}},'
                f'"accidental_scope":"{carry_mode}","accidentals":[],"open":[]}}'
            )
            rebuilt_hdr.append(f"carry-in: {cin_str}")
        else:
            rebuilt_hdr.append(ln)
    if not (saw_pg and saw_sys):
        return None
    if allow_self_header_restamp and (parsed_pg, parsed_sys) == (1, 1):
        rebuilt_hdr = [
            f"page: {expected_page_system[0]}"
            if ln.startswith("page: ")
            else (
                f"system: {expected_page_system[1]}"
                if ln.startswith("system: ")
                else ln
            )
            for ln in rebuilt_hdr
        ]
    elif (parsed_pg, parsed_sys) != expected_page_system:
        return None
    r_str = format_rational(time_frac)
    probe = (
        "\n".join(rebuilt_hdr)
        + f"\nm {m_start}\n1.1: ?({r_str})\n2.1: ?({r_str})\n"
    )
    try:
        doc = parse_document(probe)
    except TextScoreError:
        return None
    if not isinstance(doc, SystemDocument) or validate_document(doc):
        return None
    return doc


def _is_dyadic_denom(n: int, *, max_denom: int = 64) -> bool:
    return n > 0 and (n & (n - 1)) == 0 and n <= max_denom


def _item_duration_in_frame(
    item: Event | TupletItem, scale: Fraction, frame: Frame
) -> Fraction | None:
    if isinstance(item, Tuplet):
        ratio = Fraction(item.normal, item.actual)
        acc = Fraction(0)
        for sub in item.items:
            d_sub = _item_duration_in_frame(sub, scale * ratio, frame)
            if d_sub is None:
                return None
            acc += d_sub
        return acc
    if isinstance(item, MeasureRest):
        return (frame.end - frame.start) * scale
    if isinstance(item, TimedReview):
        return None
    return event_duration(item, scale, frame)


def _collect_doc_tuplet_context(
    docs: Sequence[SystemDocument],
) -> dict[tuple[int, int], set[tuple[Fraction, Fraction, int, int]]]:
    """Collect explicit last-bar tuplet spans per ``(staff, voice)``."""
    last_spans: dict[
        tuple[int, int], set[tuple[Fraction, Fraction, int, int]]
    ] = {}
    for doc in docs:
        tl = build_timeline(doc)
        for frame in tl.frames:
            bar_spans: dict[
                tuple[int, int], set[tuple[Fraction, Fraction, int, int]]
            ] = {}
            for vl in frame.block.voices:
                t_cur = frame.start
                sv = (vl.staff, vl.voice)
                sp_vl: set[tuple[Fraction, Fraction, int, int]] = set()
                ok_vl = True
                for ev in vl.events:
                    d_ev = _item_duration_in_frame(ev, Fraction(1), frame)
                    if d_ev is None:
                        ok_vl = False
                        break
                    if isinstance(ev, Tuplet):
                        sp_vl.add((t_cur, d_ev, ev.actual, ev.normal))
                    t_cur += d_ev
                if ok_vl:
                    bar_spans[sv] = sp_vl
            last_spans = bar_spans
    return last_spans


def _is_compound_meter(meter: Meter) -> bool:
    return (
        meter.denominator in {8, 16}
        and meter.numerator >= 6  # noqa: PLR2004
        and meter.numerator % 3 == 0
    )


def _candidate_tuplet_ratios_for_beam(
    n_rhy: int, g_dur: Fraction, meter: Meter
) -> list[tuple[int, int, Fraction]]:
    """Return authorized ``(actual, normal, new_dur)`` option for one beam."""
    is_compound = _is_compound_meter(meter)
    if n_rhy < 2:  # noqa: PLR2004
        return []
    u = g_dur / n_rhy
    if u.numerator != 1 or not _is_dyadic_denom(u.denominator):
        return []
    raw: list[tuple[int, int, Fraction]] = []
    if n_rhy == 3:  # noqa: PLR2004
        raw = [(3, 2, u * 2)]
    elif n_rhy == 5:  # noqa: PLR2004
        raw = [(5, 4, u * 4)]
    elif n_rhy == 6:  # noqa: PLR2004
        raw = [(6, 4, u * 4)]
    elif n_rhy == 7:  # noqa: PLR2004
        raw = [(7, 4, u * 4)]
    elif is_compound and n_rhy == 2:  # noqa: PLR2004
        raw = [(2, 3, u * 3)]
    beat_dur = (
        Fraction(3, meter.denominator)
        if is_compound
        else Fraction(1, meter.denominator)
    )
    return [
        (a, n, d)
        for a, n, d in raw
        if d <= beat_dur
        and (beat_dur / d).denominator == 1
        and _is_dyadic_denom(d.denominator)
    ]


def _beat_grid_aligned(
    t_pos: Fraction,
    end_pos: Fraction,
    new_d: Fraction,
    frame: Frame,
) -> bool:
    if not (
        _is_dyadic_denom(t_pos.denominator)
        and _is_dyadic_denom(end_pos.denominator)
    ):
        return False
    beat_dur = (
        Fraction(3, frame.meter.denominator)
        if _is_compound_meter(frame.meter)
        else Fraction(1, frame.meter.denominator)
    )
    if new_d > beat_dur or (beat_dur / new_d).denominator != 1:
        return False
    meter_dur = Fraction(frame.meter.numerator, frame.meter.denominator)
    if frame.length < meter_dur and frame.block.number == 1:
        base = frame.length
        s_b = (base - end_pos) // beat_dur
        e_b = (base - t_pos - Fraction(1, 1024)) // beat_dur
        return (
            s_b == e_b
            and ((base - end_pos) / new_d).denominator == 1
            and ((base - t_pos) / new_d).denominator == 1
        )
    s_b = t_pos // beat_dur
    e_b = (end_pos - Fraction(1, 1024)) // beat_dur
    return (
        s_b == e_b
        and (t_pos / new_d).denominator == 1
        and (end_pos / new_d).denominator == 1
    )


def _infer_vl_implicit_tuplets(  # noqa: C901, PLR0911, PLR0912, PLR0915
    vl: VoiceLine,
    frame: Frame,
    *,
    prev_spans: set[tuple[Fraction, Fraction, int, int]],
    companion_onsets: set[Fraction],
) -> tuple[VoiceLine, set[tuple[Fraction, Fraction, int, int]]] | None:
    target_len = frame.end - frame.start
    durs: list[Fraction] = []
    for ev in vl.events:
        d_ev = _item_duration_in_frame(ev, Fraction(1), frame)
        if d_ev is None:
            return None
        durs.append(d_ev)
    total_w = sum(durs, Fraction(0))
    if total_w == target_len:
        cur_t = frame.start
        ex_spans: set[tuple[Fraction, Fraction, int, int]] = set()
        for ev, d_ev in zip(vl.events, durs, strict=True):
            if isinstance(ev, Tuplet):
                ex_spans.add((cur_t, d_ev, ev.actual, ev.normal))
            cur_t += d_ev
        return vl, ex_spans

    groups: list[
        tuple[int, int, Fraction, list[tuple[int, int, Fraction]]]
    ] = []
    start_i: int | None = None
    n_rhy = 0
    g_dur = Fraction(0)
    unit_d: Fraction | None = None
    equal_u = True
    for idx, (ev, d_ev) in enumerate(zip(vl.events, durs, strict=True)):
        if isinstance(ev, Tuplet):
            start_i = None
            continue
        if not _is_non_grace_main_event(ev):
            continue
        st = _main_seq_l1_beam_state(ev)
        if st is BeamState.START:
            start_i = idx
            n_rhy = 1
            g_dur = d_ev
            unit_d = d_ev
            equal_u = True
        elif st is BeamState.CONTINUE:
            if start_i is None:
                continue
            n_rhy += 1
            g_dur += d_ev
            equal_u = equal_u and (d_ev == unit_d)
        elif st is BeamState.END:
            if start_i is None:
                continue
            n_rhy += 1
            g_dur += d_ev
            equal_u = equal_u and (d_ev == unit_d)
            opts = (
                _candidate_tuplet_ratios_for_beam(n_rhy, g_dur, frame.meter)
                if equal_u
                else []
            )
            if opts:
                groups.append((start_i, idx, g_dur, opts))
            start_i = None
        else:
            start_i = None
    if not groups or len(groups) > 12:  # noqa: PLR2004
        return None

    need_delta = target_len - total_w
    raw_sols: list[tuple[tuple[int, int, int, int, Fraction], ...]] = []
    truncated = False

    def dfs(
        gi: int,
        acc_d: Fraction,
        chosen: list[tuple[int, int, int, int, Fraction]],
    ) -> None:
        nonlocal truncated
        if truncated:
            return
        if gi == len(groups):
            if acc_d == need_delta and chosen:
                if len(raw_sols) >= 256:  # noqa: PLR2004
                    truncated = True
                    return
                raw_sols.append(tuple(chosen))
            return
        s_i, e_i, g_d, opts = groups[gi]
        dfs(gi + 1, acc_d, chosen)
        for act, norm, new_d in opts:
            dfs(
                gi + 1,
                acc_d + (new_d - g_d),
                [*chosen, (s_i, e_i, act, norm, new_d)],
            )

    dfs(0, Fraction(0), [])
    if truncated or not raw_sols:
        return None

    valid_sols: list[
        tuple[
            tuple[tuple[int, int, int, int, Fraction], ...],
            set[tuple[Fraction, Fraction, int, int]],
            int,
        ]
    ] = []
    for sol in raw_sols:
        by_s = {
            s_i: (e_i, act, norm, new_d) for s_i, e_i, act, norm, new_d in sol
        }
        t_pos = frame.start
        ok_grid = True
        spans: set[tuple[Fraction, Fraction, int, int]] = set()
        sync_hits = 0
        idx = 0
        while idx < len(vl.events):
            if idx in by_s:
                e_i, act, norm, new_d = by_s[idx]
                end_pos = t_pos + new_d
                if not _beat_grid_aligned(t_pos, end_pos, new_d, frame):
                    ok_grid = False
                    break
                spans.add((t_pos, new_d, act, norm))
                if t_pos in companion_onsets:
                    sync_hits += 1
                if end_pos in companion_onsets:
                    sync_hits += 1
                t_pos = end_pos
                idx = e_i + 1
            else:
                ev_cur = vl.events[idx]
                if isinstance(ev_cur, Tuplet):
                    spans.add((t_pos, durs[idx], ev_cur.actual, ev_cur.normal))
                t_pos += durs[idx]
                idx += 1
        if ok_grid and (t_pos - frame.start) == target_len:
            valid_sols.append((sol, spans, sync_hits))
    if not valid_sols:
        return None

    if len(valid_sols) > 1 and prev_spans:
        by_prev = [x for x in valid_sols if x[1] <= prev_spans]
        if by_prev:
            valid_sols = by_prev
    if len(valid_sols) > 1 and companion_onsets:
        best_sync = max(x[2] for x in valid_sols)
        by_sync = [x for x in valid_sols if x[2] == best_sync]
        if len(by_sync) == 1 and best_sync > 0:
            valid_sols = by_sync
    if len(valid_sols) != 1:
        return None

    chosen_sol, chosen_spans, _ = valid_sols[0]
    by_start = {s_i: (e_i, act, norm) for s_i, e_i, act, norm, _ in chosen_sol}
    rebuilt_evs: list[Event] = []
    idx = 0
    while idx < len(vl.events):
        if idx in by_start:
            e_i, act, norm = by_start[idx]
            tup_items = tuple(
                cast("TupletItem", it) for it in vl.events[idx : e_i + 1]
            )
            rebuilt_evs.append(Tuplet(act, norm, tup_items))
            idx = e_i + 1
        else:
            rebuilt_evs.append(vl.events[idx])
            idx += 1
    return replace(vl, events=tuple(rebuilt_evs)), chosen_spans


_PROVISIONAL_TUPLET_DIAG_CODES = frozenset(
    {
        "semantic/measure_fill",
        "semantic/relation_label",
        "unsupported/beam_boundary",
    }
)


_CONSENSUS_METER_DURS = frozenset(
    {
        Fraction(3, 8),
        Fraction(1, 2),
        Fraction(3, 4),
        Fraction(1, 1),
        Fraction(9, 8),
        Fraction(3, 2),
    }
)


def _infer_consensus_meter_from_doc(  # noqa: C901, PLR0911, PLR0912, PLR0915
    doc: SystemDocument,
    current_meter: Meter,
) -> Meter | None:
    """Infer an unprinted root meter from >=3 agreeing non-mrest voice-bars."""
    if not doc.blocks:
        return None
    tl = build_timeline(doc)
    dur_votes: dict[Fraction, int] = {}
    matching_vls: dict[Fraction, list[tuple[VoiceLine, Frame]]] = {}
    for frame in tl.frames:
        blk = frame.block
        if any(isinstance(o, TimeOption) for o in blk.options):
            break
        if blk.options:
            continue
        for vl in blk.voices:
            if any(isinstance(e, MeasureRest | TimedReview) for e in vl.events):
                continue
            durs: list[Fraction] = []
            ok = True
            for ev in vl.events:
                d_e = _item_duration_in_frame(ev, Fraction(1), frame)
                if d_e is None:
                    ok = False
                    break
                durs.append(d_e)
            if not ok:
                continue
            tot = sum(durs, Fraction(0))
            if tot > 0:
                dur_votes[tot] = dur_votes.get(tot, 0) + 1
                matching_vls.setdefault(tot, []).append((vl, frame))
    if not dur_votes:
        return None
    best_d, best_cnt = max(dur_votes.items(), key=lambda kv: kv[1])
    total_votes = sum(dur_votes.values())
    cur_dur = Fraction(current_meter.numerator, current_meter.denominator)
    runner_up = max(
        (cnt for d_k, cnt in dur_votes.items() if d_k != best_d), default=0
    )
    if (
        best_d not in _CONSENSUS_METER_DURS
        or best_d == cur_dur
        or best_cnt < 3  # noqa: PLR2004
        or best_cnt * 2 <= total_votes
        or best_cnt < 2 * runner_up
        or best_cnt <= dur_votes.get(cur_dur, 0)
    ):
        return None
    if best_d == Fraction(3, 8):
        return Meter(3, 8)
    if best_d == Fraction(1, 2):
        return Meter(2, 4)
    if best_d == Fraction(1, 1):
        return Meter(4, 4)
    if best_d == Fraction(9, 8):
        return Meter(9, 8)

    # Disambiguate 3/4 vs 6/8 (best_d == 3/4) or 6/4 vs 12/8 (best_d == 3/2)
    comp_ev = 0
    simp_ev = 0
    for vl, frame in matching_vls[best_d]:
        in_beam = False
        b_dur = Fraction(0)
        for ev in vl.events:
            d_e = _item_duration_in_frame(ev, Fraction(1), frame) or Fraction(0)
            if isinstance(ev, Tuplet) or not _is_non_grace_main_event(ev):
                in_beam = False
                continue
            st = _main_seq_l1_beam_state(ev)
            if st is BeamState.START:
                in_beam = True
                b_dur = d_e
            elif st is BeamState.CONTINUE and in_beam:
                b_dur += d_e
            elif st is BeamState.END and in_beam:
                b_dur += d_e
                if b_dur == Fraction(3, 8):
                    comp_ev += 1
                elif b_dur in {Fraction(1, 4), Fraction(1, 2)}:
                    simp_ev += 1
                in_beam = False
            else:
                in_beam = False
    if (comp_ev == 0 and simp_ev == 0) or (comp_ev > 0 and simp_ev > 0):
        return None
    if best_d == Fraction(3, 4):
        return Meter(6, 8) if comp_ev > 0 else Meter(3, 4)
    return Meter(12, 8) if comp_ev > 0 else Meter(6, 4)


def infer_consensus_system_meter(  # noqa: PLR0911
    doc: SystemDocument,
) -> SystemDocument | None:
    """Restamp fresh-segment root meter when >=3 voice-bars agree cleanly."""
    if not doc.blocks or doc.carry_in.offset != 0 or doc.carry_in.open:
        return None
    orig_diags = validate_document(doc)
    if not any(d.code == "semantic/measure_fill" for d in orig_diags) or any(
        d.code not in _PROVISIONAL_TUPLET_DIAG_CODES for d in orig_diags
    ):
        return None
    new_meter = _infer_consensus_meter_from_doc(doc, doc.time)
    if new_meter is None:
        return None
    cand = replace(doc, time=new_meter)
    try:
        cand = _renumber_local_relations(cand)
    except TextScoreError, ValueError:
        return None
    c_diags = validate_document(cand)
    if c_diags:
        inf = infer_unique_implicit_tuplets(cand, ())
        if inf is None:
            return None
        cand = inf
    try:
        reparsed = parse_document(write_document(cand))
    except TextScoreError:
        return None
    if not isinstance(reparsed, SystemDocument) or validate_document(reparsed):
        return None
    return reparsed


def _infer_consensus_meter_from_raw_blocks(
    spine_blocks: Sequence[tuple[int, str, list[str]]],
    spine_oc: frozenset[int],
    hdr_doc: SystemDocument,
) -> Meter | None:
    """Parse individually syntactically valid raw bars to infer root meter."""
    parsed_blks: list[MeasureBlock] = []
    c1, c2 = hdr_doc.clefs
    hdr_stub = (
        "format: text-score/2\n"
        f"key: {hdr_doc.key}\n"
        "time: 16/1\n"
        f"clefs: {_fmt_clef(c1)} {_fmt_clef(c2)}\n"
        f"carry: {hdr_doc.carry.value}\n"
        "page: 1\nsystem: 1\n"
        'carry-in: {"measure":1,"offset":"0","event_counts":{},'
        f'"accidental_scope":"{hdr_doc.carry.value}","accidentals":[],"open":[]}}\n'
    )
    for idx_s, (orig_m, opt_s, body_s) in enumerate(spine_blocks):
        if any(tok.startswith("time=") for tok in opt_s.split()):
            break
        if (
            idx_s in spine_oc
            or orig_m == 999999  # noqa: PLR2004
            or opt_s
            or not body_s
        ):
            continue
        try:
            b_doc = parse_document(
                hdr_stub + "m 1\n" + "\n".join(body_s) + "\n"
            )
        except TextScoreError:
            continue
        if isinstance(b_doc, SystemDocument) and len(b_doc.blocks) == 1:
            parsed_blks.append(
                replace(b_doc.blocks[0], number=len(parsed_blks) + 1)
            )
    if not parsed_blks:
        return None
    probe_doc = replace(hdr_doc, blocks=tuple(parsed_blks))
    return _infer_consensus_meter_from_doc(probe_doc, hdr_doc.time)


def infer_unique_implicit_tuplets(  # noqa: C901, PLR0911, PLR0912
    doc: SystemDocument,
    prior_systems: Sequence[SystemDocument] = (),
    *,
    start_block_index: int = 0,
) -> SystemDocument | None:
    """Resolve omitted beamed tuplets when a unique fill reading exists."""
    if not doc.blocks:
        return None
    orig_diags = validate_document(doc)
    if not any(d.code == "semantic/measure_fill" for d in orig_diags) or any(
        d.code not in _PROVISIONAL_TUPLET_DIAG_CODES for d in orig_diags
    ):
        return None
    ctx_docs = [*prior_systems[-2:]] if prior_systems else []
    if start_block_index > 0:
        ctx_docs.append(replace(doc, blocks=doc.blocks[:start_block_index]))
    prev_spans = _collect_doc_tuplet_context(ctx_docs)
    tl = build_timeline(doc)
    new_blocks = list(doc.blocks[:start_block_index])
    any_changed = False
    for b_idx in range(start_block_index, len(doc.blocks)):
        frame = tl.frames[b_idx]
        blk = frame.block
        target_len = frame.end - frame.start
        # Collect interior companion onsets from exact voice lines in this bar
        comp_onsets: set[Fraction] = set()
        for vl_c in blk.voices:
            c_durs = [
                _item_duration_in_frame(e, Fraction(1), frame)
                for e in vl_c.events
            ]
            if all(d is not None for d in c_durs):
                d_nn = [d for d in c_durs if d is not None]
                if sum(d_nn, Fraction(0)) == target_len:
                    t_c = frame.start
                    for d_step in d_nn:
                        if frame.start < t_c < frame.end and d_step > 0:
                            comp_onsets.add(t_c)
                        t_c += d_step
        out_vls: list[VoiceLine] = []
        bar_new_spans: dict[
            tuple[int, int], set[tuple[Fraction, Fraction, int, int]]
        ] = {}
        for vl in blk.voices:
            sv = (vl.staff, vl.voice)
            inf = _infer_vl_implicit_tuplets(
                vl,
                frame,
                prev_spans=prev_spans.get(sv, set()),
                companion_onsets=comp_onsets,
            )
            if inf is None:
                return None
            new_vl, sp_vl = inf
            if new_vl != vl:
                any_changed = True
            out_vls.append(new_vl)
            bar_new_spans[sv] = sp_vl
        prev_spans = bar_new_spans
        new_blocks.append(replace(blk, voices=tuple(out_vls)))
    if not any_changed:
        return None
    rebuilt = replace(doc, blocks=tuple(new_blocks))
    try:
        rebuilt = _renumber_local_relations(rebuilt)
    except TextScoreError, ValueError:
        return None
    if validate_document(rebuilt):
        return None
    try:
        reparsed = parse_document(write_document(rebuilt))
    except TextScoreError:
        return None
    if not isinstance(reparsed, SystemDocument) or validate_document(reparsed):
        return None
    return reparsed


def _state_after_blocks(
    hdr_doc: SystemDocument,
    blocks: Sequence[MeasureBlock],
) -> tuple[int, Meter, tuple[Clef, Clef], CarryMode]:
    key = hdr_doc.key
    meter = hdr_doc.time
    c1, c2 = hdr_doc.clefs
    for blk in blocks:
        for opt in blk.options:
            if isinstance(opt, KeyOption):
                key = opt.fifths
            elif isinstance(opt, TimeOption):
                meter = opt.meter
        for vl in blk.voices:
            for ev in vl.events:
                if isinstance(ev, ClefChange):
                    if vl.staff == 1:
                        c1 = ev.clef
                    else:
                        c2 = ev.clef
    return key, meter, (c1, c2), hdr_doc.carry


def _try_append_raw_measure(  # noqa: C901, PLR0911, PLR0912, PLR0913, PLR0915
    cur_doc: SystemDocument | None,
    hdr_doc: SystemDocument,
    m_num: int,
    opt_suffix: str,
    body_lines: Sequence[str],
    *,
    allow_destructive_cleanup: bool = True,
    prior_systems: Sequence[SystemDocument] = (),
) -> SystemDocument | None:
    if not body_lines:
        return None
    m_line = f"m {m_num}" + (f" {opt_suffix}" if opt_suffix else "")
    raw_blk_txt = "\n".join([m_line, *body_lines]) + "\n"
    prefix_txt = (
        write_document(cur_doc)
        if cur_doc is not None
        else write_document(hdr_doc).rsplit("\nm ", 1)[0] + "\n"
    )
    try:
        cand_doc = parse_document(prefix_txt + raw_blk_txt)
        if isinstance(cand_doc, SystemDocument):
            norm_cand = _renumber_local_relations(cand_doc)
            diags = validate_document(norm_cand)
            if not diags:
                return cand_doc
            if any(d.code == "semantic/measure_fill" for d in diags) and all(
                d.code in _PROVISIONAL_TUPLET_DIAG_CODES for d in diags
            ):
                inf_doc = infer_unique_implicit_tuplets(
                    norm_cand,
                    prior_systems,
                    start_block_index=len(norm_cand.blocks) - 1,
                )
                if inf_doc is not None:
                    return inf_doc
    except TextScoreError, ValueError:
        pass
    if not allow_destructive_cleanup:
        return None

    # Standalone barline parse + strip dangling left-edge ends (and trailing
    # open cross-barline beams if the next measure cannot close them)
    prev_blocks = cur_doc.blocks if cur_doc is not None else ()
    key, meter, clefs, carry = _state_after_blocks(hdr_doc, prev_blocks)
    solo_txt = (
        "format: text-score/2\n"
        f"key: {key}\n"
        f"time: {meter.numerator}/{meter.denominator}\n"
        f"clefs: {' '.join(_fmt_clef(c) for c in clefs)}\n"
        f"carry: {carry.value}\n"
        "page: 1\nsystem: 1\n"
        f'carry-in: {{"measure":{m_num},"offset":"0","event_counts":{{}},'
        f'"accidental_scope":"{carry.value}","accidentals":[],"open":[]}}\n'
        + raw_blk_txt
    )
    try:
        solo_doc = parse_document(solo_txt)
    except TextScoreError:
        return None
    if not isinstance(solo_doc, SystemDocument) or len(solo_doc.blocks) != 1:
        return None
    raw_blk0 = solo_doc.blocks[0]
    raw_right_trimmed = _strip_subrun_boundary_beams(
        (raw_blk0,), strip_left=False, strip_right=True
    )[0]
    cleaned_left = _strip_dangling_left_ends_in_block(raw_blk0)
    cleaned_both = _strip_subrun_boundary_beams(
        (cleaned_left,), strip_left=False, strip_right=True
    )[0]
    base_candidates = (
        [cur_doc]
        if cur_doc is None
        else [
            cur_doc,
            _prune_doc_open_right_edge(cur_doc, compact_labels=False),
        ]
    )
    unshifted_trials: list[tuple[SystemDocument | None, MeasureBlock]] = []
    shifted_trials: list[tuple[SystemDocument | None, MeasureBlock]] = []
    for cand_blk in (raw_blk0, raw_right_trimmed, cleaned_left, cleaned_both):
        for base_prev in base_candidates:
            if base_prev is None and cur_doc is not None:
                continue
            lbl_off = (
                _max_relation_label_in_doc(base_prev) + 1000
                if base_prev is not None
                else _max_relation_label_in_doc(hdr_doc) + 1000
            )
            unshifted_trials.append((base_prev, cand_blk))
            if base_prev is not None:
                prev_an = analyze_relations(
                    base_prev, build_timeline(base_prev)
                )
                closed_prev = {
                    r.label
                    for r in prev_an.relations.values()
                    if r.carried is None and not r.is_open
                }
                if closed_prev:
                    closed_fs = frozenset(closed_prev)
                    sh_prev = replace(
                        base_prev,
                        blocks=tuple(
                            _shift_block_relation_labels(
                                b_p, lbl_off, only_labels=closed_fs
                            )
                            for b_p in base_prev.blocks
                        ),
                    )
                    unshifted_trials.append((sh_prev, cand_blk))
            shifted_trials.append(
                (base_prev, _shift_block_relation_labels(cand_blk, lbl_off))
            )
    for t_prev, t_blk in (*unshifted_trials, *shifted_trials):
        merged = replace(
            t_prev if t_prev is not None else hdr_doc,
            blocks=(
                (*t_prev.blocks, t_blk) if t_prev is not None else (t_blk,)
            ),
        )
        try:
            norm_doc = _renumber_local_relations(merged)
        except TextScoreError, ValueError:
            continue
        diags_m = validate_document(norm_doc)
        if not diags_m:
            return merged
        if any(d.code == "semantic/measure_fill" for d in diags_m) and all(
            d.code in _PROVISIONAL_TUPLET_DIAG_CODES for d in diags_m
        ):
            inf_m = infer_unique_implicit_tuplets(
                norm_doc,
                prior_systems,
                start_block_index=len(norm_doc.blocks) - 1,
            )
            if inf_m is not None:
                return inf_m
    return None


def _try_append_k_raw_measures(
    cur_doc: SystemDocument | None,
    hdr_doc: SystemDocument,
    m_num_0: int,
    span_blocks: Sequence[tuple[int, str, list[str]]],
    *,
    prior_systems: Sequence[SystemDocument] = (),
) -> SystemDocument | None:
    """Validate ``k >= 2`` adjacent bars together for multi-bar beam runs."""
    if len(span_blocks) < 2 or any(not b[2] for b in span_blocks):  # noqa: PLR2004
        return None
    lines_out: list[str] = []
    for off, (_, opt_s, body_s) in enumerate(span_blocks):
        m_ln = f"m {m_num_0 + off}" + (f" {opt_s}" if opt_s else "")
        lines_out.append(m_ln)
        lines_out.extend(body_s)
    prefix_txt = (
        write_document(cur_doc)
        if cur_doc is not None
        else write_document(hdr_doc).rsplit("\nm ", 1)[0] + "\n"
    )
    try:
        cand_doc = parse_document(prefix_txt + "\n".join(lines_out) + "\n")
        if isinstance(cand_doc, SystemDocument):
            norm_k = _renumber_local_relations(cand_doc)
            diags_k = validate_document(norm_k)
            if not diags_k:
                return cand_doc
            if any(d.code == "semantic/measure_fill" for d in diags_k) and all(
                d.code in _PROVISIONAL_TUPLET_DIAG_CODES for d in diags_k
            ):
                inf_k = infer_unique_implicit_tuplets(
                    norm_k,
                    prior_systems,
                    start_block_index=len(norm_k.blocks) - len(span_blocks),
                )
                if inf_k is not None:
                    return inf_k
    except TextScoreError, ValueError:
        pass
    return None


def _parse_kept_measure_options(  # noqa: C901, PLR0912
    opt_suffix: str,
    hdr_doc: SystemDocument,
    prev_blocks: Sequence[MeasureBlock],
    m_num: int,
    *,
    allow_to_option: bool = False,
) -> tuple[tuple[MeasureOption, ...], Fraction]:
    _, cur_meter, clefs, carry = _state_after_blocks(hdr_doc, prev_blocks)
    default_len = Fraction(cur_meter.numerator, cur_meter.denominator)
    in_off = hdr_doc.carry_in.offset if not prev_blocks else Fraction(0)
    hdr_len_opt = (
        next(
            (o for o in hdr_doc.blocks[0].options if isinstance(o, LenOption)),
            None,
        )
        if not prev_blocks and in_off > 0 and hdr_doc.blocks
        else None
    )
    base_bar_len = hdr_len_opt.value if hdr_len_opt is not None else default_len
    base_opts: list[MeasureOption] = []
    if 0 < in_off < base_bar_len:
        base_opts.append(FromOption(in_off))
        if hdr_len_opt is not None:
            base_opts.append(hdr_len_opt)
    fallback: tuple[tuple[MeasureOption, ...], Fraction] = (
        (tuple(base_opts), base_bar_len - in_off)
        if 0 < in_off < base_bar_len
        else ((), default_len)
    )
    if not opt_suffix:
        return fallback
    r_str = format_rational(default_len)
    probe = (
        "format: text-score/2\nkey: 0\n"
        f"time: {cur_meter.numerator}/{cur_meter.denominator}\n"
        f"clefs: {' '.join(_fmt_clef(c) for c in clefs)}\n"
        f"carry: {carry.value}\npage: 1\nsystem: 1\n"
        f'carry-in: {{"measure":{m_num},"offset":"0","event_counts":{{}},'
        f'"accidental_scope":"{carry.value}","accidentals":[],"open":[]}}\n'
        f"m {m_num} {opt_suffix}\n1.1: ?({r_str})\n2.1: ?({r_str})\n"
    )
    try:
        doc = parse_document(probe)
    except TextScoreError:
        return fallback
    if not isinstance(doc, SystemDocument) or not doc.blocks:
        return fallback
    kept: list[MeasureOption] = []
    seen_time_len: Fraction | None = None
    seen_explicit_len: Fraction | None = None
    to_opt: ToOption | None = None
    for opt in doc.blocks[0].options:
        if in_off == 0 and isinstance(opt, KeyOption):
            kept.append(opt)
        elif in_off == 0 and isinstance(opt, TimeOption):
            kept.append(opt)
            seen_time_len = Fraction(opt.meter.numerator, opt.meter.denominator)
        elif in_off == 0 and isinstance(opt, LenOption):
            seen_explicit_len = opt.value
        elif allow_to_option and isinstance(opt, ToOption):
            to_opt = opt
    meter_ref = seen_time_len if seen_time_len is not None else base_bar_len
    bound_ref = max(default_len, meter_ref)
    bar_len = meter_ref
    if seen_explicit_len is not None and 0 < seen_explicit_len <= bound_ref * 2:
        kept.append(LenOption(seen_explicit_len))
        bar_len = seen_explicit_len
    if 0 < in_off < bar_len:
        kept.insert(0, FromOption(in_off))
        if hdr_len_opt is not None:
            kept.append(hdr_len_opt)
    end_off = bar_len
    if to_opt is not None and in_off < to_opt.value < bar_len:
        kept.append(to_opt)
        end_off = to_opt.value
    eff_len = end_off - (in_off if 0 < in_off < bar_len else Fraction(0))
    return (tuple(kept), eff_len) if eff_len > 0 else fallback


def salvage_system_measures(  # noqa: C901, PLR0911, PLR0912, PLR0913, PLR0915
    candidate_texts: Sequence[str],
    segment_systems: Sequence[SystemDocument],
    *,
    expected_page_system: tuple[int, int],
    is_final_system: bool,
    allow_self_header_restamp: bool = False,
    over_cap_slots_by_beam: Sequence[frozenset[int]] | None = None,
    slot_token_counts_by_beam: Sequence[Mapping[int, int]] | None = None,
) -> tuple[SystemDocument, str, int] | None:
    """Salvage valid measures and wrap failed ones in ``?(R)[candidates]``."""
    parsed_beams: list[
        tuple[
            list[str],
            list[tuple[int, str, list[str]]],
            frozenset[int],
            Mapping[int, int],
        ]
    ] = []
    for idx_t, txt in enumerate(candidate_texts):
        sp = _split_raw_system_text(txt)
        if sp is None:
            continue
        oc = (
            over_cap_slots_by_beam[idx_t]
            if (
                over_cap_slots_by_beam is not None
                and idx_t < len(over_cap_slots_by_beam)
            )
            else frozenset()
        )
        sc = (
            slot_token_counts_by_beam[idx_t]
            if (
                slot_token_counts_by_beam is not None
                and idx_t < len(slot_token_counts_by_beam)
            )
            else {}
        )
        parsed_beams.append((sp[0], sp[1], oc, sc))
    if not parsed_beams:
        return None

    spine_trials: list[
        tuple[
            SystemDocument,
            int,
            list[tuple[int, str, list[str]]],
            frozenset[int],
            Mapping[int, int],
            bool,
        ]
    ] = []
    for spine_idx, (hdr_lines, spine_blocks, spine_oc, spine_sc) in enumerate(
        parsed_beams
    ):
        has_trunc_stub = bool(
            spine_blocks and spine_blocks[-1][0] == 999999  # noqa: PLR2004
        )
        src_block_count = len(spine_blocks) - (1 if has_trunc_stub else 0)
        if src_block_count > 16:  # noqa: PLR2004
            continue
        m_start = (
            carry_out(segment_systems[-1]).measure
            if segment_systems
            else (1 if expected_page_system == (1, 1) else spine_blocks[0][0])
        )
        base_hdr_doc = _build_salvage_header_doc(
            hdr_lines,
            m_start,
            segment_systems,
            expected_page_system=expected_page_system,
            allow_self_header_restamp=allow_self_header_restamp,
        )
        if base_hdr_doc is None:
            continue
        spine_trials.append(
            (base_hdr_doc, spine_idx, spine_blocks, spine_oc, spine_sc, False)
        )
        if (
            not segment_systems
            and base_hdr_doc.carry_in.offset == 0
            and not base_hdr_doc.carry_in.open
        ):
            alt_m = _infer_consensus_meter_from_raw_blocks(
                spine_blocks, spine_oc, base_hdr_doc
            )
            if alt_m is not None:
                spine_trials.append(
                    (
                        replace(base_hdr_doc, time=alt_m),
                        spine_idx,
                        spine_blocks,
                        spine_oc,
                        spine_sc,
                        True,
                    )
                )

    best_by_spine: dict[
        int, tuple[tuple[int, int], SystemDocument, str, int]
    ] = {}
    for trial_pos, (
        hdr_doc,
        spine_idx,
        spine_blocks,
        spine_oc,
        spine_sc,
        is_meter_restamp,
    ) in enumerate(spine_trials):
        next_spine_idx = (
            spine_trials[trial_pos + 1][1]
            if trial_pos + 1 < len(spine_trials)
            else -1
        )
        has_trunc_stub = bool(
            spine_blocks and spine_blocks[-1][0] == 999999  # noqa: PLR2004
        )
        m_start = hdr_doc.carry_in.measure
        n_slots = len(spine_blocks)
        other_beams = [
            (b, oc_b, sc_b)
            for i_b, (_, b, oc_b, sc_b) in enumerate(parsed_beams)
            if i_b != spine_idx
        ]
        all_beam_tuples = [(spine_blocks, spine_oc, spine_sc), *other_beams]

        cur_doc: SystemDocument | None = None
        good_count = 0
        pre_pin_good = 0
        last_slot_toks = 0
        failed_spine = False
        forced_review_slot: int | None = None
        for _attempt in range(2):
            cur_doc = None
            good_count = 0
            last_slot_toks = 0
            failed_spine = False
            repaired_slots: list[int] = []
            slot_i = 0
            while slot_i < n_slots:
                orig_m, opt_sfx, body_0 = spine_blocks[slot_i]
                m_num = m_start + slot_i
                slot_variants: list[tuple[str, list[str], bool, int]] = [
                    (
                        opt_sfx,
                        body_0,
                        slot_i in spine_oc,
                        int(spine_sc.get(slot_i, 0)),
                    )
                ]
                for ob, oc_b, sc_b in other_beams:
                    for ob_slot, (om, o_opt, o_body) in enumerate(ob):
                        if om == orig_m:
                            slot_variants.append(
                                (
                                    o_opt,
                                    o_body,
                                    ob_slot in oc_b,
                                    int(sc_b.get(ob_slot, 0)),
                                )
                            )
                            break

                # Pass 1: non-destructive 1..k-bar span across ranked beams
                strict_doc: SystemDocument | None = None
                strict_k = 0
                strict_last_toks = 0
                strict_b_idx = 0
                if slot_i != forced_review_slot:
                    for b_idx, (b_blks, b_oc, b_sc) in enumerate(
                        all_beam_tuples
                    ):
                        b_start = next(
                            (
                                bi
                                for bi, (bm, _, _) in enumerate(b_blks)
                                if bm == orig_m
                            ),
                            -1,
                        )
                        if b_start < 0 or b_start in b_oc:
                            continue
                        _, b_opt0, b_body0 = b_blks[b_start]
                        one_doc = _try_append_raw_measure(
                            cur_doc,
                            hdr_doc,
                            m_num,
                            b_opt0,
                            b_body0,
                            allow_destructive_cleanup=False,
                            prior_systems=segment_systems,
                        )
                        if one_doc is not None:
                            strict_doc = one_doc
                            strict_k = 1
                            strict_last_toks = int(b_sc.get(b_start, 0))
                            strict_b_idx = b_idx
                            break
                        max_k = min(n_slots - slot_i, len(b_blks) - b_start)
                        for k_len in range(2, max_k + 1):
                            if (
                                forced_review_slot is not None
                                and slot_i
                                <= forced_review_slot
                                < slot_i + k_len
                            ):
                                break
                            b_end = b_start + k_len - 1
                            if (
                                b_end in b_oc
                                or b_blks[b_end][0]
                                != spine_blocks[slot_i + k_len - 1][0]
                            ):
                                break
                            span_doc = _try_append_k_raw_measures(
                                cur_doc,
                                hdr_doc,
                                m_num,
                                b_blks[b_start : b_start + k_len],
                                prior_systems=segment_systems,
                            )
                            if span_doc is not None:
                                strict_doc = span_doc
                                strict_k = k_len
                                strict_last_toks = int(b_sc.get(b_end, 0))
                                strict_b_idx = b_idx
                                break
                        if strict_doc is not None:
                            break
                if strict_doc is not None:
                    if strict_b_idx > 0:
                        repaired_slots.append(slot_i)
                    cur_doc = strict_doc
                    for b_added in strict_doc.blocks[-strict_k:]:
                        if not _block_has_review_marker(b_added):
                            good_count += 1
                    last_slot_toks = (
                        0
                        if _block_has_review_marker(strict_doc.blocks[-1])
                        else strict_last_toks
                    )
                    slot_i += strict_k
                    continue

                # Pass 2: destructive 1-bar cleanup fallback across beams
                accepted_next: SystemDocument | None = None
                accepted_toks = 0
                if slot_i != forced_review_slot:
                    for (
                        v_opt,
                        v_body,
                        is_capped_slot,
                        v_toks,
                    ) in slot_variants:
                        if is_capped_slot:
                            continue
                        accepted_next = _try_append_raw_measure(
                            cur_doc,
                            hdr_doc,
                            m_num,
                            v_opt,
                            v_body,
                            prior_systems=segment_systems,
                        )
                        if accepted_next is not None:
                            accepted_toks = v_toks
                            break
                if accepted_next is not None:
                    repaired_slots.append(slot_i)
                    cur_doc = accepted_next
                    if not _block_has_review_marker(accepted_next.blocks[-1]):
                        good_count += 1
                        last_slot_toks = accepted_toks
                    else:
                        last_slot_toks = 0
                    slot_i += 1
                    continue

                # Wrap failed measure in ?(R)[candidates]
                if (
                    orig_m == 999999  # noqa: PLR2004
                    and not is_final_system
                    and cur_doc is not None
                    and cur_doc.blocks
                    and any(
                        isinstance(o, ToOption)
                        for o in cur_doc.blocks[-1].options
                    )
                ):
                    slot_i += 1
                    continue
                base_doc = (
                    _prune_doc_open_right_edge(cur_doc, compact_labels=False)
                    if cur_doc is not None
                    else None
                )
                if cur_doc is not None and base_doc is None:
                    failed_spine = True
                    break
                prev_blks = base_doc.blocks if base_doc is not None else ()
                last_real_slot = n_slots - 2 if has_trunc_stub else n_slots - 1
                allow_to = (
                    slot_i == last_real_slot
                    and not is_final_system
                    and orig_m != 999999  # noqa: PLR2004
                )
                kept_opts, eff_len = _parse_kept_measure_options(
                    opt_sfx,
                    hdr_doc,
                    prev_blks,
                    m_num,
                    allow_to_option=allow_to,
                )
                if not prev_blks and hdr_doc.carry_in.offset > 0:
                    rev_v_pairs = [
                        (vl.staff, vl.voice) for vl in hdr_doc.blocks[0].voices
                    ]
                elif any(isinstance(o, ToOption) for o in kept_opts):
                    parsed_vp = sorted(
                        {
                            (int(m_vp[1]), int(m_vp[2]))
                            for ln_v in body_0
                            if (m_vp := re.match(r"^([12])\.([1-4]):", ln_v))
                        }
                    )
                    rev_v_pairs = parsed_vp or [(1, 1), (2, 1)]
                else:
                    rev_v_pairs = [(1, 1), (2, 1)]
                cands_dedup: list[str] = []
                if orig_m != 999999:  # noqa: PLR2004
                    for _, v_body, _, _ in slot_variants:
                        s_cand = _sanitize_candidate_body(v_body)
                        if s_cand and s_cand not in cands_dedup:
                            cands_dedup.append(s_cand)
                        if len(cands_dedup) >= 3:  # noqa: PLR2004
                            break
                rev_blk = MeasureBlock(
                    m_num,
                    kept_opts,
                    tuple(
                        VoiceLine(
                            st,
                            vc,
                            (
                                TimedReview(
                                    eff_len,
                                    tuple(cands_dedup) if vi == 0 else (),
                                ),
                            ),
                        )
                        for vi, (st, vc) in enumerate(rev_v_pairs)
                    ),
                )
                next_doc = replace(
                    base_doc if base_doc is not None else hdr_doc,
                    blocks=(*prev_blks, rev_blk),
                )
                try:
                    reparsed = parse_document(write_document(next_doc))
                    comp_rep = (
                        _renumber_local_relations(reparsed)
                        if isinstance(reparsed, SystemDocument)
                        else None
                    )
                except TextScoreError, ValueError:
                    failed_spine = True
                    break
                if (
                    not isinstance(reparsed, SystemDocument)
                    or comp_rep is None
                    or validate_document(comp_rep)
                ):
                    failed_spine = True
                    break
                cur_doc = reparsed
                last_slot_toks = 0
                slot_i += 1

            if (
                not failed_spine
                and cur_doc is not None
                and good_count >= 1
                and forced_review_slot is None
                and not any(_block_has_review_marker(b) for b in cur_doc.blocks)
                and (
                    repaired_slots
                    or (is_meter_restamp and len(cur_doc.blocks) >= 2)  # noqa: PLR2004
                )
            ):
                pre_pin_good = good_count
                forced_review_slot = (
                    repaired_slots[0]
                    if repaired_slots
                    else len(cur_doc.blocks) - 1
                )
                continue
            break

        if failed_spine or cur_doc is None or good_count < 1:
            if next_spine_idx != spine_idx and spine_idx in best_by_spine:
                _, w_doc, w_txt, w_toks = best_by_spine[spine_idx]
                return w_doc, w_txt, w_toks
            continue
        try:
            cur_doc = _renumber_local_relations(cur_doc)
        except TextScoreError, ValueError:
            if next_spine_idx != spine_idx and spine_idx in best_by_spine:
                _, w_doc, w_txt, w_toks = best_by_spine[spine_idx]
                return w_doc, w_txt, w_toks
            continue
        if validate_document(cur_doc) or not any(
            _block_has_review_marker(b) for b in cur_doc.blocks
        ):
            if next_spine_idx != spine_idx and spine_idx in best_by_spine:
                _, w_doc, w_txt, w_toks = best_by_spine[spine_idx]
                return w_doc, w_txt, w_toks
            continue

        rebased = rebase_segment_to_origin((*segment_systems, cur_doc))
        prefix = validate_system_prefix(
            rebased[:-1],
            rebased[-1],
            expected_page_system=(1, len(rebased)),
            is_final_system=is_final_system,
        )
        if prefix.status not in {
            AssemblyStatus.SUCCESS,
            AssemblyStatus.NEEDS_PERSON,
        }:
            pruned_end = _prune_doc_open_right_edge(cur_doc)
            if pruned_end is None:
                if next_spine_idx != spine_idx and spine_idx in best_by_spine:
                    _, w_doc, w_txt, w_toks = best_by_spine[spine_idx]
                    return w_doc, w_txt, w_toks
                continue
            rebased = rebase_segment_to_origin((*segment_systems, pruned_end))
            prefix = validate_system_prefix(
                rebased[:-1],
                rebased[-1],
                expected_page_system=(1, len(rebased)),
                is_final_system=is_final_system,
            )
            if prefix.status not in {
                AssemblyStatus.SUCCESS,
                AssemblyStatus.NEEDS_PERSON,
            }:
                if next_spine_idx != spine_idx and spine_idx in best_by_spine:
                    _, w_doc, w_txt, w_toks = best_by_spine[spine_idx]
                    return w_doc, w_txt, w_toks
                continue
            cur_doc = pruned_end
            last_slot_toks = 0
        out_txt = write_document(cur_doc)
        rank_score = (good_count, max(good_count, pre_pin_good))
        prev_best = best_by_spine.get(spine_idx)
        if prev_best is None or rank_score > prev_best[0]:
            best_by_spine[spine_idx] = (
                rank_score,
                cur_doc,
                out_txt,
                last_slot_toks,
            )
        if next_spine_idx != spine_idx:
            _, w_doc, w_txt, w_toks = best_by_spine[spine_idx]
            return w_doc, w_txt, w_toks
    return None


def _block_has_review_marker(blk: MeasureBlock) -> bool:
    def has_rev(ev: Event | TupletItem) -> bool:
        if isinstance(ev, TimedReview | UntimedReview):
            return True
        if isinstance(ev, Tuplet):
            return any(has_rev(it) for it in ev.items)
        return False

    return any(has_rev(ev) for vl in blk.voices for ev in vl.events)


def _open_labels_entering_block(
    doc: SystemDocument, block_index: int
) -> frozenset[int]:
    """Return relation labels open before ``doc.blocks[block_index]``."""
    if block_index <= 0:
        return frozenset(op.label for op in doc.carry_in.open)
    prefix_doc = replace(doc, blocks=doc.blocks[:block_index])
    analysis = analyze_relations(prefix_doc, build_timeline(prefix_doc))
    return frozenset(r.label for r in analysis.relations.values() if r.is_open)


def _is_non_grace_main_event(item: Event | TupletItem) -> bool:
    """Return whether ``item`` belongs to a voice line's non-grace main run."""
    if isinstance(item, Note):
        return not any(isinstance(fl, Grace) for fl in item.flags)
    return isinstance(item, Rest | Spacer | TimedReview)


def _main_seq_l1_beam_state(item: Event | TupletItem) -> BeamState | None:
    """Return level-1 beam state on a non-grace main-sequence event."""
    if isinstance(item, Note | Rest) and _is_non_grace_main_event(item):
        for fl in item.flags:
            if isinstance(fl, Beam) and fl.level == 1:
                return fl.state
    elif isinstance(item, Spacer):
        for bm in item.beams:
            if bm.level == 1:
                return bm.state
    return None


def _clear_main_seq_beams(item: Event | TupletItem) -> Event | TupletItem:
    """Remove all beam flags from a non-grace main-sequence event."""
    if isinstance(item, Note) and _is_non_grace_main_event(item):
        return replace(
            item,
            flags=tuple(fl for fl in item.flags if not isinstance(fl, Beam)),
        )
    if isinstance(item, Rest):
        return replace(
            item,
            flags=tuple(fl for fl in item.flags if not isinstance(fl, Beam)),
        )
    if isinstance(item, Spacer):
        return replace(item, beams=())
    return item


def _strip_subrun_boundary_beams(  # noqa: C901, PLR0912
    blocks: Sequence[MeasureBlock],
    *,
    strip_left: bool,
    strip_right: bool,
) -> list[MeasureBlock]:
    """Strip cross-barline beams severed at left or right sub-run boundaries."""
    cur = list(blocks)
    if not cur:
        return cur

    def collect_into(
        ev: Event | TupletItem, out_states: list[BeamState | None]
    ) -> None:
        if isinstance(ev, Tuplet):
            for it in ev.items:
                collect_into(it, out_states)
        elif _is_non_grace_main_event(ev):
            out_states.append(_main_seq_l1_beam_state(ev))

    def rewrite_with(
        ev: Event | TupletItem, drop_set: set[int], pos_ref: list[int]
    ) -> Event | TupletItem:
        if isinstance(ev, Tuplet):
            return replace(
                ev,
                items=tuple(
                    cast("TupletItem", rewrite_with(it, drop_set, pos_ref))
                    for it in ev.items
                ),
            )
        if _is_non_grace_main_event(ev):
            cur_p = pos_ref[0]
            pos_ref[0] += 1
            if cur_p in drop_set:
                return _clear_main_seq_beams(ev)
        return ev

    keys = {(vl.staff, vl.voice) for blk in cur for vl in blk.voices}
    for sv in keys:
        states: list[BeamState | None] = []
        for blk in cur:
            for vl in blk.voices:
                if (vl.staff, vl.voice) == sv:
                    for ev in vl.events:
                        collect_into(ev, states)
        if not states:
            continue
        drop_indices: set[int] = set()
        if strip_left and states[0] in {BeamState.CONTINUE, BeamState.END}:
            for idx_s, st in enumerate(states):
                if st is None:
                    break
                drop_indices.add(idx_s)
                if st is BeamState.END:
                    break
        if strip_right:
            open_start: int | None = None
            is_open = False
            for idx_s, st in enumerate(states):
                if st is BeamState.START:
                    open_start = idx_s
                    is_open = True
                elif st in {BeamState.END, None}:
                    is_open = False
            if is_open and open_start is not None:
                drop_indices.update(range(open_start, len(states)))
        if not drop_indices:
            continue

        pos_box = [0]
        for b_i, blk in enumerate(cur):
            new_vls: list[VoiceLine] = []
            for vl in blk.voices:
                if (vl.staff, vl.voice) != sv:
                    new_vls.append(vl)
                    continue
                new_vls.append(
                    replace(
                        vl,
                        events=tuple(
                            cast(
                                "Event",
                                rewrite_with(ev, drop_indices, pos_box),
                            )
                            for ev in vl.events
                        ),
                    )
                )
            cur[b_i] = replace(blk, voices=tuple(new_vls))
    if strip_left:
        cur[0] = replace(
            cur[0],
            options=tuple(
                o for o in cur[0].options if not isinstance(o, FromOption)
            ),
        )
    return cur


def _remap_carried_labels_in_blocks(  # noqa: C901
    blocks: Sequence[MeasureBlock],
    carried_map: Mapping[int, int],
    removed_carried: frozenset[int],
    local_shift: int,
) -> tuple[MeasureBlock, ...]:
    """Remap carried endpoint labels after upstream pruning/compaction."""
    active_removed: set[int] = set(removed_carried)

    def map_l(lbl: int, *, is_start: bool) -> int:
        if is_start:
            active_removed.discard(lbl)
        elif lbl in carried_map:
            return carried_map[lbl]
        return lbl + local_shift

    def rw_ev(ev: Event | TupletItem) -> Event | TupletItem | None:  # noqa: C901
        if isinstance(ev, Note):
            ps = tuple(
                replace(
                    p,
                    tie_end=(
                        None
                        if (p.tie_end is None or p.tie_end in active_removed)
                        else map_l(p.tie_end, is_start=False)
                    ),
                    tie_start=(
                        None
                        if p.tie_start is None
                        else map_l(p.tie_start, is_start=True)
                    ),
                    arc_starts=tuple(
                        map_l(a, is_start=True) for a in p.arc_starts
                    ),
                )
                for p in ev.pitches
            )
            had_rem_trem = any(
                isinstance(fl, TremoloRelation)
                and fl.role is TremoloRole.TWO_END
                and fl.label in active_removed
                for fl in ev.flags
            )
            dur = (
                replace(ev.duration, base=ev.duration.base * 2)
                if had_rem_trem
                else ev.duration
            )
            fls: list[NoteFlag] = []
            for fl in ev.flags:
                if isinstance(fl, SlurRelation | ExtendedTrillRelation):
                    if (
                        fl.role is not EndpointRole.START
                        and fl.label in active_removed
                    ):
                        continue
                    fls.append(
                        replace(
                            fl,
                            label=map_l(
                                fl.label,
                                is_start=fl.role is EndpointRole.START,
                            ),
                        )
                    )
                elif isinstance(fl, TremoloRelation):
                    if (
                        fl.role is TremoloRole.TWO_END
                        and fl.label in active_removed
                    ):
                        continue
                    fls.append(
                        replace(
                            fl,
                            label=map_l(
                                fl.label,
                                is_start=fl.role is TremoloRole.TWO_START,
                            ),
                        )
                    )
                elif isinstance(fl, ArpeggioRelation):
                    fls.append(
                        replace(fl, label=map_l(fl.label, is_start=True))
                    )
                else:
                    fls.append(fl)
            return replace(ev, duration=dur, pitches=ps, flags=tuple(fls))
        if isinstance(ev, Tuplet):
            its = tuple(
                cast("TupletItem", r)
                for it in ev.items
                if (r := rw_ev(it)) is not None
            )
            return replace(ev, items=its)
        if isinstance(
            ev, HairpinStart | OttavaStart | DashesStart | LineStart
        ) or (
            isinstance(ev, PedalLine) and ev.action is PedalAction.LINE_START
        ):
            return replace(ev, label=map_l(ev.label, is_start=True))
        if isinstance(
            ev,
            HairpinEnd | OttavaEnd | DashesEnd | LineEnd | TrillEnd | PedalLine,
        ):
            if ev.label in active_removed:
                return None
            return replace(ev, label=map_l(ev.label, is_start=False))
        return ev

    return tuple(
        replace(
            blk,
            voices=tuple(
                replace(
                    vl,
                    events=tuple(
                        cast("Event", r)
                        for e in vl.events
                        if (r := rw_ev(e)) is not None
                    ),
                )
                for vl in blk.voices
            ),
        )
        for blk in blocks
    )


def _prune_subrun_open_tails_across_systems(  # noqa: C901, PLR0911
    built_run: list[tuple[int, SystemDocument, tuple[int, ...]]],
) -> list[tuple[int, SystemDocument, tuple[int, ...]]] | None:
    """Strip spanners left open at the end of ``built_run`` from any system."""
    cur = list(built_run)
    for _ in range(4):
        if not cur:
            return None
        final_open = carry_out(cur[-1][1]).open
        if not final_open:
            return cur
        dangling_keys = {(op.kind, op.start) for op in final_open}
        next_cur: list[tuple[int, SystemDocument, tuple[int, ...]]] = []
        prev_sys: SystemDocument | None = None
        for sys_pos, (c_idx, doc, locs) in enumerate(cur, start=1):
            if prev_sys is None:
                rebound = doc
            else:
                kp, mp, cp = header_state_after(prev_sys)
                cout_p = carry_out(prev_sys)
                new_by_key = {
                    (op.kind, op.start): op.label for op in cout_p.open
                }
                c_map = {
                    old_op.label: new_by_key[(old_op.kind, old_op.start)]
                    for old_op in doc.carry_in.open
                    if (old_op.kind, old_op.start) in new_by_key
                }
                removed_c = frozenset(
                    old_op.label
                    for old_op in doc.carry_in.open
                    if (old_op.kind, old_op.start) not in new_by_key
                )
                shift = max((op.label for op in cout_p.open), default=0) + 10
                remapped_blks = _remap_carried_labels_in_blocks(
                    doc.blocks, c_map, removed_c, shift
                )
                rebound = replace(
                    doc,
                    key=kp,
                    time=mp,
                    clefs=cp,
                    carry=cout_p.accidental_scope,
                    system=sys_pos,
                    carry_in=cout_p,
                    blocks=remapped_blks,
                )
            try:
                rebound = _renumber_local_relations(rebound)
            except TextScoreError, ValueError:
                return None
            if validate_document(rebound):
                return None
            cin_keys = {(op.kind, op.start) for op in rebound.carry_in.open}
            local_dangling = frozenset(
                op.label
                for op in carry_out(rebound).open
                if (op.kind, op.start) in dangling_keys
                and (op.kind, op.start) not in cin_keys
            )
            if local_dangling:
                stripped_blks = tuple(
                    replace(
                        blk,
                        options=tuple(
                            o
                            for o in blk.options
                            if not isinstance(o, ToOption)
                        ),
                        voices=tuple(
                            replace(
                                vl,
                                events=tuple(
                                    cast("Event", rew)
                                    for ev in vl.events
                                    if (
                                        rew := _strip_open_starts_in_event(
                                            ev, local_dangling
                                        )
                                    )
                                    is not None
                                ),
                            )
                            for vl in blk.voices
                        ),
                    )
                    for blk in rebound.blocks
                )
                try:
                    rebound = _renumber_local_relations(
                        replace(rebound, blocks=stripped_blks)
                    )
                except TextScoreError, ValueError:
                    return None
                if validate_document(rebound):
                    return None
            next_cur.append((c_idx, rebound, locs))
            prev_sys = rebound
        cur = next_cur
    return cur if not carry_out(cur[-1][1]).open else None


def split_segment_around_review_markers(  # noqa: C901, PLR0912, PLR0915
    seg: Sequence[tuple[int, SystemDocument]],
) -> list[list[tuple[int, SystemDocument, tuple[int, ...]]]]:
    """Split ``seg`` at review-marked bars into clean multi-system sub-runs."""
    if not seg:
        return []
    first_doc = seg[0][1]
    cur_key = first_doc.key
    cur_meter = first_doc.time
    c1, c2 = first_doc.clefs
    cur_carry = first_doc.carry
    doc_by_c: dict[int, SystemDocument] = dict(seg)

    runs: list[
        list[
            tuple[
                int,
                int,
                MeasureBlock,
                tuple[int, Meter, tuple[Clef, Clef], CarryMode],
            ]
        ]
    ] = []
    cur_run: list[
        tuple[
            int,
            int,
            MeasureBlock,
            tuple[int, Meter, tuple[Clef, Clef], CarryMode],
        ]
    ] = []

    for c_idx, doc in seg:
        for loc_i, blk in enumerate(doc.blocks, start=1):
            state_before = (cur_key, cur_meter, (c1, c2), cur_carry)
            for opt in blk.options:
                if isinstance(opt, KeyOption):
                    cur_key = opt.fifths
                elif isinstance(opt, TimeOption):
                    cur_meter = opt.meter
            for vl in blk.voices:
                for ev in vl.events:
                    if isinstance(ev, ClefChange):
                        if vl.staff == 1:
                            c1 = ev.clef
                        else:
                            c2 = ev.clef

            if _block_has_review_marker(blk):
                if cur_run:
                    runs.append(cur_run)
                    cur_run = []
                continue
            if not cur_run and any(
                isinstance(o, FromOption) for o in blk.options
            ):
                continue
            cur_run.append((c_idx, loc_i, blk, state_before))
    if cur_run:
        runs.append(cur_run)

    out_subsegs: list[list[tuple[int, SystemDocument, tuple[int, ...]]]] = []
    for run in runs:
        items = list(run)
        while items and any(
            isinstance(o, ToOption) for o in items[-1][2].options
        ):
            items.pop()
        if not items:
            continue
        # Group consecutive items by source system c_idx
        grouped: list[
            tuple[
                int,
                list[
                    tuple[
                        int,
                        MeasureBlock,
                        tuple[int, Meter, tuple[Clef, Clef], CarryMode],
                    ]
                ],
            ]
        ] = []
        for c_idx, loc_i, blk, st_b in items:
            if grouped and grouped[-1][0] == c_idx:
                grouped[-1][1].append((loc_i, blk, st_b))
            else:
                grouped.append((c_idx, [(loc_i, blk, st_b)]))

        built_run: list[tuple[int, SystemDocument, tuple[int, ...]]] = []
        prev_doc: SystemDocument | None = None
        run_ok = True
        for sys_pos, (c_idx, g_items) in enumerate(grouped, start=1):
            loc_indices = tuple(li for li, _, _ in g_items)
            blks = [b for _, b, _ in g_items]
            kept_headings = (
                doc_by_c[c_idx].headings if loc_indices[0] == 1 else ()
            )
            if prev_doc is None:
                key0, meter0, clefs0, carry0 = g_items[0][2]
                orig_d0 = doc_by_c[c_idx]
                rem_0 = _open_labels_entering_block(orig_d0, loc_indices[0] - 1)
                blks_0 = _strip_subrun_boundary_beams(
                    _remap_carried_labels_in_blocks(blks, {}, rem_0, 0),
                    strip_left=True,
                    strip_right=(loc_indices[-1] < len(orig_d0.blocks)),
                )
                cin = CarryState(
                    blks_0[0].number, Fraction(0), (), carry0, (), ()
                )
                cand_sys = SystemDocument(
                    key0,
                    meter0,
                    clefs0,
                    carry0,
                    1,
                    sys_pos,
                    cin,
                    kept_headings,
                    tuple(blks_0),
                )
            else:
                key_p, meter_p, clefs_p = header_state_after(prev_doc)
                cout_p = carry_out(prev_doc)
                orig_d_cur = doc_by_c[c_idx]
                orig_cin_open = orig_d_cur.carry_in.open
                new_by_key = {
                    (op.kind, op.start): op.label for op in cout_p.open
                }
                c_map = {
                    old_op.label: new_by_key[(old_op.kind, old_op.start)]
                    for old_op in orig_cin_open
                    if (old_op.kind, old_op.start) in new_by_key
                }
                rem_c = frozenset(
                    old_op.label
                    for old_op in orig_cin_open
                    if (old_op.kind, old_op.start) not in new_by_key
                )
                shift = max((op.label for op in cout_p.open), default=0) + 10
                remapped_blks = tuple(
                    _strip_subrun_boundary_beams(
                        _remap_carried_labels_in_blocks(
                            blks, c_map, rem_c, shift
                        ),
                        strip_left=False,
                        strip_right=(loc_indices[-1] < len(orig_d_cur.blocks)),
                    )
                )
                cand_sys = SystemDocument(
                    key_p,
                    meter_p,
                    clefs_p,
                    cout_p.accidental_scope,
                    1,
                    sys_pos,
                    cout_p,
                    kept_headings,
                    remapped_blks,
                )
            try:
                norm_sys = _renumber_local_relations(cand_sys)
            except TextScoreError, ValueError:
                run_ok = False
                break
            if validate_document(norm_sys):
                run_ok = False
                break
            built_run.append((c_idx, norm_sys, loc_indices))
            prev_doc = norm_sys

        if run_ok and built_run:
            pruned_run = _prune_subrun_open_tails_across_systems(built_run)
            if pruned_run:
                out_subsegs.append(pruned_run)
    return out_subsegs
