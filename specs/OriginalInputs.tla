--------------------------- MODULE OriginalInputs ---------------------------
EXTENDS Naturals, Sequences, FiniteSets

\* INPUT-002. Each snapshot maps protected paths to the original contents.
\* Compare the stored sequences before interpreting individual passages.
IsAppend(old, new) ==
    Len(new) > Len(old) /\ SubSeq(new, 1, Len(old)) = old

Changes(old, new) ==
    LET common == DOMAIN old \cap DOMAIN new
        changed == {p \in common : old[p] # new[p]}
        extended == {p \in changed : IsAppend(old[p], new[p])}
    IN [added |-> DOMAIN new \ DOMAIN old,
        appended |-> extended,
        edited |-> changed \ extended,
        lost |-> DOMAIN old \ DOMAIN new]

\* INPUT-005. A relation retains ambiguous claims until they can be rejected.
\* Snapshots include only protected originals. A target must be new.
Sources(moves) == {m[1] : m \in moves}
Targets(moves) == {m[2] : m \in moves}
OneToOne(moves) ==
    /\ Cardinality(Sources(moves)) = Cardinality(moves)
    /\ Cardinality(Targets(moves)) = Cardinality(moves)
SameContent(old, new, m) == old[m[1]] = new[m[2]]

ValidMoves(old, new, d, moves) ==
    /\ Sources(moves) = d.lost
    /\ Targets(moves) \subseteq d.added
    /\ OneToOne(moves)
    /\ \A m \in moves : SameContent(old, new, m)

\* INPUT-001. The whole action includes temporary and indirect effects.
\* During a move, pathOnly excludes even a transient edit at an endpoint.
CanAct(action) ==
    /\ action.known
    /\ action.submitted = action.selected
    /\ LET writes == action.writes \cap action.protected
           moves == action.moves
       IN IF moves = {} THEN writes = {}
          ELSE LET d == Changes(action.old, action.new)
               IN  /\ action.pathOnly
                   /\ writes = Sources(moves) \cup Targets(moves)
                   /\ ValidMoves(action.old, action.new, d, moves)
                   /\ d.added = Targets(moves)
                   /\ d.edited = {} /\ d.appended = {}

\* INPUT-003 and INPUT-004. Review and confirmation are independent of the candidate.
\* Both witnesses must address the same mapping as well as the revisions.
Covered(pair, evidence) ==
    IF evidence.trusted /\ evidence.pair = pair THEN evidence.paths ELSE {}

Reviewed(pair, review) ==
    IF review.independent THEN Covered(pair, review) ELSE {}

NeedsConfirmation(delta, concerns) == delta.edited \cup concerns

Affected(d) == d.added \cup d.appended \cup d.edited \cup d.lost
ConfirmationPaths(d, moves, concerns) ==
    Sources(moves) \cup Targets(moves) \cup NeedsConfirmation(d, concerns \cap Affected(d))

Satisfied(pair, comparison, review, confirmation) ==
    LET d == Changes(comparison.old, comparison.new)
        affected == Affected(d)
    IN  /\ comparison.complete
        /\ ValidMoves(comparison.old, comparison.new, d, pair.moves)
        /\ (pair.moves = {} \/ comparison.references)
        /\ affected \subseteq comparison.supported
        /\ affected \subseteq Reviewed(pair, review)
        /\ ConfirmationPaths(d, pair.moves, review.concerns)
               \subseteq Covered(pair, confirmation)
=============================================================================
