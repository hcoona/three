--------------------------- MODULE GemDelivery ----------------------------
EXTENDS Naturals

\* GEM-001..003. The original precedes inspection and installation.
\* Any order of the examples is allowed; discovery cannot drop a duty.
Checks == {"build", "contents", "consumer"}
VARIABLES profile, sealed, pending, verified, snapshot, decision
vars == <<profile, sealed, pending, verified, snapshot, decision>>
Cases == {"clean", "no-consumer", "source", "incomplete", "replaced", "different-build",
          "late-copy", "late-delete", "exit-change", "restored"}
Required(found) == Checks
SameFile(before, after) == before = "original" /\ after = "original"
Isolated(loaded) == loaded = "installed"
UnchangedAtClose(afterSuite, atExit) == afterSuite = "original" /\ atExit = "original"

Init ==
    /\ profile \in Cases /\ sealed = FALSE /\ pending = {}
    /\ verified = {} /\ snapshot = "pending" /\ decision = "waiting"

Build ==
    /\ ~sealed
    /\ sealed' = TRUE
    /\ pending' = IF profile = "no-consumer" THEN Checks \ {"consumer"} ELSE Checks
    /\ UNCHANGED <<profile, verified, snapshot, decision>>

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
    /\ UNCHANGED <<profile, sealed, snapshot, decision>>

\* The package group may not be the last group to run.
FinishSuite ==
    /\ sealed /\ pending = {} /\ snapshot = "pending"
    /\ snapshot' = CASE profile \in {"late-copy", "restored"} -> "other"
                     [] profile = "late-delete" -> "missing"
                     [] OTHER -> "original"
    /\ UNCHANGED <<profile, sealed, pending, verified, decision>>

Close ==
    /\ sealed /\ pending = {} /\ decision = "waiting" /\ snapshot # "pending"
    /\ LET last == CASE profile = "exit-change" -> "other"
                     [] profile = "restored" -> "original"
                     [] OTHER -> snapshot
       IN decision' = IF verified = Required(verified) /\ UnchangedAtClose(snapshot, last)
                      THEN "pass" ELSE "reject"
    /\ UNCHANGED <<profile, sealed, pending, verified, snapshot>>
Done == decision # "waiting"
Next == Build \/ Check \/ FinishSuite \/ Close \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
Exact == Done => (decision = "pass") = (profile = "clean")
Progress == <>Done

FromObserved(found) == found
AcceptCopy(before, after) == before = "original"
AllowSource(loaded) == TRUE
GroupOnly(afterSuite, atExit) == TRUE
SuiteOnly(afterSuite, atExit) == afterSuite = "original"
ExitOnly(afterSuite, atExit) == atExit = "original"
=============================================================================
