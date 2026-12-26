"""Invented one-step vocabulary scores, not model observations."""

from itertools import product

import numpy as np
import pytest

from sheet_music_omr.training.visual_contrast import visual_contrast_scores


def test_a_print_dependent_choice_can_overtake_the_prior():
    """Promote a plausible alternative, not a distant outlier."""
    page = np.array([5, 4, 3, 2, -np.inf], dtype=np.float32)
    white = np.array([5, 0, 3, -100, -np.inf], dtype=np.float32)
    scores = visual_contrast_scores(page, white)
    np.testing.assert_array_equal(scores, [5, 6, 3, -np.inf, -np.inf])
    assert scores.dtype == np.float32
    assert scores.argmax() == 1
    assert not np.shares_memory(scores, page)
    assert not np.shares_memory(scores, white)


def test_equal_evidence_preserves_the_first_best_legal_choice():
    """Identical controls do not break ties or revive masked entries."""
    page = np.array([-np.inf, 7, 7, 5, 4], dtype=np.float32)
    scores = visual_contrast_scores(page, page)
    assert scores.argmax() == 1
    np.testing.assert_array_equal(scores, [-np.inf, 7, 7, 5, -np.inf])


def test_binary_decisions_match_the_integer_margin_law():
    """Check the two-token law independently of floating-point scoring."""
    max_gap = 2
    # If both are plausible, token 1 wins iff three times the observed
    # margin exceeds the white-page margin. Equality must favor token 0.
    for a, b, c, d in product((-6, -2, -1, 0, 1, 2, 6), repeat=4):
        margin = b - a
        expected = margin > 0 if abs(margin) > max_gap else 3 * margin > d - c
        scores = visual_contrast_scores(
            np.array([a, b], dtype=np.float32),
            np.array([c, d], dtype=np.float32),
        )
        assert int(scores.argmax()) == int(expected), (a, b, c, d)


@pytest.mark.parametrize(
    ("page", "white"),
    [
        ([], []),
        ([1], [1, 2]),
        ([[1]], [[1]]),
        ([-np.inf], [-np.inf]),
        ([-np.inf, 0], [0, 0]),
        ([0, 1], [0, -np.inf]),
        ([1, np.nan], [1, 0]),
        ([0, 1], [np.inf, 0]),
    ],
)
def test_inconsistent_or_unusable_inputs_are_not_choices(page, white):
    """Neither a broken mask nor malformed inputs yield a fallback."""
    with pytest.raises(ValueError, match="expected"):
        visual_contrast_scores(
            np.array(page, dtype=np.float32),
            np.array(white, dtype=np.float32),
        )


@pytest.mark.parametrize(
    ("best", "challenger", "eligible"),
    [
        (-8.000001, -10, True),
        (-8, -10, True),
        (-7.999999523162842, -10, False),
        (-2.0000007, -4.000001, False),
        (1e-32, -2, False),
    ],
)
def test_the_two_unit_window_does_not_round_outward(best, challenger, eligible):
    """White-page evidence cannot rescue a token outside the exact gap."""
    page = np.array([best, challenger], dtype=np.float32)
    white = np.array([best, -20], dtype=np.float32)
    scores = visual_contrast_scores(page, white)
    assert bool(np.isfinite(scores[1])) is eligible
    assert scores.argmax() == int(eligible)


def test_overflow_cannot_silently_select_a_token():
    """Extreme finite logits must not turn into an infinite score."""
    hi = np.array([np.finfo(np.float32).max], dtype=np.float32)
    with pytest.raises(FloatingPointError):
        visual_contrast_scores(hi, -hi)
