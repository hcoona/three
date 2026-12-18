"""Post-Reveal accounting for two frozen W9 second-reader rankings.

Flags spend draft addresses. Catches are sets of reference measures, never
flag counts. No gold-informed choice of draft addresses leaves this observer.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sheet_music_omr.evaluation.stats import LAYER1_CATEGORIES

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sheet_music_omr.evaluation.scorer import PredictionScore
    from sheet_music_omr.evaluation.stats import PieceMeasureTable

type Address = tuple[str, int]
type _Triggers = dict[Address, tuple[Address, ...]]
_BUDGETS = {"at_10pct": 10, "at_20pct": 5}
_FOLDS = range(4)
_ACTIVE = frozenset(LAYER1_CATEGORIES)


@dataclass(frozen=True, slots=True)
class RevealedDraft:
    """One independent draft count, D-to-G score and masked W2 draft table."""

    draft_count: int
    score: PredictionScore
    table: PieceMeasureTable


@dataclass(frozen=True, slots=True)
class ReviewChange:
    """Partition of unmasked L1 error measures, keyed by piece and G ordinal."""

    draft_measures: int
    supported_measures: int
    flags: int
    attainable: int
    retained: frozenset[Address]
    gained: frozenset[Address]
    displaced: frozenset[Address]
    missed_by_both: frozenset[Address]

    @property
    def baseline_caught(self) -> int:
        """Count distinct catches before the change."""
        return len(self.retained) + len(self.displaced)

    @property
    def candidate_caught(self) -> int:
        """Count distinct catches after the change."""
        return len(self.retained) + len(self.gained)

    @property
    def targets(self) -> int:
        """Count all eligible wrong measures in the fixed draft."""
        return (
            self.baseline_caught + len(self.gained) + len(self.missed_by_both)
        )

    @property
    def attainable_recall(self) -> float | None:
        """Return the budget ceiling, unavailable without draft errors."""
        return self.attainable / self.targets if self.targets else None


@dataclass(frozen=True, slots=True)
class BudgetComparison:
    """Changes in fold order; no unused budget transfers between folds."""

    by_fold: tuple[ReviewChange, ...]

    @property
    def overall(self) -> ReviewChange:
        """Sum counts on disjoint pieces before computing recall."""
        return ReviewChange(
            draft_measures=sum(f.draft_measures for f in self.by_fold),
            supported_measures=sum(f.supported_measures for f in self.by_fold),
            flags=sum(f.flags for f in self.by_fold),
            attainable=sum(f.attainable for f in self.by_fold),
            retained=frozenset().union(*(f.retained for f in self.by_fold)),
            gained=frozenset().union(*(f.gained for f in self.by_fold)),
            displaced=frozenset().union(*(f.displaced for f in self.by_fold)),
            missed_by_both=frozenset().union(
                *(f.missed_by_both for f in self.by_fold)
            ),
        )


def _check_alignment(score: PredictionScore) -> None:
    """Check the scorer's one-based triggers against its zero-based path."""
    d = g = 0
    last_d = last_g = 1  # W2 leading-gap fallback on either side
    extras: dict[int, list[int]] = defaultdict(list)
    for i, j in score.alignment:
        if (
            (i is None and j is None)
            or (i is not None and i != d)
            or (j is not None and j != g)
            or (j is not None and g >= len(score.measures))
        ):
            msg = "Invalid draft alignment path"
            raise ValueError(msg)
        d += i is not None
        if j is None:
            extras[last_g].append(d)
            continue
        row = score.measures[g]
        g += 1
        if i is not None:
            last_d, last_g = d, g
        if (
            row.measure_ordinal != g
            or row.aligned_cand_ordinal != (None if i is None else d)
            or row.insbar_anchor_cand_ordinal != (last_d if i is None else None)
        ):
            msg = "Draft match or omission anchor disagrees with alignment"
            raise ValueError(msg)
    if (
        d != score.cand_measure_count
        or g != score.ref_measure_count
        or any(
            m.delbar_cand_ordinals != tuple(extras[m.measure_ordinal])
            for m in score.measures
        )
    ):
        msg = "Incomplete draft alignment or inconsistent extra-bar triggers"
        raise ValueError(msg)


