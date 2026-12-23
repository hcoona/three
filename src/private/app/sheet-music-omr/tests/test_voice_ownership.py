"""Self-authored symbolic piano exercises, not images or recognition results."""

from dataclasses import replace
from fractions import Fraction

from sheet_music_omr.edition import FirstReading
from sheet_music_omr.evaluation.voice_ownership import (
    MemberAddress,
    Ownership,
    VoiceObservation,
    observe_voice_ownership,
)
from sheet_music_omr.harness.systems import SystemStart, split_score
from sheet_music_omr.model import AssembledScore, Endpoint
from sheet_music_omr.parser import parse_document
from sheet_music_omr.writer import write_document

_Q = Fraction(1, 4)
_HALF = Fraction(1, 2)
_UPPER = """m 1
1.1: E5/4[up] D5/4[up]
1.2: C5/4[down] r/4
2.1: A2/2[down]
"""
_LOWER = """m 1
1.1: E5/4[up] r/4
1.2: C5/4[down] D5/4[down]
2.1: A2/2[down]
"""
_NEXT = """m 2
1.1: B4/2
2.1: G3/4[up] F3/4[up]
2.2: C3/4[down] r/4
"""


def _systems(body, *, cut=False, meter="2/4"):
    score = parse_document(
        f"format: text-score/2\nkey: 0\ntime: {meter}\nclefs: G2 F4\n"
        f"carry: octave\n{body}"
    )
    assert isinstance(score, AssembledScore)
    starts = [SystemStart(0, 1, 1)]
    if cut:
        starts.append(SystemStart(1, 1, 2))
    return split_score(score, starts)


def _reading(systems):
    return FirstReading.from_system_texts(tuple(map(write_document, systems)))


def _rows(reference, systems):
    result = observe_voice_ownership(
        reference, _reading(systems), autonomous=True
    )
    assert result.unavailable is None
    return {m.address: m for m in result.members}


def test_same_pitches_and_two_voices_do_not_locate_d5():
    """Only D5 moves to the lower line on beat two."""
    reference = _systems(_UPPER)
    rows = _rows(reference, _systems(_LOWER))
    d = MemberAddress(1, 1, 1, _Q, _Q, ("D", 5, 0))
    assert {a: row.attack_owner_changed for a, row in rows.items()} == {
        MemberAddress(1, 1, 1, Fraction(0), _Q, ("E", 5, 0)): False,
        MemberAddress(1, 1, 1, Fraction(0), _Q, ("C", 5, 0)): False,
        d: True,
        MemberAddress(1, 2, 2, Fraction(0), _HALF, ("A", 2, 0)): False,
    }
    assert rows[d].expected == (
        Ownership(1, (("D", 5, 0),), continuation=False),
    )
    assert rows[d].observed == (
        Ownership(2, (("D", 5, 0),), continuation=False),
    )
    assert _rows(reference, reference)[d].attack_owner_changed is False


def test_same_timed_heads_stem_counts_and_overlap_move_a_down_quarter():
    """The last beat anchors two simultaneous lines in both versions."""
    reference = _systems(
        """m 1
1.1: r/4 D5/4[up] F5/4[up]
1.2: C5/4[down] r/4 E5/4[down]
2.1: A2/2.
""",
        meter="3/4",
    )
    moved = _systems(
        """m 1
1.1: C5/4[up] r/4 F5/4[up]
1.2: r/4 D5/4[down] E5/4[down]
2.1: A2/2.
""",
        meter="3/4",
    )
    rows = _rows(reference, moved)
    assert all(row.attack_owner_changed is not None for row in rows.values())
    assert {
        (a.onset, a.pitch): (row.expected[0].voice, row.observed[0].voice)
        for a, row in rows.items()
        if row.attack_owner_changed
    } == {(0, ("C", 5, 0)): (2, 1), (_Q, ("D", 5, 0)): (1, 2)}


def test_regrouping_and_shared_heads_are_not_unique_attack_matches():
    """Neither a chord merger nor unison permits isolated attribution."""
    reference = _systems(_UPPER)
    chord = _systems("m 1\n1.1: C5+E5/4[up] D5/4[up]\n2.1: A2/2[down]\n")
    c = MemberAddress(1, 1, 1, Fraction(0), _Q, ("C", 5, 0))
    regrouped = _rows(reference, chord)[c]
    assert regrouped.observed == (
        Ownership(1, (("C", 5, 0), ("E", 5, 0)), continuation=False),
    )
    assert regrouped.attack_owner_changed is None
    unison = _systems(_UPPER.replace("E5", "C5"))
    for a, b in ((unison, reference), (reference, unison), (unison, unison)):
        assert _rows(a, b)[c].attack_owner_changed is None


