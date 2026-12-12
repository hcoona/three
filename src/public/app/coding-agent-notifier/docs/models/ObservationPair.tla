--------------------------- MODULE ObservationPair ---------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, Sequences

\* Two possible histories with exactly the same visible prefix. Each side
\* follows the intent specification with its own hidden facts.
CONSTANT Facts, Observe(_), Depth
VARIABLES left, right, leftDecisions, rightDecisions

A == INSTANCE NotificationIntent WITH history <- left, decisions <- leftDecisions
B == INSTANCE NotificationIntent WITH history <- right, decisions <- rightDecisions

Init == A!Init /\ B!Init
Next ==
    /\ Len(left) < Depth
    /\ \E a \in Facts, b \in Facts :
        /\ Observe(a) = Observe(b)
        /\ A!Consider(a)
        /\ B!Consider(b)

Vars == <<left, right, leftDecisions, rightDecisions>>
Spec == Init /\ [][Next \/ (Len(left) = Depth /\ UNCHANGED Vars)]_Vars

SameView == /\ Len(left) = Len(right)
            /\ \A i \in DOMAIN left : Observe(left[i]) = Observe(right[i])
Sufficient == leftDecisions = rightDecisions
=============================================================================
