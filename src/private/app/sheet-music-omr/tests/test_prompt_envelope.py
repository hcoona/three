"""Handwritten prompt strings; no processor, images or weights."""

from dataclasses import replace

import pytest

from sheet_music_omr.training.decoding import (
    SystemPromptState,
    build_system_prompt_state,
)
from sheet_music_omr.training.prompt_envelope import matches_qwen35_prompt

_IMAGE = (
    "<|im_start|>user\n<|vision_start|><|image_pad|><|image_pad|><|vision_end|>"
)
_END = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
_FIRST = (
    _IMAGE + "Transcribe page 1, system 1 into Text Score 2.\n"
    "Carry in: \n"
    "Incoming header:" + _END
)
_CARRY = (
    '{"measure":7,"offset":"0","event_counts":{},"accidental_scope":"octave",'
    '"accidentals":[],"open":[]}'
)
_NEXT = (
    _IMAGE + "Transcribe page 3, system 2 into Text Score 2.\n"
    f"Carry in: {_CARRY}\n"
    "Incoming header: key: 0\ntime: 3/4\nclefs: G2 F4" + _END
)
_INITIAL = build_system_prompt_state((1, 1))
_CARRIED = SystemPromptState((3, 2), _CARRY, "key: 0\ntime: 3/4\nclefs: G2 F4")


def test_initial_system_keeps_the_empty_fields_but_not_a_final_space():
    """Only the space at the end of the user turn disappears."""
    assert matches_qwen35_prompt(_FIRST, _INITIAL, image_tokens=2)
    for label in ("Carry in: ", "Incoming header:"):
        for wrong in ("", label + " ", label + "\n" + label):
            assert not matches_qwen35_prompt(
                _FIRST.replace(label, wrong), _INITIAL, image_tokens=2
            )


def test_previous_system_state_is_checked_verbatim():
    """Detect wrong coordinates or equal-length carry and header changes."""
    assert matches_qwen35_prompt(_NEXT, _CARRIED, image_tokens=2)
    for wrong in (
        replace(_CARRIED, page_system_tuple=(4, 2)),
        replace(_CARRIED, page_system_tuple=(3, 1)),
        replace(_CARRIED, carry_in_text=_CARRY.replace("7", "8")),
        replace(
            _CARRIED,
            incoming_header_state_text="key: 0\ntime: 4/4\nclefs: G2 F4",
        ),
    ):
        assert not matches_qwen35_prompt(_NEXT, wrong, image_tokens=2)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("<|vision_start|>", "guess the answer<|vision_start|>"),
        ("<|vision_end|>", ""),
        ("<|image_pad|>", "<|video_pad|>"),
        ("<|im_end|>", "<|im_end|>extra<|im_end|>"),
        ("<|im_start|>assistant", "<|im_start|>user"),
        ("<think>\n\n</think>", "<think>answer</think>"),
    ],
)
def test_matching_user_text_cannot_hide_a_different_turn(old, new):
    """Reject changes on either side of an otherwise correct request."""
    for text, state in ((_FIRST, _INITIAL), (_NEXT, _CARRIED)):
        changed = text.replace(old, new)
        assert changed != text
        assert not matches_qwen35_prompt(changed, state, image_tokens=2)


def test_prompt_must_end_exactly_at_the_generation_boundary():
    """Neither a truncated prefix nor an answer fragment is a prompt."""
    assert not matches_qwen35_prompt(_FIRST[:-1], _INITIAL, image_tokens=2)
    assert not matches_qwen35_prompt(_FIRST + "A", _INITIAL, image_tokens=2)


def test_image_span_must_match_the_independent_grid_count():
    """Reject invalid counts and an absent or differently sized image."""
    one = _FIRST.replace("<|image_pad|>", "", 1)
    assert matches_qwen35_prompt(one, _INITIAL, image_tokens=1)
    for count in (True, 0, -1, 2, 10**30):
        assert not matches_qwen35_prompt(one, _INITIAL, image_tokens=count)
    none = one.replace("<|image_pad|>", "")
    assert not matches_qwen35_prompt(none, _INITIAL, image_tokens=0)
