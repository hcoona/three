--------------------------- MODULE Reconcile ---------------------------
EXTENDS Naturals, FiniteSets

\* DDNS-001. Two distinct owners after a successful IPv4 discovery.
\* Each page has one record. Other stands for a non-conflicting TXT.
Owners == 1..2
Profiles == {"missing", "stale", "current", "alias", "duplicate",
             "proxy", "pageError", "writeError", "zoneError"}
Failures == {"blocked", "denied"}
Terminal == Failures \cup {"created", "updated", "unchanged"}

VARIABLES profile, phase, seen, code
vars == <<profile, phase, seen, code>>
Init ==
    /\ profile \in [Owners -> Profiles]
    /\ phase = [i \in Owners |-> "zone"]
    /\ seen = [i \in Owners |-> {}]
    /\ code = 2

First(p) == CASE p \in {"stale", "duplicate", "pageError"} -> "old"
              [] p = "current" -> "match"
              [] p = "proxy" -> "proxied"
              [] OTHER -> "other"
Last(p) == CASE p = "duplicate" -> "match"
             [] p = "alias" -> "cname"
             [] p = "pageError" -> "error"
             [] OTHER -> "other"
ReadLast(p) == Last(p)

Decide(records) ==
    LET matches == records \cap {"old", "match", "proxied"}
    IN CASE "cname" \in records \/ "proxied" \in records
             \/ Cardinality(matches) > 1 -> "blocked"
         [] OTHER -> IF matches = {} THEN "post"
                     ELSE IF "match" \in matches THEN "unchanged" ELSE "put"

Advance(i) ==
    LET s == phase[i]
        p == profile[i]
        result == CASE s = "zone" -> IF p = "zoneError" THEN "blocked" ELSE "first"
                    [] s = "first" -> "last"
                    [] s = "last" -> IF ReadLast(p) = "error" THEN "blocked" ELSE "ready"
                    [] s = "ready" -> Decide(seen[i])
                    [] s = "post" -> IF p = "writeError" THEN "denied" ELSE "created"
                    [] s = "put" -> "updated"
        add == CASE s = "first" -> {First(p)}
                 [] s = "last" -> {ReadLast(p)}
                 [] OTHER -> {}
    IN /\ s \notin Terminal
       /\ phase' = [phase EXCEPT ![i] = result]
       /\ seen' = [seen EXCEPT ![i] = @ \cup add]
       /\ UNCHANGED <<profile, code>>

AllDone == \A i \in Owners : phase[i] \in Terminal
Failed == \E i \in Owners : phase[i] \in Failures
CanReport == AllDone
HasFailure == Failed
Report ==
    /\ CanReport
    /\ code' = IF HasFailure THEN 1 ELSE 0
    /\ UNCHANGED <<profile, phase, seen>>

Done == code # 2
Next == IF Done THEN UNCHANGED vars ELSE Report \/ (\E i \in Owners : Advance(i))
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

\* Specify the allowed observations independently of page accumulation.
Expected(p) == CASE p = "missing" -> "created"
                 [] p = "stale" -> "updated"
                 [] p = "current" -> "unchanged"
                 [] p = "writeError" -> "denied"
                 [] OTHER -> "blocked"
Conservative ==
    \A i \in Owners :
        /\ (phase[i] = "post" => profile[i] \in {"missing", "writeError"})
        /\ (phase[i] = "put" => profile[i] = "stale")
        /\ (phase[i] \in Terminal => phase[i] = Expected(profile[i]))
Complete == Done => AllDone
ExactExit == Done => code = (IF Failed THEN 1 ELSE 0)
Finishes == <>Done
========================================================================