def test_reordered_accidentals_preserve_resolved_chord_membership():
    """Both the natural and the sharp move despite opposite token order."""
    reference = _systems("m 1\n1.1: C5+C#5/2[up]\n1.2: A4/2[down]\n2.1: A2/2\n")
    moved = _systems("m 1\n1.1: E5/2[up]\n1.2: C#5+Cn5/2[down]\n2.1: A2/2\n")
    rows = _rows(reference, moved)
    for alter in (0, 1):
        address = MemberAddress(1, 1, 1, Fraction(0), _HALF, ("C", 5, alter))
        assert rows[address].attack_owner_changed is True


def test_tied_member_across_systems_is_not_a_reattack():
    """Carry the sharp but not a fresh attack into the second system."""
    reference = _systems(
        """m 1
1.1: C#5{tie@r1:start}/2
2.1: B2/2
m 2
1.1: C5{tie@r1:end}+Cn5/2
2.1: A2/2
""",
        cut=True,
    )
    reattack = _systems(
        """m 1
1.1: C#5/2
2.1: B2/2
m 2
1.1: C#5+Cn5/2
2.1: A2/2
""",
        cut=True,
    )
    rows = _rows(reference, reattack)
    c = MemberAddress(2, 1, 1, Fraction(0), _HALF, ("C", 5, 1))
    chord = (("C", 5, 0), ("C", 5, 1))
    origin = Endpoint(1, Fraction(0), 1, 1, 1, 1)
    assert rows[c].expected == (
        Ownership(1, chord, continuation=True, tie_from=origin),
    )
    assert rows[c].observed == (Ownership(1, chord, continuation=False),)
    assert rows[c].attack_owner_changed is None
    assert rows[replace(c, measure=1)].attack_owner_changed is False
    assert _rows(reattack, reference)[c].attack_owner_changed is None
    assert rows[replace(c, pitch=("C", 5, 0))].attack_owner_changed is False
    broken = _reading((reference[0], reattack[1]))
    assert observe_voice_ownership(
        reference, broken, autonomous=True
    ) == VoiceObservation("failed")


def test_same_continuation_can_have_a_different_origin():
    """Both Ds end together; only the second voice starts on beat two."""
    first = """m 1
1.1: D5{tie@r1:start}/2[up]
1.2: C5/4[down] D5/4[down]
2.1: G2/2[up]
m 2
1.1: D5{tie@r1:end}/2[up]
2.1: A2/2[up]
"""
    second = first.replace("D5{tie@r1:start}/2", "D5/2").replace(
        "D5/4", "D5{tie@r1:start}/4"
    )
    rows = _rows(_systems(first, cut=True), _systems(second, cut=True))
    end = MemberAddress(2, 1, 1, Fraction(0), _HALF, ("D", 5, 0))
    differences = {a for a, r in rows.items() if r.expected != r.observed}
    assert differences == {end}
    assert rows[end].attack_owner_changed is None
    first_d = Endpoint(1, Fraction(0), 1, 1, 1, 1)
    assert rows[end].expected[0].tie_from == first_d
    assert rows[end].observed[0].tie_from == Endpoint(1, _Q, 1, 2, 2, 1)


def test_tie_from_a_cross_staff_chord_keeps_its_source_member():
    """F4 belongs to the bass line even though its beam crosses to treble."""
    reference = _systems(
        """m 1
1.1: A4/2
2.1: D3/4 E3/8[beam1=start] C4+F4{tie@r1:start}/8[xs1,beam1=end]
m 2
1.1: F4{tie@r1:end}/2
2.1: F3/2
""",
        cut=True,
    )
    rows = _rows(reference, reference)
    f = ("F", 4, 0)
    source = MemberAddress(1, 2, 1, Fraction(3, 8), Fraction(1, 8), f)
    end = MemberAddress(2, 1, 1, Fraction(0), _HALF, f)
    assert rows[source].attack_owner_changed is False
    assert rows[end].attack_owner_changed is None
    origin = Endpoint(1, source.onset, 2, 1, 3, 2)
    assert rows[end].observed[0].tie_from == origin


