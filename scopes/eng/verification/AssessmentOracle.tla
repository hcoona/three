------------------------ MODULE AssessmentOracle --------------------------
EXTENDS AttemptVerdict, TLC

Cases == {"pass","failure","missing","skipped","repeat","conflict","extra",
          "extraFailure","noExit","badExit","badAndMissing","noMessage",
          "history","noPlan","lostSelection","stale","receipt","manual","unlinked"}
Unknown == {"history","noPlan","lostSelection"}
Failing == {"failure","conflict","extraFailure","badExit","badAndMissing"}
CompleteCases == {"pass","repeat","failure","badExit"}
Suite == <<"repository">>
Message == <<"message","A">>
One(s) ==
    LET checks == Required({"A"})
    IN [candidate |-> "merge", commits |-> {"A"}, complete |-> s \notin Unknown,
        attempts |-> [c \in checks |-> "current"], identified |-> checks,
        inputs |-> [c \in checks |-> "sealed"],
        work |-> [c \in checks |-> IF c = Suite THEN {"a","b"} ELSE {"whole"}],
        exits |-> [c \in checks |-> IF c = Suite THEN {"exit"} ELSE {}]]
Event(r,c,item) ==
    [subject |-> Subject(r,c), item |-> item, outcome |-> "passed",
     located |-> TRUE, source |-> "first"]
Arrivals(s,r) ==
    LET a == Event(r,Suite,"a")
        b == Event(r,Suite,"b")
        fail == [a EXCEPT !.outcome = "failed"]
        exit == Event(r,Suite,"exit")
        extra == Event(r,Suite,"extra")
        omitted == CASE s = "noMessage" -> {Message}
                     [] s = "receipt" -> {<<"native">>}
                     [] s = "manual" -> {<<"files">>}
                     [] OTHER -> {}
        others == Required(r.commits) \ ({Suite} \cup omitted)
        rows == CASE s = "failure" -> {fail,b,exit}
                  [] s \in {"missing","lostSelection"} -> {a,exit}
                  [] s = "skipped" -> {a,[b EXCEPT !.outcome = "skipped"],exit}
                  [] s = "repeat" -> {a,b,[a EXCEPT !.source = "again"],exit}
                  [] s = "conflict" -> {a,b,fail,exit}
                  [] s = "extra" -> {a,b,exit,extra}
                  [] s = "extraFailure" -> {a,b,exit,[extra EXCEPT !.outcome = "failed"]}
                  [] s = "noExit" -> {a,b}
                  [] s = "badExit" -> {a,b,[exit EXCEPT !.outcome = "failed"]}
                  [] s = "badAndMissing" -> {fail,exit}
                  [] s = "stale" -> {a,[b EXCEPT !.subject.attempt = "old"],exit}
                  [] s = "unlinked" -> {[a EXCEPT !.located = FALSE],b,exit}
                  [] OTHER -> {a,b,exit}
    IN rows \cup {Event(r,c,"whole") : c \in others}
ExactVerdict ==
    published # <<>> =>
        published[2] = <<scenario \notin Unknown, scenario \in {"pass","repeat"},
                          scenario \in Failing, scenario \notin CompleteCases>>
NoEarlyVerdict == prepared = <<>> \/ Pending = {}
Progress == <>(published # <<>>)
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF published = <<>> THEN TRUE ELSE
    LET result == published[2]
    IN PrintT(<<scenario,Bit(result[1]),Bit(result[2]),Bit(result[3]),Bit(result[4])>>)
AlwaysKnown(r) == TRUE
DropFailure(s) == IF s.complete THEN s ELSE [s EXCEPT !.outcome = "inconclusive"]
OnlyCases(work,exits,records) == \A i \in work : Conclusive(ItemResults(records,i))
AllowExtra(items,records) == TRUE
TrustAttempt(wanted,r) == wanted.check = r.subject.check
===========================================================================
