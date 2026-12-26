----------------------- MODULE CompanionVerdict ----------------------------
EXTENDS AttemptVerdict, TLC

\* ENG-013/017. Even if all model cases are known and observed, three
\* model processes owe distinct exits. Other checks are complete.
Cases == {"ok","missing","failed","both"}
Models == <<"models">>
Exits == {"modelsExit","independentExit","companionExit"}
Job(s) ==
    LET checks == Required({})
    IN [candidate |-> "merge", commits |-> {}, complete |-> TRUE,
        attempts |-> [c \in checks |-> "one"], identified |-> checks,
        inputs |-> [c \in checks |-> "current"],
        work |-> [c \in checks |-> IF c = Models THEN {"a","b","c"} ELSE {"whole"}],
        exits |-> [c \in checks |-> IF c = Models THEN Exits ELSE {}]]
Event(r,c,i,bad) == [subject |-> Subject(r,c), item |-> i, located |-> TRUE,
                     outcome |-> IF i \in bad THEN "failed" ELSE "passed"]
Arrivals(s,r) ==
    LET missing == IF s \in {"missing","both"} THEN {"companionExit"} ELSE {}
        bad == CASE s = "failed" -> {"companionExit"}
                 [] s = "both" -> {"modelsExit"}
                 [] OTHER -> {}
    IN {Event(r,c,"whole",{}) : c \in Required({}) \ {Models}}
        \cup {Event(r,Models,i,bad) : i \in {"a","b","c"} \cup (Exits \ missing)}
ExactExits ==
    published # <<>> => published[2] =
        <<TRUE, scenario = "ok", scenario \in {"failed","both"}, scenario \in {"missing","both"}>>
Progress == <>(published # <<>>)
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF published = <<>> THEN TRUE ELSE
    LET v == published[2] IN PrintT(<<scenario,Bit(v[1]),Bit(v[2]),Bit(v[3]),Bit(v[4])>>)
OmitPeer(work,exits,records) ==
    \A i \in work \cup (exits \ {"companionExit"}) : Conclusive(ItemResults(records,i))
=============================================================================
