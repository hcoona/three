"""Check fresh W9c work and partition constraints before making variants.

The caller authenticates the complete screened roster, identity and similarity
links, previous snapshot and frozen assignment recipe. This module neither
resolves titles nor admits a source. Keep all identifiers and results private.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from collections.abc import Iterable


type Role = Literal["fit", "monitor", "evaluation"]
type Screen = Literal["clear", "uncertain", "development"]
type Relation = Literal["same", "uncertain", "distinct"]
type Hold = Literal[
    "uncertain", "development", "contradiction", "previous", "role_conflict"
]
type _Group = tuple[str, ...]
type _Edge = tuple[str, str]
_ROLES = ("fit", "monitor", "evaluation")


@dataclass(frozen=True, slots=True, repr=False)
class ScreenedSource:
    """One source before annotation, with a resolved composer and score pin."""

    source_id: str
    composer_id: str
    score_sha256: str
    screen: Screen

    def __post_init__(self) -> None:
        """Refuse incomplete keys or a missing screening decision."""
        if (
            any(
                not isinstance(s, str) or not s or s.strip() != s
                for s in (self.source_id, self.composer_id)
            )
            or not re.fullmatch("[0-9a-f]{64}", self.score_sha256)
            or self.screen not in ("clear", "uncertain", "development")
        ):
            msg = "Invalid screened source"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True, order=True, repr=False)
class WorkLink:
    """A symmetric decision supplied by the separate work-identity screen."""

    left: str
    right: str
    relation: Relation

    def __post_init__(self) -> None:
        """Canonicalize direction without resolving competing evidence."""
        if self.left == self.right or self.relation not in (
            "same",
            "uncertain",
            "distinct",
        ):
            msg = "Invalid work link"
            raise ValueError(msg)
        if self.right < self.left:
            left, right = self.right, self.left
            object.__setattr__(self, "left", left)
            object.__setattr__(self, "right", right)


@dataclass(frozen=True, slots=True, repr=False)
class WorkBlock:
    """Count a clear block once. A held block has no resolved work count."""

    sources: _Group
    holds: frozenset[Hold]


@dataclass(frozen=True, slots=True, repr=False)
class SplitComponent:
    """Works constrained to one role, not necessarily one composition."""

    blocks: tuple[WorkBlock, ...]
    prior_roles: frozenset[Role]

    @property
    def active(self) -> tuple[_Group, ...]:
        """Return candidate work groups, excluding every held source."""
        return tuple(block.sources for block in self.blocks if not block.holds)


@dataclass(frozen=True, slots=True, repr=False)
class WorkHistory:
    """Snapshot returned by freeze; assignments survive subsequent holds."""

    sources: tuple[ScreenedSource, ...]
    links: frozenset[WorkLink]
    assignments: tuple[tuple[str, Role], ...]
    held: frozenset[str]


@dataclass(frozen=True, slots=True, repr=False)
class WorkConstraints:
    """Canonical private roster with work-level holds and split constraints."""

    components: tuple[SplitComponent, ...]
    _sources: tuple[ScreenedSource, ...]
    _links: frozenset[WorkLink]
    _prior: tuple[tuple[str, Role], ...]

    def freeze(self, proposed: Mapping[str, Role]) -> WorkHistory:
        """Check a preassigned source-to-role map, not its sampling policy."""
        roles = _unique_roles(proposed)
        held: set[str] = set()
        for component in self.components:
            chosen = set(component.prior_roles)
            for block in component.blocks:
                if block.holds:
                    held.update(block.sources)
                    continue
                for key in block.sources:
                    if roles.get(key) not in _ROLES:
                        msg = "Missing or invalid partition assignment"
                        raise ValueError(msg)
                    chosen.add(roles[key])
            if component.active and len(chosen) != 1:
                msg = "Work component crosses partitions"
                raise ValueError(msg)
        if roles.keys() != {s.source_id for s in self._sources} - held:
            msg = "Unexpected or quarantined source in proposal"
            raise ValueError(msg)
        return WorkHistory(
            self._sources,
            self._links,
            tuple(sorted((dict(self._prior) | roles).items())),
            frozenset(held),
        )


def _unique_roles(proposed: Mapping[str, Role]) -> dict[str, Role]:
    if not isinstance(proposed, Mapping):
        msg = "Expected unique source-to-role mapping"
        raise TypeError(msg)
    roles: dict[str, Role] = {}
    for source, role in proposed.items():
        if source in roles:
            msg = "Repeated source in partition proposal"
            raise ValueError(msg)
        roles[source] = role
    return roles


def _equal_keys(values: Iterable[_Edge]) -> Iterable[_Edge]:
    # One representative per key is sufficient, even for a large composer.
    first: dict[str, str] = {}
    for source, value in values:
        peer = first.setdefault(value, source)
        if source != peer:
            yield source, peer


def _groups(keys: Iterable[str], edges: Iterable[_Edge]) -> tuple[_Group, ...]:
    adjacent = {key: set[str]() for key in keys}
    for left, right in edges:
        adjacent[left].add(right)
        adjacent[right].add(left)
    result = []
    seen: set[str] = set()
    for start in sorted(adjacent):
        if start in seen:
            continue
        pending = [start]
        group = []
        seen.add(start)
        while pending:
            key = pending.pop()
            group.append(key)
            for peer in adjacent[key]:
                if peer not in seen:
                    pending.append(peer)
                    seen.add(peer)
        result.append(tuple(sorted(group)))
    return tuple(result)


def _check_history(
    previous: WorkHistory,
    sources: Mapping[str, ScreenedSource],
    links: frozenset[WorkLink],
) -> None:
    old = {s.source_id for s in previous.sources}
    roles = dict(previous.assignments)
    if (
        len(old) != len(previous.sources)
        or len(roles) != len(previous.assignments)
        or any(role not in _ROLES for role in roles.values())
        or old != roles.keys() | previous.held
        or not previous.links <= links
    ):
        msg = "Incomplete partition history"
        raise ValueError(msg)
    for source in previous.sources:
        current = sources.get(source.source_id)
        if (
            current is None
            or current.composer_id != source.composer_id
            or current.score_sha256 != source.score_sha256
        ):
            msg = "Previous source omitted or rebound"
            raise ValueError(msg)


def _work_blocks(
    sources: Mapping[str, ScreenedSource],
    links: frozenset[WorkLink],
    held: frozenset[str],
) -> tuple[WorkBlock, ...]:
    edges = list(_equal_keys((k, s.score_sha256) for k, s in sources.items()))
    edges.extend(
        (link.left, link.right) for link in links if link.relation != "distinct"
    )
    groups = _groups(sources, edges)
    root = {k: group[0] for group in groups for k in group}
    reasons: dict[str, set[Hold]] = defaultdict(set)
    for key, source in sources.items():
        if key in held:
            reasons[root[key]].add("previous")
        if source.screen != "clear":
            reasons[root[key]].add(source.screen)
    for link in links:
        block = root[link.left]
        if link.relation == "uncertain":
            reasons[block].add("uncertain")
        elif link.relation == "distinct" and block == root[link.right]:
            reasons[block].add("contradiction")
    return tuple(WorkBlock(g, frozenset(reasons[g[0]])) for g in groups)


def work_constraints(
    sources: Iterable[ScreenedSource],
    links: Iterable[WorkLink],
    *,
    previous: WorkHistory | None,
) -> WorkConstraints:
    """Group the entire rescreened population; use None only for fresh intake.

    Supply all old and new links. A missing pair means no known relation,
    not evidence that two works are distinct. A caller must separately bind
    provenance, prior exposure, coverage and the assignment rule and seed.
    """
    rows: dict[str, ScreenedSource] = {}
    for row in sources:
        if row.source_id in rows:
            msg = "Repeated source ID"
            raise ValueError(msg)
        rows[row.source_id] = row
    evidence = frozenset(links)
    if not rows or any(
        link.left not in rows or link.right not in rows for link in evidence
    ):
        msg = "Missing source or link endpoint"
        raise ValueError(msg)
    history = (
        WorkHistory((), frozenset(), (), frozenset())
        if previous is None
        else previous
    )
    _check_history(history, rows, evidence)
    prior = dict(history.assignments)
    works = _work_blocks(rows, evidence, history.held)
    by_id = {block.sources[0]: block for block in works}
    composers = _equal_keys(
        (block.sources[0], rows[key].composer_id)
        for block in works
        for key in block.sources
    )
    components = []
    for group in _groups(by_id, composers):
        blocks = tuple(by_id[key] for key in group)
        roles: frozenset[Role] = frozenset(
            prior[k] for block in blocks for k in block.sources if k in prior
        )
        if len(roles) > 1:
            conflict: frozenset[Hold] = frozenset({"role_conflict"})
            blocks = tuple(
                WorkBlock(b.sources, b.holds | conflict) for b in blocks
            )
        components.append(SplitComponent(blocks, roles))
    return WorkConstraints(
        tuple(components),
        tuple(rows[k] for k in sorted(rows)),
        evidence,
        history.assignments,
    )
