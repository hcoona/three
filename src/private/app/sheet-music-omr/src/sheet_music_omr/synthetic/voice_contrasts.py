"""Whole-score lower-voice contrasts before annotation and engraving."""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import product
from typing import TYPE_CHECKING, Literal

from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.measures import STEPS, chord_key, lines_of
from sheet_music_omr.model import (
    AssembledScore,
    Duration,
    Meter,
    Note,
    Pitch,
    Stem,
    StemDirection,
    VoiceLine,
)
from sheet_music_omr.musicxml_forward import ReviewRequiredError
from sheet_music_omr.review import review_markers
from sheet_music_omr.semantics import analyze, check_document

if TYPE_CHECKING:
    from sheet_music_omr.model import HeadedBlock
    from sheet_music_omr.timeline import Frame, Timeline

_WIDTH = 4
_THIRD = 2  # Diatonic steps, not semitones.
_UP = Stem(StemDirection.UP)
_DOWN = Stem(StemDirection.DOWN)
_HALF = Duration(2)
_QUARTER = Duration(4)
_STEPS = frozenset(STEPS)
type Control = Literal["absent", "chord", "successive"]


@dataclass(frozen=True, slots=True)
class VoiceContrast:
    """A complete edition and its structural edit, not a training admission."""

    first_measure: int
    staff: int
    control: Control
    pitches: tuple[Pitch, ...]
    second_voice: tuple[bool, ...]
    score: AssembledScore


def _plain(pitch: Pitch) -> bool:
    return (
        isinstance(pitch, Pitch)
        and isinstance(pitch.step, str)
        and pitch.step in _STEPS
        and type(pitch.octave) is int
        and pitch.octave in range(10)
        and pitch == Pitch(pitch.step, None, pitch.octave)
    )


def _upper_line(
    timeline: Timeline, frame: Frame, staff: int, lower: Pitch
) -> VoiceLine:
    if frame.meter != Meter(2, 4) or frame.length != _HALF.value:
        msg = "Expected full 2/4 bars"
        raise ValueError(msg)
    lines = lines_of(timeline, frame)
    own = [line for line in lines if line.line.staff == staff]
    if len(own) != 1 or own[0].line.voice != 1 or len(lines) == 1:
        msg = "Expected both staves and only voice 1 on the selected staff"
        raise ValueError(msg)
    if any(p.displayed_staff != p.staff for line in lines for p in line.events):
        msg = "Cross-staff events in the window"
        raise ValueError(msg)
    for p in own[0].events:
        # Flipping the existing stems only on positive examples would
        # advertise the answer even if the additional head were invisible.
        if (
            not isinstance(p.event, Note)
            or p.is_grace
            or _UP not in p.event.flags
        ):
            msg = "Expected only up-stem notes on the selected staff"
            raise ValueError(msg)
        if chord_key(p.event.pitches[0])[0] - chord_key(lower)[0] < _THIRD:
            msg = "Expected the lower pitch at least a third below every head"
            raise ValueError(msg)
    return own[0].line


def _alternatives(
    item: HeadedBlock, upper: VoiceLine, pitch: Pitch, control: Control
) -> tuple[HeadedBlock, HeadedBlock]:
    block = item.block
    index = block.voices.index(upper)

    def with_lines(*lines: VoiceLine) -> HeadedBlock:
        voices = block.voices[:index] + lines + block.voices[index + 1 :]
        return replace(item, block=replace(block, voices=voices))

    lower = VoiceLine(upper.staff, 2, (Note((pitch,), _HALF, (_DOWN,)),))
    separate = with_lines(upper, lower)
    if control == "absent":
        return item, separate

    # Do not move a finger, tie or other mark to a new chord or onset.
    note = upper.events[0]
    if (
        len(upper.events) != 1
        or not isinstance(note, Note)
        or len(note.pitches) != 1
        or not _plain(note.pitches[0])
        or note.duration != _HALF
        or note.flags != (_UP,)
    ):
        msg = "Grouping controls require a single plain half note"
        raise ValueError(msg)
    if control == "chord":
        events = (replace(note, pitches=(pitch, *note.pitches)),)
    else:
        events = (
            replace(note, duration=_QUARTER),
            Note((pitch,), _QUARTER, (_DOWN,)),
        )
    return with_lines(replace(upper, events=events)), separate


def lower_voice_contrasts(
    score: AssembledScore,
    *,
    first_measure: int,
    staff: int,
    pitches: tuple[Pitch, ...],
    control: Control,
) -> tuple[VoiceContrast, ...]:
    """Vary a second line independently in four specified consecutive bars.

    Supply one unmarked written pitch per bar. True adds a down-stem half
    note in voice 2, never a tie. False leaves the original line alone
    (absent), puts the same head on its stem (chord), or writes upper then
    lower quarters with opposite stems on one line (successive). Only the
    last control changes durations. Nothing inserts a rest. Return all 16
    paths, False before True in bar order, or raise without moving the
    window or returning a partial family.

    Keep this edit record with the source and the separate annotation log.
    Check actual breaks, visible ink and supervision after engraving.
    """
    if not isinstance(score, AssembledScore):
        msg = "Expected a complete score"
        raise TypeError(msg)
    if type(staff) is not int or staff not in (1, 2):
        msg = "Expected staff 1 or 2"
        raise ValueError(msg)
    if (
        type(first_measure) is not int
        or not 1 <= first_measure <= len(score.blocks) - _WIDTH + 1
    ):
        msg = "Expected four consecutive source measures"
        raise ValueError(msg)
    if control not in ("absent", "chord", "successive"):
        msg = "Expected absent, chord or successive control"
        raise ValueError(msg)
    pitches = tuple(pitches)
    if len(pitches) != _WIDTH or not all(map(_plain, pitches)):
        msg = "Expected four plain written pitches"
        raise ValueError(msg)
    base = analyze(score)
    if base.diagnostics:
        raise TextScoreError(base.diagnostics)
    if markers := review_markers(score):
        raise ReviewRequiredError(markers)

    start = first_measure - 1
    end = start + _WIDTH
    choices = []
    for i, pitch in enumerate(pitches, start):
        frame = base.timeline.frames[i]
        upper = _upper_line(base.timeline, frame, staff, pitch)
        choices.append(_alternatives(score.blocks[i], upper, pitch, control))

    results = []
    for path in product((False, True), repeat=_WIDTH):
        window = tuple(pair[on] for pair, on in zip(choices, path, strict=True))
        blocks = score.blocks[:start] + window + score.blocks[end:]
        edition = replace(score, blocks=blocks)
        check_document(edition)
        results.append(
            VoiceContrast(first_measure, staff, control, pitches, path, edition)
        )
    return tuple(results)
