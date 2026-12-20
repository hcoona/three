"""Seeded placement of new fingerings in a fixed musical context."""

from __future__ import annotations

import hashlib
import random
from collections import Counter
from dataclasses import dataclass
from itertools import chain, pairwise
from typing import TYPE_CHECKING, cast

from sheet_music_omr.measures import chord_key
from sheet_music_omr.model import Arpeggiate, ArpeggioRelation, Note

if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Literal

    from sheet_music_omr.timeline import Placed

type Pattern = Literal["runs", "scattered", "landings"]
type Site = tuple[int, int, int]

_DIGITS = range(1, 6)
_FOURTH = 3  # Diatonic steps, not semitones.
_THIRD = 2


@dataclass(frozen=True, slots=True)
class Addition:
    """Digits from the outermost head inward, not a hand assignment."""

    note: Placed
    digits: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Selection:
    """A common background and one independently variable single note."""

    background: tuple[Addition, ...]
    focus: Addition | None
    replacement: Addition | None
    moved: Addition | None


def _available(
    events: Sequence[Placed], blocked: set[Site], staff: int | None
) -> list[Placed]:
    # Count competing attacks before filtering grace, native and crossed notes.
    attacks = Counter(
        (p.displayed_staff, p.time) for p in events if isinstance(p.event, Note)
    )
    available = []
    for p in events:
        note = p.event
        if (
            not isinstance(note, Note)
            or p.is_grace
            or p.ident in blocked
            or p.displayed_staff != p.staff
            or (staff is not None and p.staff != staff)
            or attacks[p.staff, p.time] != 1
            or len(note.pitches) > len(_DIGITS)
            or any(t.fingering or t.has_tie_marks for t in note.pitches)
            or any(
                isinstance(f, Arpeggiate | ArpeggioRelation) for f in note.flags
            )
        ):
            continue
        # Do not infer membership by height when heads can be staggered.
        heights = (chord_key(t)[0] for t in note.pitches)
        if all(b - a >= _THIRD for a, b in pairwise(heights)):
            available.append(p)
    return available


def _connected(left: Placed, right: Placed) -> bool:
    return left.same_line(right) and left.end_time == right.time


def _single(note: Placed) -> bool:
    return isinstance(note.event, Note) and len(note.event.pitches) == 1


def _landing(left: Placed, right: Placed) -> bool:
    if not (_connected(left, right) and _single(left) and _single(right)):
        return False
    start = chord_key(cast("Note", left.event).pitches[0])[0]
    end = chord_key(cast("Note", right.event).pitches[0])[0]
    return abs(end - start) >= _FOURTH


def _proposal(note: Placed, rng: random.Random) -> Addition:
    depth = rng.randint(1, len(cast("Note", note.event).pitches))
    return Addition(note, tuple(rng.sample(_DIGITS, depth)))


def _order(
    choices: list[Addition], pattern: Pattern, rng: random.Random
) -> list[Addition]:
    if pattern != "runs":
        rng.shuffle(choices)
        return choices
    # Keep short runs intact rather than toggling an entire measure. A break
    # in the timeline, including a reserved blank, ends the current run.
    runs: list[list[Addition]] = []
    remaining = 0
    for item in choices:
        if not remaining or not _connected(runs[-1][-1].note, item.note):
            runs.append([])
            remaining = rng.randint(2, 4)
        runs[-1].append(item)
        remaining -= 1
    rng.shuffle(runs)
    return list(chain.from_iterable(runs))


def select_fingerings(  # noqa: PLR0913
    events: Sequence[Placed],
    *,
    blocked: set[Site],
    seed: str,
    limit: int,
    pattern: Pattern,
    staff: int | None,
) -> Selection:
    """Draw sites and values once, independently of other annotations."""
    if pattern not in ("runs", "scattered", "landings"):
        msg = "Unknown fingering pattern"
        raise ValueError(msg)
    if staff is not None and (type(staff) is not int or staff not in (1, 2)):
        msg = "Expected staff 1, 2 or None"
        raise ValueError(msg)
    if limit <= 0:
        return Selection((), None, None, None)

    notes = _available(events, blocked, staff)
    if pattern == "landings":
        notes = [b for a, b in pairwise(notes) if _landing(a, b)]
    key = hashlib.sha256(f"local-fingers-v1:{seed}".encode()).digest()
    rng = random.Random(key)  # noqa: S311 - reproducible sampling
    neighbors = [
        (a, b)
        for a, b in pairwise(notes)
        if _single(a) and _single(b) and _connected(a, b)
    ]
    focus = moved = None
    if neighbors:
        # Reserve one marked/unmarked pair, even under a saturated budget.
        source, destination = rng.sample(rng.choice(neighbors), 2)
        digit = rng.choice(_DIGITS)
        focus = Addition(source, (digit,))
        moved = Addition(destination, (digit,))
        notes = [p for p in notes if p is not source and p is not destination]
        limit -= 1

    # Choosing chord depth and digit values before shuffling keeps both
    # capacity and per-site proposals fixed between runs and scattering.
    choices = [_proposal(note, rng) for note in notes]

    background = []
    for item in _order(choices, pattern, rng):
        if not limit:
            break
        digits = item.digits[:limit]
        limit -= len(digits)
        if focus is None and _single(item.note):
            focus = item
        else:
            background.append(Addition(item.note, digits))

    replacement = None
    if focus is not None:
        alternatives = [n for n in _DIGITS if n not in focus.digits]
        # The same focus gets the same substitution in either ordering.
        alternate = random.Random(key + b":replace")  # noqa: S311
        replacement = Addition(focus.note, (alternate.choice(alternatives),))
    return Selection(tuple(background), focus, replacement, moved)
