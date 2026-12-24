"""Small self-authored observations; no score, image or model files."""

from itertools import product

import pytest

from sheet_music_omr.evaluation.crop_evidence import (
    CropAnswerLimits,
    GrayCrop,
    crop_answer_limits,
)


def test_losing_a_system_can_hide_the_only_changed_note():
    """A tie remains visible but the staff carrying a new voice is absent."""
    first = GrayCrop(2, 1, b"\x00\xff")
    last_plain = GrayCrop(1, 1, b"\xff")
    last_added = GrayCrop(1, 1, b"\x00")
    answers = {"alpha": "plain", "beta": "extra line"}
    both = [("alpha", (first, last_plain)), ("beta", (first, last_added))]
    assert crop_answer_limits(answers, both) == CropAnswerLimits(
        cases=2,
        empty_cases=0,
        distinct_inputs=2,
        conflicting_inputs=0,
        cases_in_conflict=0,
        maximum_exact=2,
        maximum_abstaining_on_empty=2,
    )
    copies = [
        ("beta", (first,)),
        ("alpha", (GrayCrop(2, 1, bytes([0, 255])),)),
    ]
    assert crop_answer_limits(answers, copies) == CropAnswerLimits(
        cases=2,
        empty_cases=0,
        distinct_inputs=1,
        conflicting_inputs=1,
        cases_in_conflict=2,
        maximum_exact=1,
        maximum_abstaining_on_empty=1,
    )


def test_majorities_count_cases_not_distinct_answers_or_classes():
    """Removing the empty contribution does not remove the empty cases."""
    ink = GrayCrop(1, 1, b"x")
    blank = ["tie", "repeat", "repeat"]
    labels = [*blank, "tie", "tie", "repeat", "tie"]
    answers = {str(i): label for i, label in enumerate(labels)}
    crops = (
        (k, () if i < len(blank) else (ink,)) for i, k in enumerate(answers)
    )
    assert crop_answer_limits(answers, crops) == CropAnswerLimits(
        cases=7,
        empty_cases=3,
        distinct_inputs=2,
        conflicting_inputs=2,
        cases_in_conflict=7,
        maximum_exact=5,
        maximum_abstaining_on_empty=3,
    )


def test_shape_order_and_crop_boundaries_are_observable():
    """Concatenating buffers alone would conflate three different inputs."""
    white = GrayCrop(1, 1, b"\xff")
    black = GrayCrop(1, 1, b"\x00")
    views = [
        (white, black),
        (black, white),
        (GrayCrop(1, 2, b"\xff\x00"),),
        (GrayCrop(2, 1, b"\xff\x00"),),
    ]
    answers = {str(i): f"answer-{i}" for i in range(len(views))}
    limits = crop_answer_limits(answers, zip(answers, views, strict=True))
    assert limits.maximum_exact == limits.distinct_inputs == len(views)
    assert not limits.cases_in_conflict


def test_repeated_crop_is_not_a_single_crop_or_a_case_key():
    """Join by case even when returns arrive in a different order."""
    x = GrayCrop(1, 1, b"x")
    answers = {"a": "A", "b": "B", "c": "A", "d": "C"}
    rows = [("a", (x,)), ("c", (x,)), ("b", (x, x)), ("d", (x, x))]
    assert crop_answer_limits(answers, rows) == CropAnswerLimits(
        cases=4,
        empty_cases=0,
        distinct_inputs=2,
        conflicting_inputs=1,
        cases_in_conflict=2,
        maximum_exact=3,
        maximum_abstaining_on_empty=3,
    )


def test_every_two_input_rule_on_three_examples():
    """Compare the bounds with exhaustive readers, not another grouping."""
    gray = GrayCrop(1, 1, b"0")
    ids = ("first", "second", "third")
    for bits in product((0, 1), repeat=3):
        crops = [
            (k, (gray,) if v else ()) for k, v in zip(ids, bits, strict=True)
        ]
        for answers in product(("new", "continued"), repeat=3):
            report = crop_answer_limits(
                dict(zip(ids, answers, strict=True)), crops
            )
            scores = []
            for table in product(("new", "continued"), repeat=2):
                hits = [
                    table[v] == answer
                    for v, answer in zip(bits, answers, strict=True)
                ]
                scores.append(
                    (
                        sum(hits),
                        sum(
                            hit for hit, v in zip(hits, bits, strict=True) if v
                        ),
                    )
                )
            assert report.maximum_exact == max(s[0] for s in scores)
            assert report.maximum_abstaining_on_empty == max(
                s[1] for s in scores
            )
            assert report.cases == len(ids)


@pytest.mark.parametrize(
    ("width", "height", "data"),
    [
        (True, 1, b"a"),
        (1, 1.0, b"a"),
        (0, 1, b""),
        (-1, -1, b"x"),
        (2, 1, b"x"),
        (1, 1, b"xy"),
        (2, 1, bytearray(b"ab")),
    ],
)
def test_invalid_grayscale_plane(width, height, data):
    """Shape and bytes must describe exactly one immutable plane."""
    with pytest.raises(ValueError, match="grayscale"):
        GrayCrop(width, height, data)


@pytest.mark.parametrize(
    ("answers", "observations"),
    [
        ({}, []),
        ({"a": "yes"}, []),
        ({"a": "yes"}, [("b", ())]),
        ({"a": "yes"}, [("a", ()), ("a", ())]),
        ({"a": "yes", "b": "no"}, [("a", ()), ("a", ())]),
        ({"a": ""}, [("a", ())]),
        ({"": "yes"}, [("", ())]),
        ({"a": "yes"}, [("a", None)]),
        ({"a": "yes"}, [("a", [])]),
        ({"a": "yes"}, [("a", (b"\xff",))]),
    ],
)
def test_missing_or_ambiguous_receipt_is_not_an_empty_observation(
    answers, observations
):
    """Do not narrow the planned support or infer a blank from a gap."""
    with pytest.raises(ValueError, match=r"cases|observations?|grayscale"):
        crop_answer_limits(answers, observations)
