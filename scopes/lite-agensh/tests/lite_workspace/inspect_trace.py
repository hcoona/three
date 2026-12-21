"""Explicitly replay a retained synthetic capture, never edit the user's file."""

import os
from pathlib import Path

from .replay import replay


def test_recording(tmp_path: Path) -> None:
    source = Path(os.environ["LITEAGENSH_TRACE"])
    assert source.is_file() and source.stat().st_size <= 1024 * 1024
    log = tmp_path / "recording.tlc.log"
    classification = replay(source.read_bytes(), log, tmp_path)
    print(classification, flush=True)
    assert classification == "accepted", log.read_text()
