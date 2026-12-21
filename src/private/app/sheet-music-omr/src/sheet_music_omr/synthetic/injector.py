"""Seeded musical annotation injection on canonical Text Score 2 trees."""

from __future__ import annotations

import hashlib
import json
import random
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from fractions import Fraction
from itertools import count
from typing import TYPE_CHECKING, cast

from sheet_music_omr.diagnostics import TextScoreError
from sheet_music_omr.evaluation.alignment import atomic_write_text
from sheet_music_omr.harness.stops import StopConditionError
from sheet_music_omr.measures import chord_key
from sheet_music_omr.model import (
    Arpeggiate,
    ArpeggioRelation,
    Articulation,
    ArticulationKind,
    AssembledScore,
    Beam,
    BeamState,
    DashesEnd,
    DashesStart,
    Dynamic,
    DynamicMark,
    DynamicText,
    EndpointRole,
    ExtendedTrillRelation,
    Fermata,
    HairpinEnd,
    HairpinKind,
    HairpinStart,
    LineEnd,
    LineStart,
    MeasureRest,
    Metronome,
    MetronomeUnit,
    Note,
    OttavaEnd,
    OttavaSign,
    OttavaStart,
    PedalAction,
    PedalLine,
    PedalSign,
    PedalSignKind,
    Pitch,
    Placement,
    Rest,
    SingleTremolo,
    SlurRelation,
    Spacer,
    Tempo,
    TremoloRelation,
    TrillEnd,
    Tuplet,
    Words,
)
from sheet_music_omr.musicxml_forward import ReviewRequiredError, to_musicxml
from sheet_music_omr.parser import parse_document
from sheet_music_omr.relations import analyze_relations, new_order
from sheet_music_omr.review import review_markers
from sheet_music_omr.semantics import analyze, validate_document
from sheet_music_omr.synthetic.fingering_patterns import select_fingerings
from sheet_music_omr.timeline import build_timeline
from sheet_music_omr.writer import write_document, write_event

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Iterator
    from pathlib import Path
    from types import UnionType
    from typing import Literal

    from sheet_music_omr.model import Direction, Event, NoteFlag, TupletItem
    from sheet_music_omr.semantics import Analysis
    from sheet_music_omr.synthetic.fingering_patterns import Addition, Pattern
    from sheet_music_omr.timeline import LeafEvent, Placed

type _Site = tuple[int, int, int]
type _PedalStyle = Literal["line", "pedstar"]

_RATES = {
    "N1": (0.3, 1.2),
    "N2": (0.15, 0.6),
    "N3": (0.1, 0.35),
    "N4": (0.05, 0.2),
    "N5": (0.4, 1.4),
    "L2": (0.4, 1.6),
    "L3": (0.5, 2.4),
    "L4": (0.2, 0.75),
    "P3": (0.15, 0.45),
}
_CATEGORIES = ("N6", *_RATES)
_TREBLE = 1
_BASS = 2
_HIGH = 6
_LOW = 2
_MAX_OCTAVE = 9
_MIN_CHORD = 2
_OCTAVE_STEPS = 7
_KEEP_DRAW_MODULUS = 8
_MAX_SPANNERS = 16
_PEDAL_MAX_MEASURES = 2
_MIN_FINGERING = 1
_MAX_FINGERING = 5
_SPARSE_SHARE = 0.25
_DENSE_START = 0.75
_SIDE_FLIP_SHARE = 0.2
_BEAT_BOUNDARY = 0
_DYNAMICS = (DynamicMark.P, DynamicMark.MP, DynamicMark.MF, DynamicMark.F)
_WORDS = ("dolce", "espressivo", "cantabile", "leggiero", "sostenuto")
_TEMPOS = (("Allegro", 120), ("Andante", 80), ("Moderato", 104), ("Adagio", 60))
_ARTICULATIONS = (
    ArticulationKind.STACCATO,
    ArticulationKind.ACCENT,
    ArticulationKind.TENUTO,
)
_LABELLED = (
    ArpeggioRelation,
    DashesStart,
    DashesEnd,
    ExtendedTrillRelation,
    HairpinStart,
    HairpinEnd,
    LineStart,
    LineEnd,
    OttavaStart,
    OttavaEnd,
    PedalLine,
    SlurRelation,
    TremoloRelation,
    TrillEnd,
)


