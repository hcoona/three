"""Recover explicit tie identities at one musical boundary.

The forward writer allocates numbers over document order, not musical
time. Two voices can therefore reuse a number for simultaneous ties.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable


type TieMark[T] = tuple[T, str, str | None]
"""Member, role and explicit MusicXML number, in document order."""


def numbered_pairs[T](marks: Iterable[TieMark[T]]) -> list[tuple[T, T]] | None:
    """Resolve an entire group of equal-pitch endpoints at the same time.

    Within one part, restricting a well-formed sequence to this group
    removes whole pairs. Supply a stop before a start on the same head.
    A stop can precede its start in another voice. Never omit an unnumbered
    endpoint and then assume the remaining numbers establish the pairing.
    The caller must still check staff and event compatibility.
    """
    pending: dict[str, tuple[T, str]] = {}
    pairs = []
    for member, role, number in marks:
        if not number:
            return None
        prior = pending.pop(number, None)
        if prior is None:
            pending[number] = member, role
        else:
            other, first = prior
            if first == role:
                return None
            pairs.append(
                (other, member) if first == "start" else (member, other)
            )
    return None if pending else pairs