def test_later_ending_is_not_a_reattack_or_a_named_tie():
    """An unlabelled tie-in does not identify a particular source head."""
    reference = _systems(
        """m 1
1.1: D5/2[up]
1.2: C5/4[down] D5/4[down]
2.1: G2/2[up]
m 2 ending=1:single right=repeat
1.1: C5/2[up]
2.1: A2/2[up]
m 3 ending=2:single
1.1: D5{tie-in}/2[up]
2.1: G2/2[up]
""",
        cut=True,
    )
    end = MemberAddress(3, 1, 1, Fraction(0), _HALF, ("D", 5, 0))
    row = _rows(reference, reference)[end]
    assert row.observed == (Ownership(1, (("D", 5, 0),), continuation=True),)
    assert row.attack_owner_changed is None


def test_local_fix_does_not_hide_neighboring_bass_damage():
    """Keep a treble correction and a new bass mistake separate."""
    reference = _systems(_UPPER + _NEXT, cut=True)
    before = _rows(reference, _systems(_LOWER + _NEXT, cut=True))
    after = _rows(
        reference,
        _systems(
            _UPPER
            + """m 2
1.1: B4/2
2.1: G3/4[up] r/4
2.2: C3/4[down] F3/4[down]
""",
            cut=True,
        ),
    )
    assert {a for a in before if before[a].attack_owner_changed} == {
        MemberAddress(1, 1, 1, _Q, _Q, ("D", 5, 0))
    }
    assert {a for a in after if after[a].attack_owner_changed} == {
        MemberAddress(2, 2, 2, _Q, _Q, ("F", 3, 0))
    }


def test_staff_or_duration_change_leaves_missing_and_extra_addresses():
    """Do not rematch a cross-staff head or a shorter note by pitch."""
    reference = _systems(
        "m 1\n1.1: E5/8[beam1=start] C4/8[xs2,beam1=end] D5/4\n2.1: A2/2\n"
    )
    changed = _systems(
        "m 1\n1.1: E5/8[beam1=start] C4/8[beam1=end] D5/8 r/8\n2.1: A2/2\n"
    )
    rows = _rows(reference, changed)
    c = MemberAddress(1, 1, 2, Fraction(1, 8), Fraction(1, 8), ("C", 4, 0))
    d = MemberAddress(1, 1, 1, _Q, _Q, ("D", 5, 0))
    assert {a for a, row in rows.items() if not row.observed} == {c, d}
    assert {a for a, row in rows.items() if not row.expected} == {
        replace(c, displayed_staff=1),
        replace(d, duration=Fraction(1, 8)),
    }
    assert rows[c].attack_owner_changed is None


def test_unavailable_paths_never_supply_comparisons():
    """Even the intact first bar cannot earn credit from a partial path."""
    reference = _systems(_UPPER + _NEXT)
    complete = _reading(reference)
    other = _reading(_systems(_LOWER + _NEXT))
    marked = _reading(_systems(_UPPER + _NEXT.replace("B4/2", "?(1/2)")))
    missing_staff = _reading(
        _systems(_UPPER.replace("2.1: A2/2[down]\n", "") + _NEXT)
    )
    for reading, reason in (
        (FirstReading.from_system_texts([None]), "incomplete_reading"),
        (_reading(_systems(_UPPER)), "grid_mismatch"),
        (
            _reading(_systems(_UPPER + _NEXT + "m 3\n1.1: E5/2\n2.1: A2/2\n")),
            "grid_mismatch",
        ),
        (marked, "needs-person"),
        (missing_staff, "unsupported_reading"),
        (replace(complete, abstention_reasons=("gap",)), "incomplete_reading"),
        (replace(complete, raw_texts=other.raw_texts), "incomplete_reading"),
    ):
        assert observe_voice_ownership(
            reference, reading, autonomous=True
        ) == VoiceObservation(reason)
    assert observe_voice_ownership(
        reference, complete, autonomous=False
    ) == VoiceObservation("not_autonomous")


def test_reference_support_and_order_cannot_be_inferred_from_p0():
    """No valid prefix, reordered slots or silent target can stand in."""
    reference = _systems(_UPPER + _NEXT, cut=True)
    reading = _reading(reference)
    silent = _systems("m 1\n1.1: r/2\n2.1: r/2\n")
    for target, first, reason in (
        (reference, _reading(reference[:1]), "incomplete_reading"),
        (reference, _reading(reference[::-1]), "grid_mismatch"),
        (reference[::-1], reading, "invalid_reference"),
        (silent, _reading(silent), "unsupported_reference"),
    ):
        assert observe_voice_ownership(
            target, first, autonomous=True
        ) == VoiceObservation(reason)
