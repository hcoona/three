"""Score one greedy decision using a synchronized white-page control.

The caller must keep the token prefix and mask identical and advance both
image contexts with the *same* choice. This is not a second transcription
or a probability estimate. It does not change the default reader.
"""

from __future__ import annotations

from math import fsum
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from numpy.typing import NDArray

_MAX_GAP = np.float32(2)
_WEIGHT = np.float32(0.5)


def visual_contrast_scores(
    page: NDArray[np.float32], white: NDArray[np.float32]
) -> NDArray[np.float32]:
    """Return FP32 scores in token ID order. Use the first maximum on ties.

    Keep only tokens within two logit units of the page's best legal
    choice. Preserve shared exclusions, encoded as negative infinity.
    Reject a mismatched mask instead of rewarding an unavailable token.
    """
    if (
        page.ndim != 1
        or page.size == 0
        or page.shape != white.shape
        or page.dtype != np.float32
        or white.dtype != np.float32
    ):
        msg = "expected two nonempty FP32 vectors over the same vocabulary"
        raise ValueError(msg)
    legal = ~np.isneginf(page)
    if (
        not legal.any()
        or not np.array_equal(legal, ~np.isneginf(white))
        or not np.isfinite(page[legal]).all()
        or not np.isfinite(white[legal]).all()
    ):
        msg = "expected a shared mask and finite scores on legal tokens"
        raise ValueError(msg)
    # Round the inclusive cutoff toward +infinity. A nearest FP32
    # subtraction can admit a token just outside the window. Sum the
    # residual separately so a tiny positive maximum is not lost at -2.
    best = page.max()
    cutoff = best - _MAX_GAP
    if fsum((float(cutoff), float(_MAX_GAP), -float(best))) < 0:
        cutoff = np.nextafter(cutoff, np.float32(np.inf))
    keep = legal & (page >= cutoff)
    result = np.full_like(page, -np.inf)
    seen = page[keep]
    with np.errstate(over="raise", invalid="raise"):
        result[keep] = seen + _WEIGHT * (seen - white[keep])
    return result
