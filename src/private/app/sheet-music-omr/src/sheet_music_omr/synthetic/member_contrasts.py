"""Vary which bass note reaches a shared stem and whether it continues."""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import pairwise, product
from typing import TYPE_CHECKING

from sheet_music_omr.measures import chord_key
from sheet_music_omr.model import (
    AssembledScore,
    Barline,
    Clef,
    ClefSign,
    Duration,
    Meter,
    Note,
    Pitch,
    RightOption,
    Stem,
)
from sheet_music_omr.musicxml_forward import ReviewRequiredError
from sheet_music_omr.review import review_markers
from sheet_music_omr.semantics import check_document

if TYPE_CHECKING:
    from sheet_music_omr.model import HeadedBlock, VoiceLine

_BASS = 2
_DYAD = 2
_DURATIONS = (Duration(2), Duration(4))


@dataclass(frozen=True, slots=True)
class BridgeContext:
    """Background around a barline, not an identity or a split certificate.

    The three rhythms use written denominators. Signed diatonic steps
    follow the top of voice 1 on the treble staff, including the step
    across the barline. Bass motion stops *before* the edited note.
    """

    treble_before: tuple[int, ...]
    treble_after: tuple[int, ...]
    bass_before: tuple[int, ...]
    treble_steps: tuple[int, ...]
    bass_steps: tuple[int, ...]

    @property
    def crossing(self) -> int:
        """Signed step from the last treble onset to the next downbeat."""
        return self.treble_steps[len(self.treble_before) - 1]


@dataclass(frozen=True, slots=True)
class MemberContrast:
    """One symbolic edition, before page breaks, annotation or engraving."""

    upper: bool
    tied: bool
    score: AssembledScore


def _notes(line: VoiceLine) -> tuple[Note, ...]:
    notes = []
    for event in line.events:
        if (
            not isinstance(event, Note)
            or event.duration not in _DURATIONS
            or len(event.flags) != 1
            or not isinstance(event.flags[0], Stem)
            or any(
                pitch != Pitch(pitch.step, None, pitch.octave)
                for pitch in event.pitches
            )
        ):
            msg = "Expected only plain, explicitly stemmed quarters and halves"
            raise ValueError(msg)
        notes.append(event)
    return tuple(notes)


def _window(
    score: AssembledScore, first_measure: int
) -> tuple[HeadedBlock, HeadedBlock]:
    if not isinstance(score, AssembledScore):
        msg = "Expected a complete score"
        raise TypeError(msg)
    if type(first_measure) is not int or not 1 <= first_measure < len(
        score.blocks
    ):
        msg = "Expected a bar with a following measure"
        raise ValueError(msg)
    check_document(score)
    if markers := review_markers(score):
        raise ReviewRequiredError(markers)
    if (
        score.key != 0
        or score.time not in (Meter(3, 4), Meter(4, 4))
        or score.clefs != (Clef(ClefSign.G, 2), Clef(ClefSign.F, 4))
    ):
        msg = "Expected a natural grand staff in 3/4 or 4/4"
        raise ValueError(msg)
    # A new r1 cannot reuse an old label, even in a distant measure.
    for item in score.blocks:
        if any(
            not isinstance(option, RightOption)
            or option.barline != Barline.FINAL
            for option in item.block.options
        ):
            msg = "Expected full bars without changes or repeats"
            raise ValueError(msg)
        _main(item, 1)
        _main(item, _BASS)
        for line in item.block.voices:
            _notes(line)
    return score.blocks[first_measure - 1], score.blocks[first_measure]


def _main(item: HeadedBlock, staff: int) -> VoiceLine:
    for line in item.block.voices:
        if line.staff == staff and line.voice == 1:
            return line
    msg = "Expected a main voice on each staff"
    raise ValueError(msg)


def _rhythm(notes: tuple[Note, ...]) -> tuple[int, ...]:
    return tuple(n.duration.base for n in notes)


def _steps(notes: tuple[Note, ...]) -> tuple[int, ...]:
    heights = (chord_key(n.pitches[-1])[0] for n in notes)
    return tuple(b - a for a, b in pairwise(heights))


def bridge_context(
    score: AssembledScore, *, first_measure: int
) -> BridgeContext:
    """Describe two plain bars without encoding the selected bass pitch."""
    left, right = _window(score, first_measure)
    before = _notes(_main(left, 1))
    after = _notes(_main(right, 1))
    bass = _notes(_main(left, _BASS))
    return BridgeContext(
        _rhythm(before),
        _rhythm(after),
        _rhythm(bass),
        _steps(before + after),
        _steps(bass[:-1]),
    )


def _edit(
    item: HeadedBlock, line: VoiceLine, index: int, pitches: tuple[Pitch, ...]
) -> HeadedBlock:
    events = list(_notes(line))
    events[index] = replace(events[index], pitches=pitches)
    voices = tuple(
        replace(v, events=tuple(events)) if v is line else v
        for v in item.block.voices
    )
    return replace(item, block=replace(item.block, voices=voices))


def member_contrasts(
    score: AssembledScore, *, first_measure: int
) -> tuple[MemberContrast, ...]:
    """Return lower then upper, each reattacked then tied, or raise.

    Start with a plain whole score, as for `bridge_context`. At the end
    of the specified bar the only bass voice must have a single note
    matching one of the two pitches on the next downbeat. Only this
    preceding pitch and the corresponding pair of tie marks may change.
    Keep the other staff, both clocks and the shared stem intact. A
    returned family still needs independent work and image checks.
    """
    left, right = _window(score, first_measure)
    if any(
        line.staff == _BASS and line.voice != 1
        for item in (left, right)
        for line in item.block.voices
    ):
        msg = "Expected one bass voice at the join"
        raise ValueError(msg)
    origin, target = _main(left, _BASS), _main(right, _BASS)
    start = _notes(origin)[-1]
    chord = _notes(target)[0]
    if (
        len(start.pitches) != 1
        or len(chord.pitches) != _DYAD
        or start.pitches[0] not in chord.pitches
        or chord_key(chord.pitches[0]) >= chord_key(chord.pitches[1])
    ):
        msg = "Expected a matching single note before an ordered dyad"
        raise ValueError(msg)

    editions = []
    for upper, tied in product((False, True), repeat=2):
        member = 1 if upper else 0
        chosen = chord.pitches[member]
        source = replace(
            start.pitches[0], step=chosen.step, octave=chosen.octave
        )
        heads = list(chord.pitches)
        if tied:
            source = replace(source, tie_start=1)
            heads[member] = replace(heads[member], tie_end=1)
        blocks = list(score.blocks)
        blocks[first_measure - 1] = _edit(left, origin, -1, (source,))
        blocks[first_measure] = _edit(right, target, 0, tuple(heads))
        variant = replace(score, blocks=tuple(blocks))
        check_document(variant)
        editions.append(MemberContrast(upper, tied, variant))
    return tuple(editions)
