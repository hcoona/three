"""Self-authored complete scores for the opt-in shift warning only."""

from dataclasses import replace
from hashlib import sha256
from typing import TYPE_CHECKING

import pytest

from sheet_music_omr.model import AssembledScore, Note
from sheet_music_omr.parser import parse_document
from sheet_music_omr.semantics import check_document
from sheet_music_omr.training.shift_witnesses import (
    ShiftWitnesses,
    shift_witnesses,
)
from sheet_music_omr.training.work_partitions import (
    ScreenedSource,
    WorkLink,
    work_constraints,
)
from sheet_music_omr.writer import write_document

if TYPE_CHECKING:
    from sheet_music_omr.training.work_partitions import Role

_HEADER = (
    "format: text-score/2\nkey: 0\ntime: 2/4\nclefs: G2 F4\ncarry: octave\n"
)
_REPEAT = "m 1\n1.1: F5/4 G5/4\n1.2: C5/4 C5/4\n2.1: C3+G3/2\n"
_TIED = _REPEAT.replace("C5/4 C5/4", "C5{tie@r1:start}/4 C5{tie@r1:end}/4")
_HELD = _REPEAT.replace("C5/4 C5/4", "C5/2")
_RAISED = "m 1\n1.1: G5/4 A5/4\n1.2: D5/4 D5/4\n2.1: D3+A3/2\n"
_CHORD = "m 1\n1.1: D5+G5/4 D5+A5/4\n2.1: D3+A3/2\n"
_PAIR = (("a", "b"),)
_EMPTY = ShiftWitnesses((), ())


def _score(body, key=0):
    score = parse_document(_HEADER.replace("key: 0", f"key: {key}") + body)
    assert isinstance(score, AssembledScore)
    check_document(score)
    return score


def _bindings(scores):
    return [
        ScreenedSource(
            key,
            f"credit-{key}",
            sha256(write_document(score).encode()).hexdigest(),
            "clear",
        )
        for key, score in scores.items()
    ]


def _compare(a, b):
    scores = {"a": a, "b": b}
    return shift_witnesses(_bindings(scores), scores.items())


def test_tied_quarters_share_heads_with_a_repeat_and_an_attack_with_a_half():
    """The two clocks expose different risks, neither is a label oracle."""
    repeat, tied, held = map(_score, (_REPEAT, _TIED, _HELD))
    assert _compare(repeat, tied) == ShiftWitnesses(_PAIR, ())
    assert _compare(held, tied) == ShiftWitnesses((), _PAIR)
    assert _compare(held, repeat) == _EMPTY
    scores = {"h": held, "r": repeat, "t": tied}
    rows = _bindings(scores)
    warnings = shift_witnesses(rows, scores.items())
    links = warnings.unresolved_links()
    assert links == {
        WorkLink("h", "t", "uncertain"),
        WorkLink("r", "t", "uncertain"),
    }
    assert work_constraints(rows, links, previous=None).freeze({}).held == {
        "h",
        "r",
        "t",
    }


def test_changed_credit_and_voice_grouping_do_not_hide_a_global_shift():
    """Identical clocks can hide a different printed answer, even a chord."""
    scores = {
        "a": _score(_REPEAT),
        "b": _score(_RAISED),
        "c": _score(_CHORD),
        "d": _score(_REPEAT),
    }
    rows = _bindings(scores)
    proposal: dict[str, Role] = {
        "a": "fit",
        "b": "evaluation",
        "c": "monitor",
        "d": "fit",
    }
    assert not work_constraints(rows, [], previous=None).freeze(proposal).held
    result = shift_witnesses(rows, scores.items())
    group = (("a", "b", "c", "d"),)
    assert result == ShiftWitnesses(group, group)
    assert shift_witnesses(reversed(rows), reversed(scores.items())) == result
    links = result.unresolved_links()
    assert links == {WorkLink("a", k, "uncertain") for k in "bcd"}
    plan = work_constraints(rows, links, previous=None)
    with pytest.raises(ValueError, match="quarantined"):
        plan.freeze(proposal)
    assert plan.freeze({}).held == frozenset(scores)


def test_exact_clones_already_share_one_work():
    """Repeating one canonical edition does not add a new warning."""
    score = _score(_REPEAT)
    assert _compare(score, score) == _EMPTY
    assert not _EMPTY.unresolved_links()


@pytest.mark.parametrize(
    "different",
    [
        _RAISED.replace("A5", "B5"),
        _RAISED.replace("D3+A3", "C3+G3"),
        _RAISED.replace("G5/4 A5/4", "G5/4. A5/8"),
        _RAISED.replace("2.1:", "1.3: x/4 D5/4\n2.1:"),
        _RAISED + "m 2\n1.1: mrest\n2.1: mrest\n",
    ],
    ids=["one-pitch", "one-staff", "rhythm", "shared-head", "extra-time"],
)
def test_non_matches_are_not_novelty_evidence(different):
    """One local edit defeats exact whole-score equality. Do not clear it."""
    assert _compare(_score(_REPEAT), _score(different)) == _EMPTY


