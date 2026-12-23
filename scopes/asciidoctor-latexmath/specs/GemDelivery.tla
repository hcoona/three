--------------------------- MODULE GemDelivery ----------------------------
EXTENDS Naturals

\* GEM-001..003. The original precedes inspection and installation.
\* Any order of the examples is allowed; discovery cannot drop a duty.
Checks == {"build", "contents", "consumer"}
VARIABLES profile, sealed, pending, verified, decision
vars == <<profile, sealed, pending, verified, decision>>
Cases == {"clean", "no-consumer", "source", "incomplete", "replaced", "different-build"}
Required(found) == Checks
SameFile(before, after) == before = "original" /\ after = "original"
Isolated(loaded) == loaded = "installed"

Init ==
    /\ profile \in Cases /\ sealed = FALSE /\ pending = {}
    /\ verified = {} /\ decision = "waiting"

Build ==
    /\ ~sealed
    /\ sealed' = TRUE
    /\ pending' = IF profile = "no-consumer" THEN Checks \ {"consumer"} ELSE Checks
    /\ UNCHANGED <<profile, verified, decision>>

Check ==
    /\ sealed /\ pending # {}
    /\ \E duty \in pending :
       LET after == IF duty = "contents" /\ profile = "replaced" THEN "other" ELSE "original"
           loaded == IF profile = "source" THEN "checkout" ELSE "installed"
           valid == /\ SameFile("original", after)
                    /\ CASE duty = "contents" -> profile # "incomplete"
                         [] duty = "build" -> profile # "different-build"
                         [] OTHER -> Isolated(loaded)
       IN /\ pending' = pending \ {duty}
          /\ verified' = IF valid THEN verified \cup {duty} ELSE verified
    /\ UNCHANGED <<profile, sealed, decision>>

Close ==
    /\ sealed /\ pending = {} /\ decision = "waiting"
    /\ decision' = IF verified = Required(verified) THEN "pass" ELSE "reject"
    /\ UNCHANGED <<profile, sealed, pending, verified>>
Done == decision # "waiting"
Next == Build \/ Check \/ Close \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
Exact == Done => (decision = "pass") = (profile = "clean")
Progress == <>Done

FromObserved(found) == found
AcceptCopy(before, after) == before = "original"
AllowSource(loaded) == TRUE
=============================================================================
