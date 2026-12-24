"""Check whether identical ordered grayscale inputs need different answers.

Use after freezing a small, fully labeled panel. This observer does not see
a page, prompt, draft, case identity or state as a cue. It returns aggregate
counts, never a choice to feed back to a reader.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


@dataclass(frozen=True, slots=True, repr=False)
class GrayCrop:
    """One 8-bit grayscale plane in row-major order, without padding."""

    width: int
    height: int
    pixels: bytes

    def __post_init__(self) -> None:
        """Require an immutable byte for every pixel."""
        if (
            type(self.width) is not int
            or type(self.height) is not int
            or min(self.width, self.height) < 1
            or type(self.pixels) is not bytes
            or len(self.pixels) != self.width * self.height
        ):
            msg = "Invalid grayscale crop dimensions or pixel bytes"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class CropAnswerLimits:
    """Exact agreement counts, not recognition scores or work counts.

    Empty observations are included in the input and conflict counts.
    Both maxima use all cases as the denominator.
    """

    cases: int
    empty_cases: int
    distinct_inputs: int
    conflicting_inputs: int
    cases_in_conflict: int
    maximum_exact: int
    maximum_abstaining_on_empty: int


def crop_answer_limits(
    answers: Mapping[str, str],
    observations: Iterable[tuple[str, tuple[GrayCrop, ...]]],
) -> CropAnswerLimits:
    """Bound one deterministic, stateless answer per distinct crop sequence.

    Supply one exact answer string per planned case and one observation
    per case. Use () when no crops returned, never for a missing record.
    The caller binds the roster, pixels and meaning of answer equality.
    More context can change this bound; distinct inputs do not establish
    legibility. Case keys join the two inputs but cannot distinguish them.
    """
    remaining: dict[str, str] = {}
    for key, label in answers.items():
        if (
            type(key) is not str
            or not key.strip()
            or key in remaining
            or type(label) is not str
            or not label.strip()
        ):
            msg = "Expected unique cases with nonempty answers"
            raise ValueError(msg)
        remaining[key] = label
    cases = len(remaining)
    groups: dict[tuple[GrayCrop, ...], Counter[str]] = defaultdict(Counter)
    for key, crops in observations:
        if type(key) is not str or key not in remaining:
            msg = "Unexpected or repeated observation"
            raise ValueError(msg)
        if type(crops) is not tuple or any(
            type(c) is not GrayCrop for c in crops
        ):
            msg = "Expected an ordered tuple of grayscale crops"
            raise ValueError(msg)
        groups[crops][remaining.pop(key)] += 1
    if remaining or not cases:
        msg = "Empty panel or missing observations"
        raise ValueError(msg)

    # Each input class can choose one answer, so take its largest
    # multiplicity. The sum is attainable by a hindsight lookup table.
    best = sum(max(counts.values()) for counts in groups.values())
    empty = groups.get((), Counter())
    conflicts = [c.total() for c in groups.values() if len(c) > 1]
    return CropAnswerLimits(
        cases=cases,
        empty_cases=empty.total(),
        distinct_inputs=len(groups),
        conflicting_inputs=len(conflicts),
        cases_in_conflict=sum(conflicts),
        maximum_exact=best,
        maximum_abstaining_on_empty=best - max(empty.values(), default=0),
    )
