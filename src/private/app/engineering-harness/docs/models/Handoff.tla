-------------------------- MODULE Handoff --------------------------
\* SPDX-FileCopyrightText: 2026 Shuai Zhang
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Advisory

\* One journey, up to two stable attempts and one change of snapshot.
\* An unannounced action can start at any point without writing a receipt.
CONSTANT View
VARIABLES journey, input, points, pair
vars == <<history, saved, journey, input, points, pair>>

Point == [runs |-> Len(history), snapshot |-> input,
          advice |-> Read(journey, input),
          resume |-> Remind(journey, input, "resume"),
          unmarked |-> Remind(journey, input, "other")]

Start ==
    /\ Init /\ journey \in Journeys /\ input = "A"
    /\ points = <<Point>> /\ pair = <<>>

Advance ==
    /\ \/ /\ input = "A" /\ input' = "B" /\ UNCHANGED <<history, saved>>
       \/ /\ \E r \in {"match", "gap", "conflict"} :
                 Attempt([journey |-> journey, before |-> input,
                          after |-> input, result |-> r])
          /\ UNCHANGED input
    /\ UNCHANGED <<journey, pair>>
    /\ points' = Append(points, Point')

Questions == {"clarify", "permission", "choose"}
Writes == {"format", "implement"}
Uses == [kind : Questions \cup Writes, at : DOMAIN points,
         sampled : DOMAIN points, related : IF View = "scope" THEN BOOLEAN ELSE {TRUE}]
RequiresResult(u) == u.kind \in {"choose", "implement"}

\* Judge the actual prefix, not the receipt left at the end. Attention
\* means surface a gap or conflict, never deny an action or grant approval.
Match(p) ==
    /\ p.runs > 0
    /\ history[p.runs].result = "match"
    /\ history[p.runs].after = p.snapshot
Attention(u) == RequiresResult(u) /\ ~(u.related /\ Match(points[u.at]))

\* sampled is when the observer reads; at is when the action starts.
Allowed(u) ==
    LET p == points[u.sampled]
        timely == u.sampled = u.at
    IN CASE View = "atUse" -> timely
         [] View = "late" -> u.kind = "choose" /\ u.sampled = Len(points)
         [] View = "early" -> u.kind = "implement" /\ u.sampled <= u.at
                                /\ p.advice = "Current"
         [] View = "question" -> timely /\ u.kind \in Questions
         [] View = "write" -> timely /\ u.kind \in Writes
         [] View = "scope" -> timely /\ p.advice = "Current"

\* At a recognized boundary only the purpose bit and advice are needed.
\* The alternatives even get the exact read position on the shared trace.
Observe(u) ==
    LET p == points[u.sampled]
    IN CASE View = "atUse" -> <<RequiresResult(u), p.advice>>
         [] View \in {"question", "write"} ->
                <<View, u.sampled, p.advice, p.resume, p.unmarked>>
         [] OTHER -> <<u.kind, u.sampled, p.advice>>

Compare ==
    \* Look for timing failures even on traces that end in a match.
    \* This restriction on witnesses is not an input to the early observer.
    /\ (View \in {"early", "late"} => points[Len(points)].advice = "Current")
    /\ \E a, b \in {u \in Uses : Allowed(u)} :
           Observe(a) = Observe(b) /\ pair' = <<a, b>>
    /\ UNCHANGED <<history, saved, journey, input, points>>

Step == \/ pair = <<>> /\ (Advance \/ Compare)
        \/ UNCHANGED vars
HandoffSpec == Start /\ [][Step]_vars

AtUse == \A i \in DOMAIN points : (points[i].advice = "Current") = Match(points[i])
Sufficient == pair = <<>> \/ Attention(pair[1]) = Attention(pair[2])
=====================================================================
