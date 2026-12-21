"""Explicitly replay a retained synthetic capture, never edit the user's file."""

import os
from pathlib import Path

from .replay import replay


def test_recording(tmp_path: Path) -> None:
    source = Path(os.environ["LITEAGENSH_TRACE"])
    assert source.is_file() and source.stat().st_size <= 1024 * 1024
    copy = tmp_path / "recording.ndjson"
    copy.write_bytes(source.read_bytes())
    classification = replay(copy, tmp_path)
    print(classification, flush=True)
    assert classification == "accepted", copy.with_suffix(".tlc.log").read_text()