def test_silence_spelling_is_lossy_but_an_onset_is_not():
    """A printed rest differs from a gap, but both advance the clock."""
    rest = "m 1\n1.1: r/4 G5/4\n2.1: C3/2\n"
    gap = rest.replace("r/4", "x/4")
    early = rest.replace("r/4 G5/4", "G5/4 r/4")
    assert _compare(_score(rest), _score(gap)) == ShiftWitnesses(_PAIR, _PAIR)
    assert _compare(_score(rest), _score(early)) == _EMPTY


def test_key_accidental_inheritance_and_enharmonic_spelling():
    """Project resolved semitones, not written letters or accidentals."""
    natural = "m 1\n1.1: F5/4 F5/4\n2.1: C3/2\n"
    keyed = _score(natural, key=1)
    sharp = _score(natural.replace("F5/4", "F#5/4", 1))
    flat = _score(natural.replace("F5/4 F5/4", "Gb5/4 G5/4"))
    assert _compare(keyed, sharp) == ShiftWitnesses(_PAIR, _PAIR)
    assert _compare(keyed, flat) == ShiftWitnesses(_PAIR, _PAIR)
    assert _compare(keyed, _score(natural)) == _EMPTY


def test_ottava_applies_only_inside_the_marked_span():
    """Compare effective octave and keep the accompaniment as an anchor."""
    direct = "m 1\n1.1: C5/4 C4/4\n2.1: A2/2\n"
    raised = direct.replace(
        "C5/4",
        "<8va(>[rel=ottava@r1:start:8va] C4/4 <8va)>[rel=ottava@r1:end:8va]",
    )
    assert _compare(_score(direct), _score(raised)) == ShiftWitnesses(
        _PAIR, _PAIR
    )


def test_chord_member_chain_can_change_voices_between_bars():
    """A continuing C-sharp lasts through a new bar and an independent E."""
    tied = (
        "m 1\n1.1: C#5{tie@r1:start}+E5/4 E5/4\n"
        "1.2: x/4 C5{tie@r1:end,tie@r2:start}/4\n2.1: A2/2\n"
        "m 2\n1.1: C5{tie@r2:end}/4 r/4\n2.1: B2/2\n"
    )
    other = (
        "m 1\n1.1: E5/4 E5/4\n1.2: C#5{tie@r1:start}/2\n2.1: A2/2\n"
        "m 2\n1.1: C5{tie@r1:end}/4 r/4\n2.1: B2/2\n"
    )
    assert _compare(_score(tied), _score(other)) == ShiftWitnesses((), _PAIR)


@pytest.mark.parametrize(
    "unsupported",
    [
        "m 1\n1.1: mrest\n2.1: r/2\n",
        "m 1\n1.1: ?(1/4) C5/4\n2.1: B2/2\n",
        "m 1\n1.1: B4/8[grace] C5/2\n2.1: B2/2\n",
        (
            "m 1\n1.1: C#4/2\n2.1: A2/2\n"
            "m 2 right=repeat ending=1:single\n1.1: E4/2\n2.1: B2/2\n"
            "m 3 ending=2:single\n1.1: C4{tie-in}/2\n2.1: A2/2\n"
        ),
    ],
    ids=["silent", "review", "grace", "alternate-ending"],
)
def test_unsupported_music_cannot_yield_partial_findings(unsupported):
    """Fail despite an earlier exact match."""
    scores = {"a": _score(_TIED), "b": _score(_HELD), "c": _score(unsupported)}
    with pytest.raises(ValueError, match=r"Shift screen|Unsupported"):
        shift_witnesses(_bindings(scores), scores.items())


def test_empty_programmatic_chord_cannot_pass_on_a_matching_digest():
    """A pitchless note would silently contribute only its duration."""
    score = _score(_REPEAT)
    (bar,) = score.blocks
    upper, *others = bar.block.voices
    first, last = upper.events
    assert isinstance(first, Note)
    broken = replace(upper, events=(replace(first, pitches=()), last))
    block = replace(bar.block, voices=(broken, *others))
    malformed = replace(score, blocks=(replace(bar, block=block),))
    with pytest.raises(ValueError, match="syntax"):
        _compare(score, malformed)


def test_reject_incomplete_repeated_unknown_or_rebound_inputs():
    """Check the independent roster, not just the rows supplied for analysis."""
    scores = {"a": _score(_TIED), "b": _score(_HELD)}
    a, b = _bindings(scores)
    with pytest.raises(ValueError, match="binding"):
        shift_witnesses([a, replace(b, score_sha256="f" * 64)], scores.items())
    with pytest.raises(ValueError, match="Repeated"):
        shift_witnesses([a, a], scores.items())
    with pytest.raises(ValueError, match="Unexpected"):
        shift_witnesses([a], scores.items())
    with pytest.raises(ValueError, match="Unexpected"):
        shift_witnesses([a, b], [*scores.items(), ("b", scores["b"])])
    with pytest.raises(ValueError, match="incomplete"):
        shift_witnesses([a, b], [("b", scores["b"])])
    with pytest.raises(ValueError, match="Empty"):
        shift_witnesses([], [])
