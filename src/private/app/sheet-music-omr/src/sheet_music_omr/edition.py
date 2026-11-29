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

from dataclasses import dataclass, replace
from fractions import Fraction
from typing import TYPE_CHECKING, cast

from sheet_music_omr.assembly import (
    AssemblyResult,
    AssemblyStatus,
    SourceDiagnostic,
    assemble,
    header_state_after,
)
from sheet_music_omr.diagnostics import Location, TextScoreError, assembly
from sheet_music_omr.model import (
    ArpeggioRelation,
    CarryState,
    DashesStart,
    EndpointRole,
    ExtendedTrillRelation,
    HairpinStart,
    LineStart,
    MeasureBlock,
    Note,
    OttavaStart,
    PedalAction,
    PedalLine,
    SlurRelation,
    SystemDocument,
    TimedReview,
    ToOption,
    TremoloRelation,
    Tuplet,
    UntimedReview,
)
from sheet_music_omr.musicxml_forward import (
    ReviewRequiredError,
    to_musicxml_text,
)
from sheet_music_omr.musicxml_reverse import MusicXmlError, from_musicxml
from sheet_music_omr.parser import parse_document
from sheet_music_omr.semantics import carry_out, validate_document
from sheet_music_omr.timeline import build_timeline
from sheet_music_omr.writer import (
    write_carry_state,
    write_document,
    write_event,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from sheet_music_omr.model import Clef, Event, NoteFlag, TupletItem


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


def _format_clef_header(clefs: tuple[Clef, Clef]) -> str:
    parts: list[str] = []
    for clef in clefs:
        change = {1: "+8", -1: "-8"}.get(clef.octave_change, "")
        parts.append(f"{clef.sign}{clef.line}{change}")
    return " ".join(parts)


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
    return reparsed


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
        doc = replace(doc, blocks=shifted_blocks)
        rebound = replace(rebound, blocks=shifted_blocks)
    # Re-serialize header + body so omitted/explicit key/time block options
    # stay consistent with the rebound system header.
    body_lines = [
        ln
        for ln in write_document(doc).splitlines()
        if not ln.startswith(
            (
                "format: ",
                "key: ",
                "time: ",
                "clefs: ",
                "carry: ",
                "page: ",
                "system: ",
                "carry-in: ",
            )
        )
    ]
    header_lines = [
        "format: text-score/2",
        f"key: {rebound.key}",
        f"time: {rebound.time.numerator}/{rebound.time.denominator}",
        f"clefs: {_format_clef_header(rebound.clefs)}",
        f"carry: {rebound.carry}",
        f"page: {rebound.page}",
        f"system: {rebound.system}",
        f"carry-in: {write_carry_state(rebound.carry_in)}",
    ]
    reparsed = parse_document("\n".join([*header_lines, *body_lines]) + "\n")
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
            and str(fl.role) in {"start", "first"}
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
        return replace(
            ev,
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


def _renumber_local_relations(doc: SystemDocument) -> SystemDocument:
    """Compact remaining ``@rN`` labels in ``doc`` after pruning open starts."""
    carry_labels = {op.label for op in doc.carry_in.open}
    next_id = (max(carry_labels) + 1) if carry_labels else 1
    mapping: dict[int, int] = {lbl: lbl for lbl in carry_labels}

    def map_lbl(old: int) -> int:
        nonlocal next_id
        if old not in mapping:
            mapping[old] = next_id
            next_id += 1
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
            HairpinStart | OttavaStart | PedalLine | DashesStart | LineStart,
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
