"""Receipt controls independent of TLC classification and test order."""

from pathlib import Path

import pytest

from .evidence import MODELS, SUMMARY, _seal, report, verify_model
from .test_trace import Suite


@pytest.mark.parametrize(
    ("config", "generated"),
    [
        ("EpochLifecycle", 113345),
        ("AgenshOrganization", 4503841),
        ("AgenshOrganizationWorkspace", 5888124),
    ],
)
@pytest.mark.parametrize("fault", ["one_branch", "short_total", "early_finish"])
def test_partial_liveness(
    tmp_path: Path, config: str, generated: int, fault: str
) -> None:
    folder = tmp_path / "models" / config
    folder.mkdir(parents=True)
    report(folder, {config: "passed"})
    count = MODELS[config]
    branches = "" if fault == "one_branch" else "2 branches of "
    total = count if not branches else 2 * count
    if fault == "short_total":
        total -= 1
    finish = "Finished checking temporal properties in 01s"
    lines = [
        "TLC exit: 0",
        f"Parsing {config.removesuffix('Workspace')}.tla",
        "Checking 2 branches of temporal properties for the current state space",
        finish,
        f"Checking {branches}temporal properties for the complete state space "
        f"with {total} total distinct states at (00:00:01)",
    ]
    if fault != "early_finish":
        lines.append(finish)
    lines.append(SUMMARY)
    lines.append(
        f"{generated} states generated, {count} distinct states found, 0 states left on queue."
    )
    (folder / "model.stdout").write_text("\n".join(lines))
    with pytest.raises(AssertionError, match="temporal properties"):
        verify_model(folder, config, publish=True)
    assert not (folder / "receipt.json").exists()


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
