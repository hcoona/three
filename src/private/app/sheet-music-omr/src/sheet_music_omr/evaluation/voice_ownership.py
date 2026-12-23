"""Supplementary, post-freeze voice observations on synthetic piano systems.

The caller binds the reference systems and bar correspondence independently
of P0. This does not align scores, score rests or grace notes, or decide
whether an entire reading is correct.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sheet_music_omr.assembly import AssemblyStatus, assemble
from sheet_music_omr.model import Endpoint, Note
from sheet_music_omr.semantics import analyze
from sheet_music_omr.timeline import build_timeline
from sheet_music_omr.writer import write_document

if TYPE_CHECKING:
    from fractions import Fraction

    from sheet_music_omr.edition import FirstReading
    from sheet_music_omr.model import AssembledScore, SystemDocument

# Written step and octave (not shifted by ottava), resolved alteration.
type WrittenPitch = tuple[str, int, int]


@dataclass(frozen=True, slots=True, order=True)
class MemberAddress:
    """One timed pitch, independent of its voice and companions."""

    measure: int
    staff: int
    displayed_staff: int
    onset: Fraction
    duration: Fraction
    pitch: WrittenPitch


@dataclass(frozen=True, slots=True)
class Ownership:
    """Voice, event membership and incoming tie in the assembled score.

    tie_from locates a named tie's source in this score, not a stable ID
    across edits. A later ending's tie-in has no named source endpoint.
    """

    voice: int
    chord: tuple[WrittenPitch, ...]
    continuation: bool
    tie_from: Endpoint | None = None


@dataclass(frozen=True, slots=True)
class MemberComparison:
    """Retain missing, extra and shared heads without guessing a pairing."""

    address: MemberAddress
    expected: tuple[Ownership, ...]
    observed: tuple[Ownership, ...]

    @property
    def attack_owner_changed(self) -> bool | None:
        """Compare only unique attacks with the same chord membership."""
        if len(self.expected) != 1 or len(self.observed) != 1:
            return None
        before, after = self.expected[0], self.observed[0]
        if (
            before.continuation
            or after.continuation
            or before.chord != after.chord
        ):
            return None
        return before.voice != after.voice


@dataclass(frozen=True, slots=True)
class VoiceObservation:
    """An unavailable path has no comparison rows, not zero errors."""

    unavailable: str | None
    members: tuple[MemberComparison, ...] = ()


def _same_slot(expected: SystemDocument, observed: SystemDocument) -> bool:
    def spans(
        system: SystemDocument,
    ) -> tuple[tuple[int, Fraction, Fraction, Fraction], ...]:
        return tuple(
            (f.measure, f.start, f.end, f.length)
            for f in build_timeline(system).frames
        )

    return (
        expected.page == observed.page
        and expected.system == observed.system
        and spans(expected) == spans(observed)
    )


def _members(
    score: AssembledScore,
) -> dict[MemberAddress, list[Ownership]] | None:
    analysis = analyze(score)
    members: dict[MemberAddress, list[Ownership]] = defaultdict(list)
    for frame in analysis.timeline.frames:
        if {line.staff for line in frame.block.voices} != {1, 2}:
            return None
    for p in analysis.timeline.events():
        if not isinstance(p.event, Note) or p.is_grace:
            continue
        pitches: list[WrittenPitch] = []
        for index, head in enumerate(p.event.pitches, 1):
            alter = analysis.pitches.resolved[p.ident, index].alter
            if not isinstance(alter, int):
                return None
            pitches.append((head.step, head.octave, alter))
        # Sort only the membership signature; ties belong to the original heads.
        chord = tuple(sorted(pitches))
        for pitch, head in zip(pitches, p.event.pitches, strict=True):
            address = MemberAddress(
                p.frame.measure,
                p.staff,
                p.displayed_staff,
                p.onset,
                p.duration,
                pitch,
            )
            source = None
            if head.tie_end is not None:
                start = analysis.relations.relations[head.tie_end].start
                if start is None or start.member is None:
                    return None
                source = Endpoint(*start.key)
            continuation = head.tie_in or source is not None
            members[address].append(
                Ownership(p.voice, chord, continuation, source)
            )
    return members


def _first_pass(
    reference: tuple[SystemDocument, ...],
    reading: FirstReading,
    *,
    autonomous: bool,
) -> AssembledScore | str:
    if autonomous is not True:
        return "not_autonomous"
    systems = tuple(s for s in reading.systems if s is not None)
    if (
        len(systems) != len(reference)
        or len(systems) != len(reading.systems)
        or reading.abstention_reasons != (None,) * len(systems)
        or reading.raw_texts != tuple(map(write_document, systems))
    ):
        return "incomplete_reading"
    result = assemble(systems)
    if result.status is not AssemblyStatus.SUCCESS or result.score is None:
        return result.status.value
    if not all(
        _same_slot(a, b) for a, b in zip(reference, systems, strict=True)
    ):
        return "grid_mismatch"
    return result.score


def observe_voice_ownership(
    reference: tuple[SystemDocument, ...],
    reading: FirstReading,
    *,
    autonomous: bool,
) -> VoiceObservation:
    """Observe a complete P0 on the prebound synthetic system and bar grid.

    Set autonomous only for an independently confirmed unmarked first pass,
    never for recovered output. FirstReading alone cannot prove provenance.
    Require both staff lines in each assembled bar of these exercises.
    """
    if (
        not reference
        or tuple(sorted(reference, key=lambda s: (s.page, s.system)))
        != reference
    ):
        return VoiceObservation("invalid_reference")
    target = assemble(reference)
    if target.status is not AssemblyStatus.SUCCESS or target.score is None:
        return VoiceObservation("invalid_reference")
    expected = _members(target.score)
    if not expected:
        return VoiceObservation("unsupported_reference")
    score = _first_pass(reference, reading, autonomous=autonomous)
    if isinstance(score, str):
        return VoiceObservation(score)
    observed = _members(score)
    if observed is None:
        return VoiceObservation("unsupported_reading")
    return VoiceObservation(
        None,
        tuple(
            MemberComparison(
                key, tuple(expected.get(key, ())), tuple(observed.get(key, ()))
            )
            for key in sorted(expected.keys() | observed.keys())
        ),
    )
