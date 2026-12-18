--------------------------- MODULE InputProtocol ----------------------------
EXTENDS OriginalInputs

\* One attempt to publish a prepared commit or rely on a PR review.
\* The facts describe completed observations, including unavailable results.
CONSTANT Requests, Facts(_), Replacements(_)
VARIABLES request, live, phase, published
vars == <<request, live, phase, published>>
Data == Facts(request)

Init ==
    /\ request \in Requests /\ live = Data.key
    /\ phase = IF Data.local THEN "admit" ELSE "diff"
    /\ published = <<>>

\* Staging checks use an isolated copy when the live tree could be written.
MatchesSelection(key, prepared) ==
    /\ prepared.parent = key.parent
    /\ prepared.tree = key.tree

LocalStep ==
    CASE phase = "admit" -> IF CanAct(Data.action) THEN "check" ELSE "reject"
      [] phase = "check" -> IF Data.checks THEN "inspect" ELSE "reject"
      [] phase = "inspect" -> IF MatchesSelection(Data.key, Data.prepared)
                              THEN "ready" ELSE "reject"

\* Every PR needs independent review, including one with no input changes.
Independent(key, r) == r.trusted /\ r.independent /\ r.pair = key
CriteriaCovered(diff, r) == diff.criteria => r.criteriaChecked
OrdinaryCovered(diff, r) == diff.ordinary \subseteq r.paths

ReviewStep ==
    LET key == Data.key
        diff == Data.diff
        r == Data.review
        d == Changes(diff.old, diff.new)
        judgment == ConfirmationPaths(d, key.moves, r.concerns)
        absent == [trusted |-> FALSE, pair |-> key, paths |-> {}]
    IN CASE phase = "diff" ->
                IF diff.key = key /\ diff.complete THEN "review" ELSE "reject"
         [] phase = "review" ->
                IF ~Independent(key, r) \/ ~CriteriaCovered(diff, r) \/
                    ~OrdinaryCovered(diff, r) \/ ~(Affected(d) \subseteq Reviewed(key, r)) THEN "reject"
                ELSE IF judgment # {} THEN "confirm"
                ELSE IF Satisfied(key, diff, r, absent) THEN "ready" ELSE "reject"
         [] phase = "confirm" ->
                IF Satisfied(key, diff, r, Data.confirmation) THEN "ready" ELSE "reject"

Open == published = <<>>
Decided == phase \in {"ready", "reject"}
Advance ==
    /\ Open /\ ~Decided
    /\ phase' = IF Data.local THEN LocalStep ELSE ReviewStep
    /\ UNCHANGED <<request, live, published>>

\* The environment may change the requested selection or review subject
\* once, including in the interval between the last check and use.
Replace ==
    /\ Open /\ live = Data.key
    /\ live' \in Replacements(request)
    /\ UNCHANGED <<request, phase, published>>

Current(expected, actual) == expected = actual
Use ==
    /\ Open /\ Decided
    /\ published' = <<phase = "ready" /\ Current(Data.key, live)>>
    /\ UNCHANGED <<request, phase, live>>

Done == ~Open /\ UNCHANGED vars
Next == Advance \/ Replace \/ Use \/ Done
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
=============================================================================
