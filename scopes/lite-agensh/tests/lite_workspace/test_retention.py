"""Receipt controls independent of TLC classification and test order."""

from pathlib import Path

import pytest

from .evidence import _seal
from .test_trace import Suite


@pytest.mark.parametrize("replace", ["never", "before", "after"])
def test_input_replacement(tmp_path: Path, replace: str) -> None:
    folder = tmp_path / "workspace"
    folder.mkdir()
    suite = Suite(tmp_path / "unused", folder)
    before = folder / "before_cas.ndjson"
    after = folder / "after_cas.ndjson"
    source = suite.save(before, [{"event": "precommit"}])
    replacement = suite.save(after, [{"event": "cas"}])
    assert source != replacement
    files = [before, after]
    if replace == "before":
        before.write_bytes(replacement)
        with pytest.raises(ValueError, match="changed before sealing"):
            _seal(folder, files, publish=True, captured=suite.hashes)
        assert not (folder / "receipt.json").exists()
        return
    _seal(folder, files, publish=True, captured=suite.hashes)
    if replace == "after":
        before.write_bytes(replacement)
        with pytest.raises(AssertionError):
            _seal(folder, files, publish=False)
    else:
        _seal(folder, files, publish=False)
