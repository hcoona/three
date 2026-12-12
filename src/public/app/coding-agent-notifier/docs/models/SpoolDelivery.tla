-------------------- MODULE SpoolDelivery --------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, FiniteSets

\* One durable event, two one-shot workers and one startup recovery.
\* "sent" is a confirmed remote receipt before local cleanup.
CONSTANT Exclusive
VARIABLES file, cancelled, phase, recovered, accepted, ambiguous

Workers == {1, 2}
Vars == <<file, cancelled, phase, recovered, accepted, ambiguous>>
Live == {w \in Workers : phase[w] \in {"claimed", "sending", "sent"}}
InFlight == {w \in Workers : phase[w] = "sending"}

Init ==
    /\ file = "ready" /\ cancelled = FALSE /\ recovered = FALSE
    /\ phase = [w \in Workers |-> "idle"]
    /\ accepted = {} /\ ambiguous = FALSE

Claim(w) ==
    /\ phase[w] = "idle" /\ file = "ready"
    /\ file' = "working"
    /\ phase' = [phase EXCEPT ![w] = "claimed"]
    /\ UNCHANGED <<cancelled, recovered, accepted, ambiguous>>

Cancel ==
    /\ file # "absent" /\ ~cancelled
    /\ cancelled' = TRUE
    /\ UNCHANGED <<file, phase, recovered, accepted, ambiguous>>

\* Passing the last cancellation check commits to a send. Later cancellation
\* cannot retract an in-flight request.
Dispatch(w) ==
    /\ phase[w] = "claimed" /\ file = "working" /\ ~cancelled
    /\ phase' = [phase EXCEPT ![w] = "sending"]
    /\ UNCHANGED <<file, cancelled, recovered, accepted, ambiguous>>

Accept(w) ==
    /\ phase[w] = "sending"
    /\ accepted' = accepted \cup {w}
    /\ phase' = [phase EXCEPT ![w] = "sent"]
    /\ UNCHANGED <<file, cancelled, recovered, ambiguous>>

Settle(w, outcome) ==
    /\ \/ phase[w] = "sent" /\ outcome = "success"
       \/ phase[w] = "claimed" /\ cancelled /\ outcome = "cancel"
       \/ phase[w] = "sending" /\ outcome = "failure"
    /\ file' = IF outcome = "failure" /\ ~cancelled THEN "ready" ELSE "absent"
    /\ cancelled' = FALSE
    /\ phase' = [phase EXCEPT ![w] = "done"]
    /\ UNCHANGED <<recovered, accepted, ambiguous>>

Crash(w) ==
    /\ w \in Live
    /\ ambiguous' = (ambiguous \/ phase[w] = "sent")
    /\ phase' = [phase EXCEPT ![w] = "crashed"]
    /\ UNCHANGED <<file, cancelled, recovered, accepted>>

\* The age threshold has elapsed. An old ready file can keep its mtime
\* across rename. Only the stronger design also requires owner exclusion.
Recover ==
    /\ file = "working" /\ ~recovered
    /\ ~Exclusive \/ Live = {}
    /\ file' = "ready" /\ recovered' = TRUE
    /\ UNCHANGED <<phase, cancelled, accepted, ambiguous>>

Next ==
    \/ Cancel \/ Recover
    \/ \E w \in Workers :
        \/ Claim(w) \/ Dispatch(w) \/ Accept(w) \/ Crash(w)
        \/ \E outcome \in {"success", "failure", "cancel"} : Settle(w, outcome)
    \/ UNCHANGED Vars
Spec == Init /\ [][Next]_Vars

OneOwner == Cardinality(Live) <= 1
OneInFlight == Cardinality(InFlight) <= 1
NoKnownDuplicate == ambiguous \/ Cardinality(accepted) <= 1
NeverDuplicate == Cardinality(accepted) <= 1
CancelBeforeDispatch == [][cancelled => InFlight' \subseteq InFlight]_Vars
NoRetrySuccess ==
    ~(recovered /\ file = "absent" /\ ~ambiguous
      /\ (\E w \in Workers : phase[w] = "crashed")
      /\ (\E w \in accepted : phase[w] = "done"))
=============================================================================
