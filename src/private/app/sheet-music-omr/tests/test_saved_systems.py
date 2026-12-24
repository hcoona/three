"""Check self-authored selected outputs at the W8 saved-byte boundary."""

from __future__ import annotations

import json
from hashlib import sha256
from typing import TYPE_CHECKING

import pytest

from sheet_music_omr.training.asset_locks import TRAINDEV_GOLD_IDS
from sheet_music_omr.training.decoding import (
    BeamCandidate,
    decode_piece_systems_blind,
)
from sheet_music_omr.training.saved_systems import read_selected_systems

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sheet_music_omr.training.decoding import SystemDecodeResult
    from sheet_music_omr.training.saved_systems import Coordinate

_A, _B = "arma_resumed", "armb_resumed"
_KEY = min(TRAINDEV_GOLD_IDS)
_COORDS = ((1, 1), (1, 2), (2, 1), (2, 2), (2, 3), (4, 1))
_LAYOUT = {gid: _COORDS if gid == _KEY else () for gid in TRAINDEV_GOLD_IDS}


def _system(page: int, system: int, start: int, notes: str = "E4/2") -> str:
    return (
        "format: text-score/2\nkey: 0\ntime: 2/4\nclefs: G2 F4\ncarry: octave\n"
        f"page: {page}\nsystem: {system}\n"
        f'carry-in: {{"measure":{start},"offset":"0","event_counts":{{}},'
        '"accidental_scope":"octave","accidentals":[],"open":[]}\n'
        f"m {start}\n1.1: {notes}\n2.1: A2/2\n"
    )


def _row(result: SystemDecodeResult) -> dict[str, object]:
    return {
        "valid": result.valid,
        "text": result.text,
        "raw_logprob": result.raw_logprob,
        "abstention_reason": result.abstention_reason,
        "needs_person": result.needs_person,
        "salvaged": result.salvaged,
        "carry_out_text": result.carry_out_text,
        "segment_id": result.segment_id,
        "preceded_by_gap": result.preceded_by_gap,
    }


def _decode(coords: Sequence[Coordinate], texts: Sequence[str | None]):
    def beams(i, _prompt, _budget):
        return [] if texts[i] is None else [BeamCandidate(-1.5, (texts[i],))]

    return decode_piece_systems_blind(
        coords, beams, resume_after_gap=True, salvage_measures=True
    ).systems


