"""Self-authored W9c roster examples; no source or score data."""

from collections.abc import Mapping
from dataclasses import replace
from hashlib import sha256
from itertools import permutations
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock

import pytest

from sheet_music_omr.training.work_partitions import (
    ScreenedSource,
    SplitComponent,
    WorkBlock,
    WorkLink,
    work_constraints,
)

if TYPE_CHECKING:
    from sheet_music_omr.training.work_partitions import Screen


def _source(name, composer=None, score=None, screen: Screen = "clear"):
    return ScreenedSource(
        name,
        composer or name,
        sha256((score or name).encode()).hexdigest(),
        screen,
    )


def _clear(*names):
    return WorkBlock(tuple(names), frozenset())


def test_unresolved_title_cannot_pick_the_first_numbered_work():
    """Hold the bridge and both endpoints, not an unrelated work."""
    a, b, c, d = (_source(key, "composer") for key in "abcd")
    evidence = (
        WorkLink("a", "b", "uncertain"),
        WorkLink("c", "a", "uncertain"),
        WorkLink("b", "c", "distinct"),
    )
    expected = WorkBlock(
        ("a", "b", "c"), frozenset({"uncertain", "contradiction"})
    )
    for order in permutations((a, b, c, d)):
        for links in permutations(evidence):
            plan = work_constraints(order, links, previous=None)
            assert plan.components == (
                SplitComponent((expected, _clear("d")), frozenset()),
            )
            assert plan.freeze({"d": "fit"}).held == frozenset("abc")
            with pytest.raises(ValueError, match="quarantined"):
                plan.freeze({"a": "fit", "d": "fit"})


def test_duplicate_edition_and_common_composer_are_different_constraints():
    """A credit change connects two composers without merging their works."""
    rows = [
        _source("a", "opal"),
        _source("b", "opal"),
        _source("c", "opal"),
        _source("d", "jade", score="c"),
        _source("e", "jade"),
    ]
    plan = work_constraints(
        rows, [WorkLink("b", "c", "distinct")], previous=None
    )
    (group,) = plan.components
    assert group.active == (("a",), ("b",), ("c", "d"), ("e",))
    assert not plan.freeze(dict.fromkeys("abcde", "evaluation")).held
    with pytest.raises(ValueError, match="crosses"):
        plan.freeze(
            {
                "a": "evaluation",
                "b": "evaluation",
                "c": "evaluation",
                "d": "evaluation",
                "e": "monitor",
            }
        )


def test_a_transitive_identity_conflict_has_no_winning_endpoint():
    """A negative link can invalidate an entire chain of positive links."""
    rows = [_source(name) for name in "abcd"]
    links = [
        WorkLink("a", "b", "same"),
        WorkLink("b", "c", "same"),
        WorkLink("d", "c", "same"),
    ]
    clear = work_constraints(rows, links, previous=None)
    assert clear.components[0].active == (("a", "b", "c", "d"),)
    invalid = work_constraints(
        rows, [*links, WorkLink("a", "d", "distinct")], previous=None
    )
    assert invalid.components[0].blocks == (
        WorkBlock(tuple("abcd"), frozenset({"contradiction"})),
    )
    assert invalid.freeze({}).held == frozenset("abcd")


@pytest.mark.parametrize("reason", ["uncertain", "development"])
def test_whole_work_hold_is_sticky_but_does_not_erase_prior_role(reason):
    """A fitting source later held cannot introduce an evaluation sibling."""
    a, b = _source("a"), _source("b", composer="a")
    first = work_constraints([a], [], previous=None).freeze({"a": "fit"})
    duplicate = _source("c", score="a", screen=reason)
    second = work_constraints([duplicate, a], [], previous=first)
    assert second.components[0].blocks == (
        WorkBlock(("a", "c"), frozenset({reason})),
    )
    history = second.freeze({})
    assert history.assignments == (("a", "fit"),)
    third = work_constraints(
        [a, b, replace(duplicate, screen="clear")], [], previous=history
    )
    (group,) = third.components
    assert group.active == (("b",),)
    assert group.prior_roles == frozenset({"fit"})
    with pytest.raises(ValueError, match="crosses"):
        third.freeze({"b": "evaluation"})
    final = third.freeze({"b": "fit"})
    assert final.held == frozenset("ac")
    assert final.assignments == (("a", "fit"), ("b", "fit"))