def _targets(gid: str, draft: RevealedDraft) -> tuple[int, _Triggers]:
    score, table = draft.score, draft.table
    if (
        table.gold_id != gid
        or not score.parse_valid
        or type(draft.draft_count) is not int
        or draft.draft_count <= 0
        or score.cand_measure_count != draft.draft_count
        or not score.ref_measure_count == table.measure_count > 0
        or len(score.measures) != table.measure_count
        or len(table.masked_categories) != table.measure_count
        or table.layer1_errors
        != tuple(frozenset(m.layer1_counts) for m in score.measures)
    ):
        msg = "Expected a valid draft score and its matching masked table"
        raise ValueError(msg)
    _check_alignment(score)
    supported = 0
    triggers: _Triggers = {}
    for row, mask in zip(score.measures, table.masked_categories, strict=True):
        active = _ACTIVE - mask
        supported += bool(active)
        if active.isdisjoint(row.layer1_counts):
            continue
        primary = row.aligned_cand_ordinal or row.insbar_anchor_cand_ordinal
        if primary is None:
            msg = "Missing draft trigger"
            raise ValueError(msg)
        triggers[gid, row.measure_ordinal] = (
            (gid, primary),
            *((gid, d) for d in row.delbar_cand_ordinals),
        )
    return supported, triggers


def _ceiling(triggers: _Triggers, slots: int) -> int:
    # Each primary covers its entire group. An extra may cover only part of
    # that group, but never two groups. Hence the k largest groups are exact.
    owners: dict[Address, Address] = {}
    sizes: Counter[Address] = Counter()
    for options in triggers.values():
        primary = options[0]
        sizes[primary] += 1
        for address in options:
            if owners.setdefault(address, primary) != primary:
                msg = "A draft trigger spans multiple primary groups"
                raise ValueError(msg)
    return sum(sorted(sizes.values(), reverse=True)[:slots])


def _caught(
    group: _Triggers, flags: AbstractSet[Address]
) -> frozenset[Address]:
    return frozenset(
        g for g, choices in group.items() if not flags.isdisjoint(choices)
    )


def _check_flags(
    flags: Mapping[str, AbstractSet[Address]],
    folds: Mapping[str, int],
    drafts: Mapping[str, RevealedDraft],
    counts: Counter[int],
) -> None:
    for name, divisor in _BUDGETS.items():
        if name not in flags:
            msg = "Both frozen flag sets are required"
            raise ValueError(msg)
        selected = flags[name]
        if not isinstance(selected, AbstractSet):
            msg = "Expected a set of unique draft flags"
            raise TypeError(msg)
        spent: Counter[int] = Counter()
        for gid, ordinal in selected:
            if (
                gid not in drafts
                or type(ordinal) is not int
                or not 1 <= ordinal <= drafts[gid].draft_count
            ):
                msg = "Flag outside the fixed draft"
                raise ValueError(msg)
            spent[folds[gid]] += 1
        if any(spent[f] != counts[f] // divisor for f in _FOLDS):
            msg = "Incorrect per-fold draft flag budget"
            raise ValueError(msg)
    if not flags["at_10pct"] <= flags["at_20pct"]:
        msg = "Flags must be prefixes of the same blind ranking"
        raise ValueError(msg)


def compare_review_flags(
    *,
    fold_by_piece: Mapping[str, int],
    drafts: Mapping[str, RevealedDraft],
    baseline: Mapping[str, AbstractSet[Address]],
    candidate: Mapping[str, AbstractSet[Address]],
) -> dict[str, BudgetComparison]:
    """Compare two blind freezes after Reveal on one L1 scope at a time.

    The caller authenticates the four-fold roster, draft, masks and freezes.
    Pass the original draft table for the requested scope, not a reader table.
    Returns private reference addresses, not a publishable report.

    Raises:
        ValueError: On inconsistent coverage, attribution or flag budgets.
        TypeError: When the caller did not supply sets of flags.
    """
    if (
        drafts.keys() != fold_by_piece.keys()
        or set(fold_by_piece.values()) != set(_FOLDS)
        or any(type(f) is not int for f in fold_by_piece.values())
    ):
        msg = "Expected the complete four-fold draft roster"
        raise ValueError(msg)
    counts: Counter[int] = Counter()
    support: Counter[int] = Counter()
    targets: list[_Triggers] = [{} for _ in _FOLDS]
    for gid, fold in fold_by_piece.items():
        draft = drafts[gid]
        eligible, triggers = _targets(gid, draft)
        counts[fold] += draft.draft_count
        support[fold] += eligible
        targets[fold].update(triggers)
    for flags in (baseline, candidate):
        _check_flags(flags, fold_by_piece, drafts, counts)

    results: dict[str, BudgetComparison] = {}
    for name, divisor in _BUDGETS.items():
        changes = []
        for f, group in enumerate(targets):
            slots = counts[f] // divisor
            before = _caught(group, baseline[name])
            after = _caught(group, candidate[name])
            changes.append(
                ReviewChange(
                    draft_measures=counts[f],
                    supported_measures=support[f],
                    flags=slots,
                    attainable=_ceiling(group, slots),
                    retained=before & after,
                    gained=after - before,
                    displaced=before - after,
                    missed_by_both=frozenset(group) - (before | after),
                )
            )
        results[name] = BudgetComparison(tuple(changes))
    return results