def _bytes(data: object) -> bytes:
    return (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()


@pytest.fixture
def export():
    """Two omissions, a resumed pair, another omission and a new segment."""
    systems = _decode(
        _COORDS,
        (
            "invalid",
            None,
            _system(2, 1, 7),
            _system(2, 2, 8),
            "!",
            _system(4, 1, 1),
        ),
    )
    return {
        arm: {
            gid: [_row(s) for s in systems] if gid == _KEY else []
            for gid in TRAINDEV_GOLD_IDS
        }
        for arm in (_A, _B)
    }


def _read(raw: bytes, layout=_LAYOUT):
    # Intentionally supply the new pin for schema tests. The separate pin
    # test below holds the original digest fixed across a byte change.
    return read_selected_systems(
        raw, expected_sha256=sha256(raw).hexdigest(), coordinates=layout
    )


def test_restart_consumes_one_segment_per_gap_not_per_failure(export):
    """Keep unscored rejections, accepted continuations and empty pieces."""
    pair = _read(_bytes(export))
    assert set(pair) == {_A, _B}
    for arm in (_A, _B):
        assert pair[arm].keys() == TRAINDEV_GOLD_IDS
        assert all(not v for k, v in pair[arm].items() if k != _KEY)
        rows = pair[arm][_KEY]
        assert [s.segment_id for s in rows] == [None, None, 1, 1, None, 2]
        assert [i for i, s in enumerate(rows) if s.preceded_by_gap] == [2, 5]
        assert [s.raw_logprob for s in rows[:2]] == [-1.5, None]
        assert [_row(s) for s in rows] == export[arm][_KEY]


def test_real_salvage_and_continuation_stay_distinct(export):
    """The second system can need review because of the first one's hole."""
    broken = (
        _system(1, 1, 1)
        + "m 2\n1.1: D4/4\n2.1: G2/2\n"
        + "m 3\n1.1: E4/2\n2.1: A2/2\n"
    )
    coords = _COORDS[:2]
    a = _decode(coords, (broken, _system(1, 2, 4)))
    b = _decode(coords, (_system(1, 1, 1), _system(1, 2, 2)))
    assert a[0].valid
    assert a[0].salvaged
    assert a[1].valid
    assert not a[1].salvaged
    export[_A][_KEY] = [_row(s) for s in a]
    export[_B][_KEY] = [_row(s) for s in b]
    layout = {**_LAYOUT, _KEY: coords}
    pair = _read(_bytes(export), layout)
    assert [_row(s) for s in pair[_A][_KEY]] == export[_A][_KEY]
    assert [_row(s) for s in pair[_B][_KEY]] == export[_B][_KEY]
    assert a[1].needs_person
    export[_A][_KEY][1]["salvaged"] = True
    with pytest.raises(ValueError, match="review"):
        _read(_bytes(export), layout)
    export[_A][_KEY][1]["salvaged"] = False
    export[_A][_KEY][0]["salvaged"] = False
    with pytest.raises(ValueError, match="review"):
        _read(_bytes(export), layout)


def test_first_detection_off_page_one_uses_only_salvage_rebase(export):
    """The very first crop can be a salvage starting at a later measure."""
    broken = (
        _system(2, 1, 7)
        + "m 8\n1.1: D4/4\n2.1: G2/2\n"
        + "m 9\n1.1: E4/2\n2.1: A2/2\n"
    )
    coords = ((2, 1),)
    rescued = _decode(coords, (broken,))[0]
    assert rescued.salvaged
    assert rescued.document is not None
    assert rescued.document.carry_in.measure == 7  # noqa: PLR2004
    export[_A][_KEY] = [_row(rescued)]
    export[_B][_KEY] = [_row(_decode(coords, (None,))[0])]
    layout = {**_LAYOUT, _KEY: coords}
    pair = _read(_bytes(export), layout)
    assert _row(pair[_A][_KEY][0]) == _row(rescued)
    # Arm B did not run salvage, even if a local marker set its saved flag.
    prior = export[_B][_KEY]
    export[_B][_KEY] = [_row(rescued)]
    with pytest.raises(ValueError, match="prefix"):
        _read(_bytes(export), layout)
    export[_B][_KEY] = prior
    # A normal selection could resume here after a gap, but cannot be first.
    continued = _decode(((1, 1), (2, 1)), (None, _system(2, 1, 7)))[1]
    assert continued.valid
    export[_A][_KEY] = [
        {**_row(continued), "preceded_by_gap": False, "segment_id": 0}
    ]
    with pytest.raises(ValueError, match="prefix"):
        _read(_bytes(export), layout)


def test_ordinary_selection_keeps_its_original_spelling(export):
    """A valid decoder output need not be the writer's canonical bytes."""
    original = _system(2, 1, 7).replace("E4/2", "E4/2  // selected")
    row = _decode(_COORDS[:3], ("!", "!", original))[2]
    assert row.valid
    assert row.text == original
    export[_A][_KEY][2] = _row(row)
    assert _read(_bytes(export))[_A][_KEY][2].text == original


def test_updating_both_flags_cannot_create_a_salvage(export):
    """An ordinary measure contains no local review marker."""
    export[_A][_KEY][2].update(salvaged=True, needs_person=True)
    with pytest.raises(ValueError, match="review"):
        _read(_bytes(export))


@pytest.mark.parametrize(
    ("index", "field", "bad", "error"),
    [
        (2, "valid", "false", "flag"),
        (2, "segment_id", True, "Incomplete"),
        (2, "preceded_by_gap", "no", "flag"),
        (2, "needs_person", 0, "flag"),
        (2, "salvaged", True, "review"),
        (2, "abstention_reason", "length_cap", "Incomplete"),
        (2, "carry_out_text", None, "carry"),
        (2, "raw_logprob", False, "finite"),
        (2, "raw_logprob", None, "Incomplete"),
        (2, "raw_logprob", float("nan"), "JSON"),
        (2, "text", _system(2, 2, 7), "order"),
        (2, "text", _system(2, 1, 7, "E4/4"), "document"),
        (2, "text", "not notation", "notation"),
        (2, "segment_id", 0, "segment"),
        (3, "preceded_by_gap", True, "segment"),
        (3, "needs_person", True, "review"),
        (5, "segment_id", 1, "segment"),
        (0, "segment_id", 0, "abstention"),
        (0, "text", "ignored", "abstention"),
        (0, "abstention_reason", "upstream_carry_gap", "abstention"),
        (0, "salvaged", True, "abstention"),
        (1, "abstention_reason", "length_cap", "abstention"),
        (1, "abstention_reason", "duration_invalid", "abstention"),
        (1, "abstention_reason", "assembly_prefix_invalid", "abstention"),
        (0, "raw_logprob", float("inf"), "JSON"),
    ],
    ids=lambda v: "system" if isinstance(v, str) and "\n" in v else None,
)
def test_reject_contradiction_in_complement(export, index, field, bad, error):
    """Re-pinning a corrupt row cannot turn it into a reading."""
    export[_B][_KEY][index][field] = bad
    with pytest.raises(ValueError, match=error):
        _read(_bytes(export))


def test_valid_documents_that_cannot_follow_one_another(export):
    """Replacement row has valid carry out but the wrong incoming measure."""
    replacement = _decode(_COORDS[:2], ("!", _system(1, 2, 9)))[1]
    assert replacement.valid
    row = export[_A][_KEY][3]
    row.update(text=_system(2, 2, 9), carry_out_text=replacement.carry_out_text)
    with pytest.raises(ValueError, match="prefix"):
        _read(_bytes(export))


def test_authenticate_before_accepting_any_complete_reader(export):
    """Check pin, exact W8 encoding, closed fields, roster and crop order."""
    raw = _bytes(export)
    with pytest.raises(ValueError, match="digest"):
        read_selected_systems(
            raw.replace(b"-1.5", b"-2.5"),
            expected_sha256=sha256(raw).hexdigest(),
            coordinates=_LAYOUT,
        )
    for corrupted in (
        raw.replace(b'"segment_id": 1', b'"segment_id": 0, "segment_id": 1'),
        raw.rstrip(),
        _bytes({_A: export[_A]}),
        _bytes({**export, "another": export[_A]}),
    ):
        with pytest.raises(ValueError, match="export"):
            _read(corrupted)
    row = export[_A][_KEY][2]
    row["beam"] = row.pop("salvaged")
    with pytest.raises(ValueError, match="fields"):
        _read(_bytes(export))
    export[_A].pop(_KEY)
    with pytest.raises(ValueError, match="roster"):
        _read(_bytes(export))
    for layout in (
        {},
        {**_LAYOUT, _KEY: _COORDS[:-1]},
        {**_LAYOUT, _KEY: ((1, 0), *_COORDS[1:])},
        {**_LAYOUT, _KEY: ((True, 1), *_COORDS[1:])},
        {**_LAYOUT, _KEY: ((1, 1), (1, 3), *_COORDS[2:])},
    ):
        with pytest.raises(ValueError, match=r"roster|count|one-based"):
            _read(raw, layout)
