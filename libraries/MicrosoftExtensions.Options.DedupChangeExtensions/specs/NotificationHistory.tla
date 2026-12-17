-------------------- MODULE NotificationHistory --------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, Sequences, FiniteSets, TLC

\* Candidate behaviors, not a choice of API or synchronization mechanism.
\* One active subscription after registration, starting at value A on object 1.
\* Samples record values at admission, not later reads of mutable objects.
\* Indices denote admission order, not file writes. "default" denotes the
\* default options name. No registration races, disposal or fairness assumption.
Names == {"default", "Secondary"}
MaxAdmissions == 3
Sample(n, v, id) == [name |-> n, value |-> v, object |-> id]
Samples == [name : Names, value : {"A", "B"}, object : {1, 2}]

VARIABLES target, policy, history, last, pending, calls
vars == <<target, policy, history, last, pending, calls>>

Init ==
    /\ target \in Names
    /\ policy \in {"snapshot", "identity", "shared", "overlap"}
    /\ last = Sample(target, "A", 1)
    /\ history = <<>> /\ pending = {} /\ calls = <<>>

Admit(s) ==
    /\ Len(history) < MaxAdmissions
    /\ history' = Append(history, s)
    /\ last' = IF s.name = target \/ policy = "shared" THEN s ELSE last
    /\ LET changed == IF policy = "identity" THEN s.object # last.object
                      ELSE s.value # last.value
       IN pending' = IF s.name = target /\ changed
                     THEN pending \cup {Len(history) + 1} ELSE pending
    /\ UNCHANGED <<target, policy, calls>>

Enter(i) ==
    /\ policy = "overlap" \/ (\A j \in pending : i <= j)
    /\ pending' = pending \ {i}
    /\ calls' = Append(calls, i)
    /\ UNCHANGED <<target, policy, history, last>>

Next ==
    \/ \E s \in Samples : Admit(s)
    \/ \E i \in pending : Enter(i)
    \/ Len(history) = MaxAdmissions /\ pending = {} /\ UNCHANGED vars
Spec == Init /\ [][Next]_vars

\* Derive required calls from the input prefix alone, not the policy's state.
Changed(i) ==
    LET prior == SelectSeq(SubSeq(history, 1, i - 1), LAMBDA s : s.name = target)
        value == IF prior = <<>> THEN "A" ELSE prior[Len(prior)].value
    IN history[i].name = target /\ history[i].value # value

\* Safety, not eventual delivery: an admitted change may still be pending.
Exact ==
    LET expected == {i \in DOMAIN history : Changed(i)}
        entered == {calls[k] : k \in DOMAIN calls}
    IN /\ entered \cup pending = expected
       /\ Len(calls) + Cardinality(pending) = Cardinality(expected)

Ordered == \A k \in 2..Len(calls) : calls[k - 1] < calls[k]

\* Distinguish a fresh equal object, mutation of that object and a return
\* to A. A different name must not consume Secondary's first change.
ReturnToA == <<Sample("default", "A", 2), Sample("default", "B", 2),
               Sample("default", "A", 1)>>
Interleaved == <<Sample("default", "B", 2), Sample("Secondary", "B", 2),
                 Sample("Secondary", "B", 1)>>

Label(s) == (IF s.name = target THEN "" ELSE s.name \o ":")
            \o s.value \o ToString(s.object)

Observe ==
    IF pending = {} /\
       (\/ target = "default" /\ history = ReturnToA /\ policy # "shared"
        \/ target = "Secondary" /\ history = Interleaved /\ policy \in {"snapshot", "shared"})
    THEN PrintT(<<target, [i \in DOMAIN history |-> Label(history[i])],
                  policy, calls, Exact, Ordered>>)
    ELSE TRUE

Check ==
    /\ (policy \in {"snapshot", "overlap"} => Exact)
    /\ (policy = "snapshot" => Ordered)
    /\ Observe
=============================================================================
