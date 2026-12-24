"""Exact whole-score shift warnings for a screened synthetic source roster.

These lossy clocks find reasons to investigate, never proof of work identity,
novelty, or correct printed notation. They neither align excerpts nor replace
arrangement, near-duplicate, exclusion or development-reference screening.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from typing import TYPE_CHECKING

from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.model import AssembledScore, Note
from sheet_music_omr.parser import parse_document
from sheet_music_omr.review import review_markers
from sheet_music_omr.semantics import analyze
from sheet_music_omr.training.work_partitions import WorkLink
from sheet_music_omr.writer import write_document

if TYPE_CHECKING:
    from collections.abc import Iterable
    from fractions import Fraction

    from sheet_music_omr.model import Pitch
    from sheet_music_omr.semantics import Analysis
    from sheet_music_omr.timeline import Placed
    from sheet_music_omr.training.work_partitions import ScreenedSource

# Written time, not playback order. The chromatic coordinate includes ottava.
type _Event = tuple[Fraction, Fraction, int]
type _Groups = tuple[tuple[str, ...], ...]
_STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


@dataclass(frozen=True, slots=True, repr=False)
class ShiftWitnesses:
    """Private groups of source IDs matching under one or both projections."""

    heads: _Groups
    attacks: _Groups

    def unresolved_links(self) -> frozenset[WorkLink]:
        """Hold each unresolved group with a star, not all pairwise edges."""
        return frozenset(
            WorkLink(group[0], other, "uncertain")
            for group in (*self.heads, *self.attacks)
            for other in group[1:]
        )


def _attack_end(analysis: Analysis, placed: Placed, pitch: Pitch) -> Fraction:
    # Follow named members, including cross-voice ties. Equal pitch and an
    # adjacent onset alone would also join a genuine second attack.
    end = placed.end_time
    while pitch.tie_start is not None:
        point = analysis.relations.relations[pitch.tie_start].end
        if point is None or point.pitch is None or point.placed.time != end:
            msg = "Unresolved tie chain"
            raise ValueError(msg)
        end = point.placed.end_time
        pitch = point.pitch
    return end


def _clock(length: Fraction, events: list[_Event]) -> str:
    # Normalize one global offset, not one per staff, bar, voice or chord.
    floor = min(pitch for _, _, pitch in events)
    digest = sha256(f"{length}\n".encode())
    for onset, duration, pitch in sorted(events):
        digest.update(f"{onset} {duration} {pitch - floor}\n".encode())
    return digest.hexdigest()


def _clocks(score: AssembledScore) -> tuple[str, str]:
    analysis = analyze(score)
    if analysis.diagnostics or review_markers(score):
        msg = "Shift screen needs a valid, resolved whole score"
        raise ValueError(msg)
    timeline = analysis.timeline
    length = timeline.end_time - timeline.start_time
    heads: list[_Event] = []
    attacks: list[_Event] = []
    for placed in timeline.events():
        if not isinstance(placed.event, Note):
            continue
        onset = placed.time - timeline.start_time
        for i, pitch in enumerate(placed.event.pitches, 1):
            value = analysis.pitches.resolved[placed.ident, i]
            if (
                placed.is_grace
                or pitch.tie_in
                or not isinstance(value.alter, int)
            ):
                msg = "Unsupported or unresolved pitch in shift screen"
                raise ValueError(msg)
            height = 12 * value.octave + _STEPS[value.step] + value.alter
            heads.append((onset, placed.duration, height))
            if pitch.tie_end is None:
                end = _attack_end(analysis, placed, pitch)
                attacks.append((onset, end - placed.time, height))
    if not attacks:
        msg = "Shift screen needs pitched attacks"
        raise ValueError(msg)
    return _clock(length, heads), _clock(length, attacks)


def _collisions(buckets: dict[str, list[str]], pins: dict[str, str]) -> _Groups:
    # Identical input bytes already group in work_constraints. When another
    # edition collides, keep every member visible in the returned group.
    return tuple(
        sorted(
            tuple(sorted(keys))
            for keys in buckets.values()
            if len({pins[key] for key in keys}) > 1
        )
    )


def _bound_score(score: AssembledScore, pin: str) -> AssembledScore:
    # Semantic analysis assumes a syntax tree the parser could have produced.
    # A constructed empty chord, for example, advances time without a head.
    text = write_document(score)
    if sha256(text.encode()).hexdigest() != pin:
        msg = "Score differs from its canonical binding"
        raise ValueError(msg)
    try:
        parsed = parse_document(text)
    except TextScoreError:
        msg = "Invalid shift screen syntax"
        raise ValueError(msg) from None
    if not isinstance(parsed, AssembledScore) or write_document(parsed) != text:
        msg = "Expected a canonical assembled score"
        raise ValueError(msg)
    return parsed


def shift_witnesses(
    sources: Iterable[ScreenedSource],
    scores: Iterable[tuple[str, AssembledScore]],
) -> ShiftWitnesses:
    """Check a complete, independently bound pre-annotation roster.

    Compare multisets of pitched onsets and durations across the entire
    grand staff. The heads clock retains tied segments; the attacks clock
    collapses explicit ties. Both ignore labels, placements, spelling,
    articulation and the division into voices and bars. Neither distinguishes
    a written rest from a silent gap. Fail rather than drop an input.
    """
    pins: dict[str, str] = {}
    for source in sources:
        if source.source_id in pins:
            msg = "Repeated source ID"
            raise ValueError(msg)
        pins[source.source_id] = source.score_sha256
    pending = set(pins)
    heads: dict[str, list[str]] = defaultdict(list)
    attacks: dict[str, list[str]] = defaultdict(list)
    for key, score in scores:
        if key not in pending or not isinstance(score, AssembledScore):
            msg = "Unexpected score or source ID"
            raise ValueError(msg)
        pending.remove(key)
        head, attack = _clocks(_bound_score(score, pins[key]))
        heads[head].append(key)
        attacks[attack].append(key)
    if not pins or pending:
        msg = "Empty or incomplete shift screen"
        raise ValueError(msg)
    return ShiftWitnesses(_collisions(heads, pins), _collisions(attacks, pins))
