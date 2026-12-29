"""Check the complete decoded prompt, independently of the chat builder."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sheet_music_omr.training.decoding import SystemPromptState

_IMAGE_PAD = "<|image_pad|>"
_USER = "<|im_start|>user\n<|vision_start|>"
_ASSISTANT = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def matches_qwen35_prompt(
    decoded: str, state: SystemPromptState, *, image_tokens: int
) -> bool:
    """Match one image and one non-thinking transcription request.

    Decode only the prompt IDs, keeping special tokens and whitespace.
    Supply the expected state independently and the merged image token
    count from the checked processor grid. This checks the text and framing,
    not the pixels, token IDs, provenance of the state or loss positions.
    """
    if (
        type(image_tokens) is not int
        or image_tokens < 1
        or image_tokens > len(decoded) // len(_IMAGE_PAD)
    ):
        return False

    page, system = state.page_system_tuple
    header = state.incoming_header_state_text
    # The template trims the end of the user turn, not each line. An
    # empty carry still has its internal space; an empty final header does not.
    request = (
        f"Transcribe page {page}, system {system} into Text Score 2.\n"
        f"Carry in: {state.carry_in_text}\n"
        "Incoming header:"
    )
    if header:
        request += " " + header
    image = _IMAGE_PAD * image_tokens
    return decoded == f"{_USER}{image}<|vision_end|>{request}{_ASSISTANT}"
