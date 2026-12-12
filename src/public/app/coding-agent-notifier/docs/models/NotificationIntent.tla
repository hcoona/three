------------------------- MODULE NotificationIntent -------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, Sequences

\* A fact describes what happened, independently of what a client can see.
\* Scope identifies an independent conversation in its execution environment.
CONSTANT Facts
VARIABLES history, decisions

Key(f) == <<f.scope, f.kind, f.id>>
Eligible(f) == f.root /\ (f.kind = "question" \/ f.finished)

\* Isolate the path where every earlier positive decision was acknowledged
\* and durably recorded before the next observation. No transport failures.
NewIntent(h, f) ==
    /\ Eligible(f)
    /\ ~\E i \in DOMAIN h : Eligible(h[i]) /\ Key(h[i]) = Key(f)

Init == history = <<>> /\ decisions = <<>>
Consider(f) ==
    /\ history' = Append(history, f)
    /\ decisions' = Append(decisions, NewIntent(history, f))
Next == \E f \in Facts : Consider(f)
Spec == Init /\ [][Next]_<<history, decisions>>
=============================================================================
