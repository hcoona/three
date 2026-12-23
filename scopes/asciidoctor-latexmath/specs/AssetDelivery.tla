-------------------------- MODULE AssetDelivery ---------------------------
EXTENDS Sequences, Naturals

\* One SVG or PNG in a document, then a fresh request after a stale write.
VARIABLES layout, format, keep, missing, phase, debug, reader, target, calls, history
vars == <<layout, format, keep, missing, phase, debug, reader, target, calls, history>>
Location(where) == IF where = "redirect" THEN "other" ELSE where
Retain(enabled, failed) == IF ~enabled THEN "none" ELSE IF failed THEN "text" ELSE "all"
Replace(old, enabled) == old
Allow(failed) == ~failed

Init ==
    /\ layout \in {"base", "site", "redirect"} /\ format \in {"svg", "png"}
    /\ keep \in BOOLEAN /\ missing \in BOOLEAN
    /\ phase = "compile" /\ debug = "none" /\ reader = "old"
    /\ target = "stale" /\ calls = 0 /\ history = <<>>

Compile ==
    /\ phase = "compile" /\ phase' = "choose" /\ calls' = calls + 1
    /\ UNCHANGED <<layout, format, keep, missing, debug, reader, target, history>>

Choose ==
    /\ phase = "choose" /\ phase' = "commit"
    /\ calls' = IF missing THEN calls ELSE calls + 1
    /\ debug' = Retain(keep, missing) /\ reader' = Replace(reader, keep)
    /\ UNCHANGED <<layout, format, keep, missing, target, history>>

Commit ==
    /\ phase \in {"commit", "hit"}
    /\ target = "stale"
    /\ target' = IF Allow(missing) THEN Location(layout) ELSE target
    /\ history' = Append(history, <<calls, target', debug, reader>>)
    /\ phase' = IF missing \/ phase = "hit" THEN "done" ELSE "change"
    /\ UNCHANGED <<layout, format, keep, missing, debug, reader, calls>>

Change ==
    /\ phase = "change" /\ phase' = "hit" /\ target' = "stale"
    /\ calls' = 0 /\ debug' = "none"
    /\ UNCHANGED <<layout, format, keep, missing, reader, history>>

Done == phase = "done"
Next == Compile \/ Choose \/ Commit \/ Change \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
=============================================================================