@pytest.mark.parametrize(
    ("left", "right"), tuple(permutations(("fit", "monitor", "evaluation"), 2))
)
def test_new_work_bridge_quarantines_both_previous_partitions(left, right):
    """Keep exposure history even if the whole component becomes unusable."""
    a, b, c = _source("a"), _source("b", "a", "c"), _source("c")
    original = {"a": left, "c": right}
    old = work_constraints([a, c], [], previous=None).freeze(original)
    original.clear()
    merged = work_constraints([b, c, a], [], previous=old)
    (component,) = merged.components
    assert component.active == ()
    assert component.prior_roles == frozenset({left, right})
    assert all(b.holds == {"role_conflict"} for b in component.blocks)
    with pytest.raises(ValueError, match="quarantined"):
        merged.freeze(dict(old.assignments))
    blocked = merged.freeze({})
    assert blocked.held == frozenset("abc")
    assert blocked.assignments == old.assignments
    future = work_constraints(
        [a, b, c, _source("d", "a"), _source("e")], [], previous=blocked
    )
    assert future.freeze({"e": "monitor"}).held == frozenset("abcd")


def test_extension_cannot_drop_a_link_or_rebind_an_earlier_source():
    """A changed credit, score, endpoint or prior screen record needs review."""
    a, b = _source("a"), _source("b")
    link = WorkLink("a", "b", "same")
    first = work_constraints([a, b], [link], previous=None)
    old = first.freeze({"a": "monitor", "b": "monitor"})
    with pytest.raises(ValueError, match="history"):
        work_constraints([a, b], [], previous=old)
    for changed in [_source("a", "new"), _source("a", score="new")]:
        with pytest.raises(ValueError, match="rebound"):
            work_constraints([changed, b], [link], previous=old)
    with pytest.raises(ValueError, match="endpoint"):
        work_constraints([a], [link], previous=old)
    reverse = WorkLink("b", "a", "same")
    new = work_constraints([b, a], [reverse], previous=old)
    assert new.freeze(dict(old.assignments)) == old


@pytest.mark.parametrize(
    "roles", [("fit", "evaluation"), ("evaluation", "fit"), ("fit", "fit")]
)
def test_multivalued_proposal_cannot_silently_choose_one_row(roles):
    """A mapping adapter may expose two entries but return a single value."""
    proposed = MagicMock(spec=Mapping)
    proposed.items.return_value = [("a", role) for role in roles]
    proposed.keys.return_value = ["a"]
    proposed.__getitem__.return_value = roles[0]
    assert dict(proposed) == {"a": roles[0]}
    plan = work_constraints([_source("a")], [], previous=None)
    with pytest.raises(ValueError, match="Repeated source"):
        plan.freeze(proposed)


def test_invalid_input_cannot_supply_partition_support():
    """Refuse bad IDs, missing decisions and roster changes."""
    a = _source("a")
    with pytest.raises(ValueError, match="Repeated"):
        work_constraints([a, a], [], previous=None)
    with pytest.raises(ValueError, match="Missing"):
        work_constraints([], [], previous=None)
    with pytest.raises(ValueError, match="link"):
        WorkLink("a", "a", "same")
    bad_fields: list[dict[str, Any]] = [
        {"source_id": ""},
        {"composer_id": " "},
        {"score_sha256": "short"},
        {"screen": "unchecked"},
    ]
    for change in bad_fields:
        with pytest.raises(ValueError, match="screened"):
            replace(a, **change)
    plan = work_constraints([a], [], previous=None)
    duplicate_rows: Any = [("a", "fit"), ("a", "evaluation")]
    with pytest.raises(TypeError, match="unique"):
        plan.freeze(duplicate_rows)
    invalid: list[dict[str, Any]] = [
        {},
        {"a": "validation"},
        {"a": "fit", "b": "fit"},
    ]
    for proposal in invalid:
        with pytest.raises(ValueError, match=r"assignment|Unexpected"):
            plan.freeze(proposal)
    history = plan.freeze({"a": "fit"})
    with pytest.raises(ValueError, match="history"):
        work_constraints([a], [], previous=replace(history, assignments=()))
    with pytest.raises(ValueError, match="omitted"):
        work_constraints([_source("b")], [], previous=history)