@dataclass(frozen=True, slots=True)
class InjectionResult:
    """Canonical output notation and exact native and added category counts."""

    score: AssembledScore
    canonical_v2: str
    musicxml: bytes
    injected_counts: dict[str, int]
    native_counts: dict[str, int]
    pedal_style_used: _PedalStyle | None
    injected_by_measure: dict[int, dict[str, int]]

    def write_log(self, sample_dir: Path) -> None:
        """Write injection-log.json beside the sample's notation artifacts."""
        atomic_write_text(
            sample_dir / "injection-log.json",
            json.dumps(
                {
                    "native_counts": self.native_counts,
                    "injected_counts": self.injected_counts,
                    "injected_by_measure": self.injected_by_measure,
                    "pedal_style_used": self.pedal_style_used,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
        )


def _note(placed: Placed) -> Note:
    return cast("Note", placed.event)


def _native_counts(events: Iterable[Placed]) -> Counter[str]:
    totals: Counter[str] = Counter(dict.fromkeys(_CATEGORIES, 0))
    for placed in events:
        event = placed.event
        if isinstance(event, Note):
            totals["N6"] += sum(
                bool(pitch.fingering) for pitch in event.pitches
            )
            totals["L2"] += sum(
                isinstance(flag, SlurRelation)
                and flag.role is EndpointRole.START
                for flag in event.flags
            )
            totals["L4"] += any(
                isinstance(flag, Arpeggiate | ArpeggioRelation)
                for flag in event.flags
            )
        if isinstance(event, Note | Rest):
            totals["L3"] += sum(
                isinstance(flag, Articulation | Fermata) for flag in event.flags
            )
        if isinstance(event, MeasureRest):
            totals["L3"] += event.fermata is not None
        totals["N1"] += isinstance(event, Dynamic | DynamicText)
        totals["N2"] += isinstance(event, HairpinStart)
        totals["N3"] += isinstance(event, Words | DashesStart)
        totals["N4"] += isinstance(event, Tempo)
        totals["N5"] += _pedal_down(event)
        totals["P3"] += isinstance(event, OttavaStart)
    return totals


def _pedal_down(event: object) -> bool:
    return (
        isinstance(event, PedalSign) and event.kind is PedalSignKind.DOWN
    ) or (
        isinstance(event, PedalLine) and event.action is PedalAction.LINE_START
    )


def _rate(rng: random.Random, category: str) -> float:
    if category != "N6":
        return rng.uniform(*_RATES[category])
    draw = rng.random()
    if draw < _SPARSE_SHARE:
        return 0.0
    return (
        rng.uniform(1.5, 3.5) if draw < _DENSE_START else rng.uniform(5.0, 8.5)
    )


@dataclass(frozen=True, slots=True)
class _Span:
    start: Placed
    end: Placed

    def overlaps(self, other: _Span) -> bool:
        return (
            self.start.time < other.end.time
            and other.start.time < self.end.time
        )


def _note_spans(notes: list[Placed]) -> Iterator[_Span]:
    for index, start in enumerate(notes):
        for end in notes[index + 1 : index + 4]:
            if start.time < end.time:
                yield _Span(start, end)


def _safe_start(placed: Placed) -> bool:
    return not any(
        pitch.tie_in or pitch.tie_end is not None
        for pitch in _note(placed).pitches
    )


def _direction_key(direction: Direction) -> str:
    if isinstance(direction, Tempo):
        return "<tempo>"
    if isinstance(direction, Words):
        return '<"'
    return write_event(direction).split("[", 1)[0]


def _pedal_style(events: tuple[Placed, ...], rng: random.Random) -> _PedalStyle:
    if any(isinstance(p.event, PedalLine) for p in events):
        return "line"
    if any(isinstance(p.event, PedalSign) for p in events):
        return "pedstar"
    return rng.choice(("line", "pedstar"))


@dataclass(slots=True)
class _Edits:
    directions: dict[_Site, list[Direction]] = field(
        default_factory=lambda: defaultdict(list)
    )
    end_directions: dict[tuple[int, int], list[Direction]] = field(
        default_factory=lambda: defaultdict(list)
    )
    flags: dict[_Site, list[NoteFlag]] = field(
        default_factory=lambda: defaultdict(list)
    )
    pitches: dict[_Site, tuple[Pitch, ...]] = field(default_factory=dict)
    counts: dict[int, Counter[str]] = field(
        default_factory=lambda: defaultdict(Counter)
    )

    def record(self, category: str, where: Placed, quantity: int = 1) -> None:
        self.counts[where.frame.measure][category] += quantity

    def span(
        self, category: str, span: _Span, start: Direction, end: Direction
    ) -> None:
        self.directions[span.start.ident].append(start)
        self.directions[span.end.ident].append(end)
        self.record(category, span.start)

    def line(
        self, events: tuple[Event, ...], frame: int, voice: int
    ) -> tuple[Event, ...]:
        return (
            *self.walk(events, frame, voice, count()),
            *sorted(
                self.end_directions.get((frame, voice), ()), key=_direction_key
            ),
        )

    def walk(
        self,
        events: tuple[Event, ...],
        frame: int,
        voice: int,
        positions: Iterator[int],
    ) -> Iterator[Event]:
        for event in events:
            if isinstance(event, Tuplet):
                items = tuple(self.walk(event.items, frame, voice, positions))
                yield replace(
                    event, items=cast("tuple[TupletItem, ...]", items)
                )
                continue
            site = (frame, voice, next(positions))
            yield from sorted(self.directions.get(site, ()), key=_direction_key)
            if isinstance(event, Note):
                yield replace(
                    event,
                    pitches=self.pitches.get(site, event.pitches),
                    flags=(*event.flags, *self.flags.get(site, ())),
                )
            else:
                yield event

    def apply(self, score: AssembledScore) -> AssembledScore:
        return replace(
            score,
            blocks=tuple(
                replace(
                    headed,
                    block=replace(
                        headed.block,
                        voices=tuple(
                            replace(
                                voice,
                                events=self.line(voice.events, frame, index),
                            )
                            for index, voice in enumerate(headed.block.voices)
                        ),
                    ),
                )
                for frame, headed in enumerate(score.blocks)
            ),
        )


def _resolve_chord_fingers(
    placed: Placed, proposed: tuple[Pitch, ...], seed: str
) -> tuple[Pitch, ...]:
    """Keep native markings and the first occurrence of each new digit."""
    original = _note(placed).pitches
    reserved = {d for p in original for d in p.fingering}
    conflicts = []
    for index, (pitch, new) in enumerate(zip(original, proposed, strict=True)):
        if pitch.fingering or not new.fingering:
            continue
        (digit,) = new.fingering
        if digit in reserved:
            conflicts.append(index)
        reserved.add(digit)
    if not conflicts:
        return proposed
    available = [
        d
        for d in range(_MIN_FINGERING, _MAX_FINGERING + 1)
        if d not in reserved
    ]
    if len(available) < len(conflicts):
        msg = "insufficient distinct digits for the selected chord"
        raise StopConditionError(msg)
    # Independent draws preserve subsequent sites, densities and layout hints.
    key = json.dumps(["distinct-v1", seed, placed.ident], separators=(",", ":"))
    rng = random.Random(hashlib.sha256(key.encode()).digest())  # noqa: S311
    result = list(proposed)
    replacements = rng.sample(available, len(conflicts))
    for index, digit in zip(conflicts, replacements, strict=True):
        result[index] = replace(proposed[index], fingering=(digit,))
    return tuple(result)


def _staff_order(
    placed: Placed, proposed: tuple[Pitch, ...], seed: str
) -> tuple[Pitch, ...]:
    """Permute new digits on a compact chord without claiming a playing hand."""
    note = _note(placed)
    if (
        placed.displayed_staff != placed.staff
        or any(p.fingering or p.has_tie_marks for p in note.pitches)
        or any(isinstance(f, Arpeggiate | ArpeggioRelation) for f in note.flags)
        or any(len(p.fingering) != 1 for p in proposed)
    ):
        return proposed
    # Chord members are already validated in written low-to-high order.
    positions = [chord_key(p)[0] for p in proposed]
    digits = [p.fingering[0] for p in proposed]
    if (
        positions[-1] - positions[0] > _OCTAVE_STEPS
        or len(set(positions)) != len(positions)
        or len(set(digits)) != len(digits)
    ):
        return proposed
    # Keep one eighth of sites at the original draw, independent of all
    # other random streams. Such draws can also happen to be ordered.
    key = json.dumps(
        ["staff-order-v1", seed, placed.ident], separators=(",", ":")
    )
    if hashlib.sha256(key.encode()).digest()[0] % _KEEP_DRAW_MODULUS == 0:
        return proposed
    digits.sort(reverse=placed.staff == _BASS)
    return tuple(
        replace(p, fingering=(d,))
        for p, d in zip(proposed, digits, strict=True)
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class _FingeringPolicy:
    distinct: bool
    single_voice: bool
    outer_voice: bool
    prefer_staff_order: bool
    separate_staves: bool
    always_outside: bool = False


class _Planner:
    def __init__(
        self, base: Analysis, *, seed: str, fingers: _FingeringPolicy
    ) -> None:
        self.base = base
        self.fingers = fingers
        self.seed = seed
        self.rng = random.Random(hashlib.sha256(seed.encode("utf-8")).digest())  # noqa: S311 - reproducible sampling
        self.events = tuple(base.timeline.events())
        self.notes = [
            p
            for p in self.events
            if isinstance(p.event, Note) and not p.is_grace
        ]
        self.native = _native_counts(self.events)
        self.style: _PedalStyle = _pedal_style(self.events, self.rng)
        self.labels = count(max(base.relations.relations, default=0) + 1)
        self.edits = _Edits()
        self.spans = [
            span
            for line in base.timeline.lines
            for span in _note_spans(
                [
                    p
                    for p in line.events
                    if isinstance(p.event, Note) and not p.is_grace
                ]
            )
        ]

    def choose[T](self, candidates: Iterable[T], limit: int) -> list[T]:
        options = list(candidates)
        return self.rng.sample(options, min(limit, len(options)))

    def plan(self, enabled: Collection[str]) -> int:
        """Plan the requested categories and return the sampled N6 target."""
        finger_target = 0
        strategies = {
            "N6": self.add_fingering,
            "N1": self.add_dynamics,
            "N2": self.add_hairpins,
            "N3": self.add_words,
            "N4": self.add_tempo,
            "N5": self.add_pedal,
            "L2": self.add_slurs,
            "L3": self.add_articulations,
            "L4": self.add_arpeggios,
            "P3": self.add_ottavas,
        }
        for category, strategy in strategies.items():
            rate = _rate(self.rng, category)
            target = round(rate * len(self.base.timeline.frames))
            if category == "N6":
                finger_target = target
            gap = target - self.native[category]
            if category in enabled and gap > 0:
                strategy(gap)

        if self.fingers.prefer_staff_order and "N6" in enabled:
            self._order_chord_digits()
        return finger_target

    def _order_chord_digits(self) -> None:
        # L4 can add arpeggios after N6. Preserve the initial draw on those
        # chords and the random stream used by all the other strategies.
        attacks = Counter((p.displayed_staff, p.time) for p in self.notes)
        for placed in self.notes:
            digits = self.edits.pitches.get(placed.ident)
            if not digits or len(digits) < _MIN_CHORD:
                continue
            if attacks[placed.displayed_staff, placed.time] != 1:
                continue
            added = self.edits.flags.get(placed.ident, ())
            if any(isinstance(f, Arpeggiate | ArpeggioRelation) for f in added):
                continue
            self.edits.pitches[placed.ident] = _staff_order(
                placed, digits, self.seed
            )

    def add_fingering(self, limit: int) -> None:
        # Chord members share one printed event. Two simultaneous voices on
        # the same displayed staff can put unrelated digits in the same gap.
        owners: dict[tuple[int, Fraction], set[_Site]] = defaultdict(set)
        if self.fingers.single_voice:
            for p in self.notes:
                if any(note.fingering for note in _note(p).pitches):
                    owners[p.displayed_staff, p.time].add(p.ident)
        for placed in self.choose(self.notes, len(self.notes)):
            digits = tuple(
                pitch
                if pitch.fingering or pitch.tie_in or pitch.tie_end is not None
                else replace(
                    pitch,
                    fingering=(
                        self.rng.randint(_MIN_FINGERING, _MAX_FINGERING),
                    ),
                )
                for pitch in _note(placed).pitches
            )
            added = sum(
                a != b
                for a, b in zip(digits, _note(placed).pitches, strict=True)
            )
            if not 0 < added <= limit:
                continue
            # Draw first to preserve later proposals. An excluded site does
            # not consume the budget. Continue through the fixed permutation.
            if self.fingers.single_voice:
                occupied = owners[placed.displayed_staff, placed.time]
                if occupied - {placed.ident}:
                    continue
                occupied.add(placed.ident)
            if self.fingers.distinct and len(digits) >= _MIN_CHORD:
                digits = _resolve_chord_fingers(placed, digits, self.seed)
            self.edits.pitches[placed.ident] = digits
            self.edits.record("N6", placed, added)
            limit -= added
            if not limit:
                break

    def _anchors(
        self, kind: type | UnionType, *, boundary: bool
    ) -> Iterator[Placed]:
        blocked = {
            (p.staff, p.time) for p in self.events if isinstance(p.event, kind)
        }
        for placed in self.notes:
            site = (placed.staff, placed.time)
            if (
                site not in blocked
                and placed.staff == _TREBLE
                and (not boundary or placed.onset == _BEAT_BOUNDARY)
                and _safe_start(placed)
            ):
                blocked.add(site)
                yield placed

    def _direction(
        self, category: str, where: Placed, direction: Direction
    ) -> None:
        self.edits.directions[where.ident].append(direction)
        self.edits.record(category, where)

    def add_dynamics(self, limit: int) -> None:
        for placed in self.choose(
            self._anchors(Dynamic | DynamicText, boundary=False), limit
        ):
            self._direction("N1", placed, Dynamic(self.rng.choice(_DYNAMICS)))

    def add_words(self, limit: int) -> None:
        for placed in self.choose(
            self._anchors(Words | DashesStart, boundary=True), limit
        ):
            self._direction("N3", placed, Words(self.rng.choice(_WORDS)))

    def add_tempo(self, limit: int) -> None:
        for placed in self.choose(self._anchors(Tempo, boundary=True), limit):
            text, bpm = self.rng.choice(_TEMPOS)
            metronome = (
                Metronome(MetronomeUnit.QUARTER, bpm)
                if self.rng.choice((True, False))
                else None
            )
            self._direction("N4", placed, Tempo(text, metronome))

    def _relation_spans(self, kind: str) -> list[_Span]:
        return [
            _Span(relation.start.placed, relation.end.placed)
            for relation in self.base.relations.relations.values()
            if relation.kind == kind
            and relation.start is not None
            and relation.end is not None
        ]

    def add_hairpins(self, limit: int) -> None:
        occupied = self._relation_spans("hairpin")
        dynamics = {
            (p.staff, p.time)
            for p in self.events
            if isinstance(p.event, Dynamic)
            or any(
                isinstance(mark, Dynamic)
                for mark in self.edits.directions.get(p.ident, ())
            )
        }
        spans = self.choose(self.spans, len(self.spans))
        spans.sort(
            key=lambda span: (span.start.staff, span.start.time) not in dynamics
        )
        for span in spans:
            if any(
                span.start.staff == other.start.staff and span.overlaps(other)
                for other in occupied
            ):
                continue
            if (
                span.start.displayed_staff != span.start.staff
                or span.end.displayed_staff != span.start.staff
                or span.start.voice != span.end.voice
                or span.end.onset <= Fraction(0)
            ):
                continue
            label = next(self.labels)
            kind = self.rng.choice(tuple(HairpinKind))
            self.edits.span(
                "N2", span, HairpinStart(kind, label), HairpinEnd(label)
            )
            occupied.append(span)
            limit -= 1
            if not limit:
                break

    def _native_pedal_spans(self) -> list[_Span]:
        occupied = self._relation_spans("pedal")
        signs = sorted(
            (p for p in self.events if isinstance(p.event, PedalSign)),
            key=lambda p: (p.time, _pedal_down(p.event)),
        )
        start = None
        for mark in signs:
            if _pedal_down(mark.event):
                start = start or mark
            else:
                occupied.append(_Span(start or mark, mark))
                start = None
        if start is not None:
            last = max(self.events, key=lambda p: p.time)
            occupied.append(_Span(start, last))
        return occupied

    def add_pedal(self, limit: int) -> None:
        bass = {}
        bass_line_by_frame: dict[int, int] = {}
        for ev in self.events:
            if ev.staff == _BASS and ev.voice == 1 and ev.ident is not None:
                bass_line_by_frame.setdefault(ev.frame.index, ev.ident[1])
        for note in self.notes:
            if (
                note.staff == _BASS
                and note.voice == 1
                and note.displayed_staff == _BASS
                and _safe_start(note)
            ):
                bass.setdefault(note.time, note)
        notes = [bass[time] for time in sorted(bass)]
        spans = [
            span
            for span in _note_spans(notes)
            if span.end.frame.index
            < span.start.frame.index + _PEDAL_MAX_MEASURES
            and (
                span.end.onset > Fraction(0)
                or (
                    span.end.frame.index > 0
                    and (span.end.frame.index - 1) in bass_line_by_frame
                )
            )
            and span.end.time - span.start.time
            >= Fraction(1, span.start.frame.meter.denominator)
        ]
        occupied = self._native_pedal_spans()
        for span in self.choose(spans, len(spans)):
            if any(span.overlaps(other) for other in occupied):
                continue
            if self.style == "line":
                label = next(self.labels)
                start: Direction = PedalLine(label, PedalAction.LINE_START)
                end: Direction = PedalLine(label, PedalAction.LINE_RELEASE)
            else:
                start = PedalSign(PedalSignKind.DOWN)
                end = PedalSign(PedalSignKind.UP)
            if span.end.onset == Fraction(0):
                prev_frame = span.end.frame.index - 1
                self.edits.directions[span.start.ident].append(start)
                self.edits.end_directions[
                    (prev_frame, bass_line_by_frame[prev_frame])
                ].append(end)
                self.edits.record("N5", span.start)
            else:
                self.edits.span("N5", span, start, end)
            occupied.append(span)
            limit -= 1
            if not limit:
                break

    def add_slurs(self, limit: int) -> None:
        occupied = self._relation_spans("slur")
        spans = self.choose(self.spans, len(self.spans))
        spans.sort(
            key=lambda span: (
                span.start.displayed_staff == span.end.displayed_staff
            )
        )
        for span in spans:
            overlapping = [
                other
                for other in occupied
                if span.overlaps(other)
                or span.start.time == other.end.time
                or span.end.time == other.start.time
            ]
            if len(overlapping) >= _MAX_SPANNERS or any(
                (other.start.ident, other.end.ident)
                == (span.start.ident, span.end.ident)
                for other in overlapping
            ):
                continue
            label = next(self.labels)
            self.edits.flags[span.start.ident].append(
                SlurRelation(label, EndpointRole.START)
            )
            self.edits.flags[span.end.ident].append(
                SlurRelation(label, EndpointRole.END)
            )
            self.edits.record("L2", span.start)
            occupied.append(span)
            limit -= 1
            if not limit:
                break

    def _flag_candidates(self, flags: type | UnionType) -> Iterator[Placed]:
        return (
            p
            for p in self.notes
            if _safe_start(p)
            and not any(isinstance(flag, flags) for flag in _note(p).flags)
        )

    def add_articulations(self, limit: int) -> None:
        for placed in self.choose(
            self._flag_candidates(Articulation | Fermata), limit
        ):
            side = self.rng.choice((None, Placement.ABOVE, Placement.BELOW))
            flag = (
                Fermata(inverted=side is Placement.BELOW)
                if self.rng.randrange(4) == 0
                else Articulation(self.rng.choice(_ARTICULATIONS), side)
            )
            self.edits.flags[placed.ident].append(flag)
            self.edits.record("L3", placed)

    def add_arpeggios(self, limit: int) -> None:
        candidates = (
            p
            for p in self._flag_candidates(Arpeggiate | ArpeggioRelation)
            if len(_note(p).pitches) >= _MIN_CHORD
        )
        for placed in self.choose(candidates, limit):
            self.edits.flags[placed.ident].append(Arpeggiate())
            self.edits.record("L4", placed)

    def _ottava_candidates(self) -> Iterator[tuple[_Span, list[Placed]]]:
        relations = self._relation_spans("tie") + self._relation_spans("ottava")
        unsafe = {
            index
            for span in relations
            for index in range(span.start.frame.index, span.end.frame.index + 1)
        }
        mrest_frames: set[int] = set()
        notes_by_frame: dict[tuple[int, int], list[Placed]] = defaultdict(list)
        max_real_end: dict[int, Fraction] = defaultdict(lambda: Fraction(0))
        for placed in self.events:
            if isinstance(placed.event, MeasureRest):
                mrest_frames.add(placed.frame.index)
            if isinstance(placed.event, Note | Rest | MeasureRest):
                f_idx = placed.frame.index
                max_real_end[f_idx] = max(
                    max_real_end[f_idx], placed.onset + placed.duration
                )
            if placed.voice != 1 or placed.displayed_staff != placed.staff:
                unsafe.add(placed.frame.index)
            if isinstance(placed.event, Note):
                notes_by_frame[
                    placed.frame.index, placed.displayed_staff
                ].append(placed)
                if any(pitch.has_tie_marks for pitch in placed.event.pitches):
                    unsafe.add(placed.frame.index)
        drift_from = next(
            (
                fr.index
                for fr in self.base.timeline.frames
                if max_real_end[fr.index] < fr.end
                or (
                    fr.index in mrest_frames
                    and fr.end - fr.start != fr.meter.length
                )
            ),
            len(self.base.timeline.frames),
        )
        for span in self.spans:
            frame, staff = span.start.frame.index, span.start.staff
            if (
                frame >= drift_from
                or frame in unsafe
                or span.end.frame.index != frame
                or span.start.voice != 1
                or span.end.voice != 1
                or span.start.displayed_staff != staff
                or span.end.displayed_staff != staff
            ):
                continue
            notes = [
                p
                for p in notes_by_frame[frame, staff]
                if span.start.time <= p.time < span.end.time
            ]
            if (
                notes
                and any(p.time == span.start.time for p in notes)
                and any(p.end_time == span.end.time for p in notes)
                and all(p.end_time <= span.end.time for p in notes)
                and all(_eligible_ottava(p, staff) for p in notes)
            ):
                yield span, notes

    def add_ottavas(self, limit: int) -> None:
        candidates = list(self._ottava_candidates())
        occupied: set[int] = set()
        accidentals = {
            p.frame.index
            for p in self.events
            if isinstance(p.event, Note)
            and any(pitch.accidental is not None for pitch in p.event.pitches)
        }
        for span, notes in self.choose(candidates, len(candidates)):
            frame = span.start.frame.index
            if frame in occupied:
                continue
            alta = span.start.staff == _TREBLE
            sign = OttavaSign.OTTAVA_ALTA if alta else OttavaSign.OTTAVA_BASSA
            step = -1 if alta else 1
            label = next(self.labels)
            before = {
                p.ident: self.edits.pitches.get(p.ident, _note(p).pitches)
                for p in notes
            }
            for site, pitches in before.items():
                self.edits.pitches[site] = tuple(
                    replace(pitch, octave=pitch.octave + step)
                    for pitch in pitches
                )
            self.edits.span(
                "P3",
                span,
                OttavaStart(sign, label, sign),
                OttavaEnd(sign, label, sign),
            )
            # Octave-scoped accidentals can change a neighboring note's sound.
            if frame in accidentals and not _same_sounding(
                self.base,
                self.edits.apply(
                    cast("AssembledScore", self.base.relations.document)
                ),
            ):
                self.edits.pitches.update(before)
                self.edits.directions[span.start.ident].pop()
                self.edits.directions[span.end.ident].pop()
                self.edits.counts[span.start.frame.measure]["P3"] -= 1
                continue
            occupied.add(frame)
            if len(occupied) >= limit:
                break


def _eligible_ottava(placed: Placed, staff: int) -> bool:
    if (
        placed.is_grace
        or placed.staff != staff
        or placed.displayed_staff != staff
    ):
        return False
    return all(
        _HIGH <= pitch.octave <= _MAX_OCTAVE
        if staff == _TREBLE
        else 0 <= pitch.octave <= _LOW
        for pitch in _note(placed).pitches
    )


def _same_sounding(before: Analysis, score: AssembledScore) -> bool:
    after = analyze(score)
    return list(before.pitches.resolved.values()) == list(
        after.pitches.resolved.values()
    )


def _rename_event(event: Event, labels: dict[int, int]) -> Event:
    if isinstance(event, _LABELLED):
        return replace(event, label=labels[event.label])
    if isinstance(event, Tuplet):
        items = tuple(_rename_event(item, labels) for item in event.items)
        return replace(event, items=cast("tuple[TupletItem, ...]", items))
    if not isinstance(event, Note):
        return event
    pitches = tuple(
        replace(
            pitch,
            tie_end=None if pitch.tie_end is None else labels[pitch.tie_end],
            tie_start=None
            if pitch.tie_start is None
            else labels[pitch.tie_start],
            arc_starts=tuple(labels[label] for label in pitch.arc_starts),
        )
        for pitch in event.pitches
    )
    flags = tuple(
        replace(flag, label=labels[flag.label])
        if isinstance(flag, _LABELLED)
        else flag
        for flag in event.flags
    )
    return replace(event, pitches=pitches, flags=flags)


def _renumber(score: AssembledScore) -> tuple[AssembledScore, dict[int, int]]:
    relations = analyze_relations(score, build_timeline(score)).relations
    labels = {
        relation.label: number
        for number, relation in enumerate(
            sorted(relations.values(), key=new_order), 1
        )
    }
    numbered = replace(
        score,
        blocks=tuple(
            replace(
                item,
                block=replace(
                    item.block,
                    voices=tuple(
                        replace(
                            line,
                            events=tuple(
                                _rename_event(e, labels) for e in line.events
                            ),
                        )
                        for line in item.block.voices
                    ),
                ),
            )
            for item in score.blocks
        ),
    )
    return numbered, labels


def _placed_notes(events: Iterable[Placed]) -> Iterator[Placed]:
    return iter(
        sorted(
            (p for p in events if isinstance(p.event, Note)),
            key=lambda p: (p.frame.index, p.staff, p.voice, p.position),
        )
    )


def _outer_sides(notes: Iterable[Placed]) -> dict[_Site, str]:
    """Find the outer voices for simultaneous attacks on a printed staff."""
    groups: dict[tuple[int, Fraction], list[Placed]] = defaultdict(list)
    for p in notes:
        groups[p.displayed_staff, p.time].append(p)
    sides = {}
    for group in groups.values():
        if len(group) == 1:
            continue
        # A validated chord is in ascending order. Accidentals do not move
        # its noteheads to another line or space. Leave unisons alone.
        bounds = {
            p.ident: (
                chord_key(_note(p).pitches[0])[0],
                chord_key(_note(p).pitches[-1])[0],
            )
            for p in group
        }
        for key, (low, high) in bounds.items():
            others = [v for k, v in bounds.items() if k != key]
            if all(low > top for _, top in others):
                sides[key] = "above"
            elif all(high < bottom for bottom, _ in others):
                sides[key] = "below"
    return sides


def _staff_sides(notes: list[Placed]) -> dict[_Site, str]:
    """Leave simultaneous voices on the same staff to the voice rule."""
    attacks = Counter((p.displayed_staff, p.time) for p in notes)
    return {
        p.ident: "above" if p.displayed_staff == _TREBLE else "below"
        for p in notes
        if attacks[p.displayed_staff, p.time] == 1
        and attacks[_BASS if p.displayed_staff == _TREBLE else _TREBLE, p.time]
    }


def _with_engraving_hints(
    musicxml: bytes,
    score: AssembledScore,
    planner: _Planner,
    labels: dict[int, int],
    seed: str,
) -> bytes:
    # Text Score 2 does not encode the side of these marks.
    # Apply placement only to the engraving input, not to the label.
    rng = random.Random(  # noqa: S311 - reproducible engraving placement
        hashlib.sha256(f"{seed}:engraving".encode()).digest()
    )
    root = ET.fromstring(musicxml)  # noqa: S314 - generated by this module
    written = iter(root.findall("./part/measure/note[pitch]"))
    pairs = zip(
        _placed_notes(planner.events),
        _placed_notes(build_timeline(score).events()),
        strict=True,
    )
    outside = _outer_sides(planner.notes) if planner.fingers.outer_voice else {}
    if planner.fingers.always_outside:
        outside = {
            p.ident: "above" if p.staff == _TREBLE else "below"
            for p in planner.notes
        }
    elif planner.fingers.separate_staves:
        outside.update(_staff_sides(planner.notes))
    changed = False
    for source, output in pairs:
        attached = [next(written) for _ in _note(output).pitches]
        changed |= _place_digits(
            source, output, attached, rng, outside.get(source.ident)
        )
        slur_labels = {
            labels[added.label]
            for added in planner.edits.flags.get(source.ident, ())
            if isinstance(added, SlurRelation)
            and added.role is EndpointRole.START
        }
        changed |= _place_slurs(output, attached[0], slur_labels, rng)
    if not changed:
        return musicxml
    declaration, doctype, _ = musicxml.split(b"\n", 2)
    return b"\n".join(
        (declaration, doctype, ET.tostring(root, encoding="utf-8"), b"")
    )


def _place_digits(
    source: Placed,
    output: Placed,
    attached: list[ET.Element],
    rng: random.Random,
    outer_side: str | None,
) -> bool:
    side, flip = (
        ("above", "below")
        if source.displayed_staff == _TREBLE
        else ("below", "above")
    )
    # Always draw to keep later placements identical across the two modes.
    sampled = flip if rng.random() < _SIDE_FLIP_SHARE else side
    placement = outer_side or sampled
    changed = False
    for initial, final, xml in zip(
        _note(source).pitches, _note(output).pitches, attached, strict=True
    ):
        if not initial.fingering and final.fingering:
            for digit in xml.findall("notations/technical/fingering"):
                digit.set("placement", placement)
                changed = True
    return changed


def _place_slurs(
    output: Placed, written: ET.Element, labels: set[int], rng: random.Random
) -> bool:
    changed = False
    slurs = (
        flag for flag in _note(output).flags if isinstance(flag, SlurRelation)
    )
    for flag, xml in zip(slurs, written.findall("notations/slur"), strict=True):
        if flag.label in labels and flag.role is EndpointRole.START:
            xml.set("placement", rng.choice(("above", "below")))
            changed = True
    return changed


@dataclass(frozen=True, slots=True)
class FingeringVariants:
    """Whole editions sharing a sampled absolute N6 target and other edits."""

    target: int
    primary: InjectionResult
    omitted: InjectionResult | None
    replaced: InjectionResult | None
    moved: InjectionResult | None


def _add_digits(edits: _Edits, item: Addition) -> None:
    note = item.note
    pitches = list(_note(note).pitches)
    for offset, digit in enumerate(item.digits):
        index = -1 - offset if note.staff == _TREBLE else offset
        pitches[index] = replace(pitches[index], fingering=(digit,))
    edits.pitches[note.ident] = tuple(pitches)
    edits.record("N6", note, len(item.digits))


def inject_fingering_variants(
    score: AssembledScore,
    *,
    seed: str,
    pattern: Pattern,
    staff: int | None = None,
    other_categories: Collection[str] = (),
) -> FingeringVariants:
    """Vary local coverage without resampling the rest of the score.

    Draw the usual piece target. Fill at most the positive shortfall, on
    either or both staves. Use short runs, scattered attacks or only singles
    landing after a written leap of at least a fourth within one voice line.
    Stack from the top on staff 1, from the bottom on staff 2. Verify the
    actual printed membership separately.

    If a single note receives a new digit, also omit or replace that digit
    against the same background. Reserve a neighboring blank for moving it
    when two eligible singles are contiguous. Return None for unavailable
    controls. All editions retain native markings.
    """
    base = _checked_input(score)
    enabled = frozenset(other_categories)
    if enabled.difference(_RATES):
        msg = "Expected only known non-fingering categories"
        raise ValueError(msg)
    planner = _Planner(
        base,
        seed=seed,
        fingers=_FingeringPolicy(
            distinct=True,
            single_voice=True,
            outer_voice=False,
            prefer_staff_order=False,
            separate_staves=False,
            always_outside=True,
        ),
    )
    target = planner.plan(enabled)
    common = planner.edits
    # Do not compete with an injected arpeggio or change an ottava rewrite.
    blocked = {
        site
        for site, flags in common.flags.items()
        if any(isinstance(f, Arpeggiate) for f in flags)
    }
    selection = select_fingerings(
        planner.events,
        blocked=blocked.union(common.pitches),
        seed=seed,
        limit=target - planner.native["N6"],
        pattern=pattern,
        staff=staff,
    )
    for item in selection.background:
        _add_digits(common, item)

    def edition(change: Addition | None) -> InjectionResult:
        # Only pitches and counts are written after the common plan.
        planner.edits = replace(
            common,
            pitches=common.pitches.copy(),
            counts=defaultdict(
                Counter, {m: c.copy() for m, c in common.counts.items()}
            ),
        )
        if change is not None:
            _add_digits(planner.edits, change)
        return _finish_injection(score, planner)

    return FingeringVariants(
        target=target,
        primary=edition(selection.focus),
        omitted=edition(None) if selection.focus else None,
        replaced=edition(selection.replacement)
        if selection.replacement
        else None,
        moved=edition(selection.moved) if selection.moved else None,
    )


@dataclass(frozen=True, slots=True)
class MarkContrast:
    """One whole-score control, before checking the actual printed system.

    The word, if any, opens the given measure on staff 1. The bass site
    stays fixed even when there is no added digit. Onsets are in whole notes.
    """

    word: str | None
    word_measure: int | None
    finger_measure: int
    finger_onset: Fraction
    digit: int | None
    variant: InjectionResult


def _direct_positions(events: Iterable[Event]) -> Iterator[bool]:
    """Use the timeline's leaf numbering, even after nested tuplets."""
    for event in events:
        if isinstance(event, Tuplet):
            for _ in _direct_positions(event.items):
                yield False
        else:
            yield True


def _contrast_sites(
    base: Analysis, measure: int, staff: int
) -> Iterator[Placed]:
    lines = [
        line for line in base.timeline.lines if line.frame.measure == measure
    ]
    own = [line for line in lines if line.line.staff == staff]
    if len(own) != 1 or own[0].line.voice != 1:
        return
    line = own[0]
    events = [p for other in lines for p in other.events]
    attacks = Counter(
        p.onset
        for p in events
        if p.displayed_staff == staff and isinstance(p.event, Note)
    )
    if staff == _TREBLE and any(
        not p.onset
        and (p.is_direction or p.is_grace or p.staff != p.displayed_staff)
        for p in events
    ):
        return
    direct = _direct_positions(line.line.events)
    for placed, outside in zip(line.events, direct, strict=True):
        note = placed.event
        if (
            not outside
            or not isinstance(note, Note)
            or placed.is_grace
            or placed.displayed_staff != staff
            or attacks[placed.onset] != 1
            or not _safe_start(placed)
        ):
            continue
        if staff == _TREBLE:
            if not placed.onset:
                yield placed
        elif len(note.pitches) == 1 and not note.pitches[0].fingering:
            yield placed


def _contrast_planner(base: Analysis, seed: str) -> _Planner:
    return _Planner(
        base,
        seed=seed,
        fingers=_FingeringPolicy(
            distinct=False,
            single_voice=True,
            outer_voice=False,
            prefer_staff_order=False,
            separate_staves=True,
        ),
    )


@dataclass(frozen=True, slots=True)
class MetronomeContrast:
    """One whole edition and the mark added at the requested opening."""

    measure: int
    mark: Metronome | None
    variant: InjectionResult


def inject_metronome_contrasts(
    score: AssembledScore, *, seed: str, measure: int, per_minute: int
) -> tuple[MetronomeContrast, ...]:
    """Hold the printed number fixed while varying the beat unit.

    Return the control without a new mark, then half, quarter and eighth
    beats at the same upper-staff opening. The sounding tempi differ.
    Keep native directions in every edition. Return no controls for a
    measure with a tempo, an unsuitable opening or no sampled N4 shortfall.
    This isolated draw is not the bulk sampler's sequence of random draws.
    Verify actual printed placement, ink and breaks separately.
    """
    base = _checked_input(score)
    if type(measure) is not int or not 1 <= measure <= len(score.blocks):
        msg = "Expected a one-based source measure"
        raise ValueError(msg)
    if type(per_minute) is not int or per_minute < 1:
        msg = "Expected a positive integer per_minute"
        raise ValueError(msg)

    planner = _contrast_planner(base, seed)
    target = round(_rate(planner.rng, "N4") * len(score.blocks))
    if target <= planner.native["N4"] or any(
        p.frame.measure == measure and isinstance(p.event, Tempo)
        for p in planner.events
    ):
        return ()
    site = next(_contrast_sites(base, measure, _TREBLE), None)
    if site is None:
        return ()

    original = _finish_injection(score, planner)
    results = [MetronomeContrast(measure, None, original)]
    for unit in (
        MetronomeUnit.HALF,
        MetronomeUnit.QUARTER,
        MetronomeUnit.EIGHTH,
    ):
        mark = Metronome(unit, per_minute)
        planner.edits = _Edits()
        planner.edits.directions[site.ident].append(Tempo("", mark))
        planner.edits.record("N4", site)
        results.append(
            MetronomeContrast(measure, mark, _finish_injection(score, planner))
        )
    return tuple(results)


def inject_mark_contrasts(
    score: AssembledScore, *, seed: str, first_measure: int
) -> tuple[MarkContrast, ...]:
    """Cross one expression with one later fingering, without resampling.

    Choose three consecutive measures (one-based) before rendering. Require
    two plain treble openings and a single, unmarked bass note in the third
    bar. Use the last eligible bass attack. Each site needs a sole voice 1
    on its own staff. Never replace an existing mark or a tied continuation.

    Return no variants for unavailable sites or a nonpositive sampled
    shortfall in either category. Otherwise return nine controls in row
    order: no word, then the same word in the first or second bar; within
    each row, no digit then two distinct digits. These sparse interventions
    are not samples from the bulk density distribution. The caller must
    verify the printed sites, actual breaks and effective supervision.
    """
    base = _checked_input(score)
    if (
        type(first_measure) is not int
        or not 1 <= first_measure <= len(score.blocks) - 2
    ):
        msg = "Expected three consecutive source measures"
        raise ValueError(msg)
    planner = _contrast_planner(base, seed)
    for category in ("N6", "N3"):
        demand = round(_rate(planner.rng, category) * len(score.blocks))
        if demand <= planner.native[category]:
            return ()

    first = next(_contrast_sites(base, first_measure, _TREBLE), None)
    second = next(_contrast_sites(base, first_measure + 1, _TREBLE), None)
    bass = list(_contrast_sites(base, first_measure + 2, _BASS))
    if first is None or second is None or not bass:
        return ()
    site = bass[-1]
    word = planner.rng.choice(_WORDS)
    digits = planner.rng.sample(range(_MIN_FINGERING, _MAX_FINGERING + 1), 2)
    results = []
    for where in (None, first, second):
        for digit in (None, *digits):
            edits = _Edits()
            planner.edits = edits
            if where is not None:
                edits.directions[where.ident].append(Words(word))
                edits.record("N3", where)
            if digit is not None:
                (pitch,) = _note(site).pitches
                edits.pitches[site.ident] = (
                    replace(pitch, fingering=(digit,)),
                )
                edits.record("N6", site)
            results.append(
                MarkContrast(
                    word if where else None,
                    where.frame.measure if where else None,
                    site.frame.measure,
                    site.onset,
                    digit,
                    _finish_injection(score, planner),
                )
            )
    return tuple(results)


def _checked_input(score: AssembledScore) -> Analysis:
    base = analyze(score)
    if base.diagnostics:
        raise TextScoreError(base.diagnostics)
    if markers := review_markers(score):
        raise ReviewRequiredError(markers)
    return base


def inject_annotations(  # noqa: PLR0913
    score: AssembledScore,
    *,
    seed: str,
    enabled_categories: Collection[str] | None = None,
    distinct_chord_fingers: bool = False,
    single_voice_fingers: bool = False,
    outer_voice_fingers: bool = False,
    prefer_staff_order: bool = False,
    separate_staff_fingers: bool = False,
) -> InjectionResult:
    """Fill gaps with optional per-chord and simultaneous-voice safeguards.

    single_voice_fingers reserves a site for one event per displayed staff
    and onset. outer_voice_fingers only changes the engraving side of new
    digits on separated voices. prefer_staff_order biases fully synthetic
    chords with distinct digits toward ascending order on the upper staff
    and descending order on the lower staff. separate_staff_fingers places
    new digits outside the grand staff on a lone attack opposite a note
    onset on the other staff. All preserve native markings.
    """
    base = _checked_input(score)
    enabled = frozenset(
        _CATEGORIES if enabled_categories is None else enabled_categories
    )
    if enabled.difference(_CATEGORIES):
        message = "unknown synthetic injection category"
        raise ValueError(message)
    planner = _Planner(
        base,
        seed=seed,
        fingers=_FingeringPolicy(
            distinct=distinct_chord_fingers,
            single_voice=single_voice_fingers,
            outer_voice=outer_voice_fingers,
            prefer_staff_order=prefer_staff_order,
            separate_staves=separate_staff_fingers,
        ),
    )
    planner.plan(enabled)
    return _finish_injection(score, planner)


def _finish_injection(
    score: AssembledScore, planner: _Planner
) -> InjectionResult:
    injected, labels = _renumber(planner.edits.apply(score))
    if diagnostics := validate_document(injected):
        raise TextScoreError(diagnostics)
    canonical = write_document(injected)
    parsed = parse_document(canonical)
    if not isinstance(parsed, AssembledScore):
        message = "injected Text Score 2 is not an assembled score"
        raise StopConditionError(message)
    musicxml = to_musicxml(parsed)
    if planner.edits.counts:
        musicxml = _with_engraving_hints(
            musicxml, parsed, planner, labels, planner.seed
        )
    totals: Counter[str] = Counter(dict.fromkeys(_CATEGORIES, 0))
    for per_measure in planner.edits.counts.values():
        totals.update(per_measure)
    style = planner.style if planner.native["N5"] or totals["N5"] else None
    return InjectionResult(
        parsed,
        canonical,
        musicxml,
        dict(totals),
        dict(planner.native),
        style,
        {
            measure: {k: v for k, v in counts.items() if v}
            for measure, counts in planner.edits.counts.items()
            if any(counts.values())
        },
    )


_DIRECTION_FACETS: dict[type, str] = {
    DashesStart: "dashes",
    LineStart: "voice_leading_line",
    DynamicText: "dynamic_text",
}


def _unchecked_event(event: LeafEvent, facets: set[str]) -> None:
    if facet := _DIRECTION_FACETS.get(type(event)):
        facets.add(facet)
    if isinstance(event, PedalLine) and event.action is PedalAction.LINE_OPEN:
        facets.add("pedal_discontinue")
    if (
        isinstance(event, Tempo)
        and event.metronome
        and event.metronome.parenthesized
    ):
        facets.add("parenthesized_metronome")
    flags = (
        event.beams
        if isinstance(event, Spacer)
        else (event.flags if isinstance(event, Note | Rest) else ())
    )
    facets.update(facet for flag in flags if (facet := _flag_facet(flag)))
    if isinstance(event, Note):
        if any(pitch.parenthesized for pitch in event.pitches):
            facets.add("parenthesized_notehead")
        if any(
            pitch.accidental and pitch.accidental.parenthesized
            for pitch in event.pitches
        ):
            facets.add("parenthesized_accidental")


def _flag_facet(flag: object) -> str | None:
    if isinstance(flag, ExtendedTrillRelation):
        return "extended_trill"
    if isinstance(flag, SingleTremolo | TremoloRelation):
        return "tremolo"
    if isinstance(flag, Beam) and flag.state in (
        BeamState.HOOK_FORWARD,
        BeamState.HOOK_BACKWARD,
    ):
        return "beam_hook"
    return None


def _has_restated_midscore_clef(root: ET.Element) -> bool:
    seen_staves: set[str] = set()
    for m_idx, measure in enumerate(root.findall("./part/measure"), 1):
        seen_motion = False
        for child in measure:
            if child.tag in {"note", "backup", "forward"}:
                seen_motion = True
            elif child.tag == "attributes":
                for clef in child.findall("clef"):
                    st_num = clef.get("number", "1")
                    if (
                        m_idx == 1
                        and not seen_motion
                        and st_num not in seen_staves
                    ):
                        seen_staves.add(st_num)
                    else:
                        return True
    return False


def has_unchecked_verovio_supplementary_facet(
    score: AssembledScore, musicxml_text: str | bytes
) -> list[str]:
    """List applicable W1 facets not established by the Verovio MEI gate."""
    facets: set[str] = set()
    for placed in build_timeline(score).events():
        _unchecked_event(placed.event, facets)
    try:
        root = ET.fromstring(musicxml_text)  # noqa: S314 - stdlib does not load external entities
    except ET.ParseError as error:
        message = "cannot establish supplementary facets of malformed MusicXML"
        raise StopConditionError(message) from error
    xml_facets = {
        ".//wavy-line": "extended_trill",
        ".//direction-type/dashes": "dashes",
        ".//direction-type/bracket": "voice_leading_line",
        ".//ending": "volta_ending",
        ".//notehead[@parentheses='yes']": "parenthesized_notehead",
        ".//accidental[@parentheses='yes']": "parenthesized_accidental",
        ".//metronome[@parentheses='yes']": "parenthesized_metronome",
        ".//tremolo": "tremolo",
        ".//pedal[@type='discontinue']": "pedal_discontinue",
        ".//beam[.='forward hook']": "beam_hook",
        ".//beam[.='backward hook']": "beam_hook",
    }
    facets.update(
        facet
        for query, facet in xml_facets.items()
        if root.find(query) is not None
    )
    if _has_restated_midscore_clef(root):
        facets.add("restated_clef")
    if any(
        (mark.text or "").strip() not in DynamicMark
        for mark in root.iter("other-dynamics")
    ):
        facets.add("dynamic_text")
    return sorted(facets)
