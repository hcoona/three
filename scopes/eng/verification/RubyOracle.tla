--------------------------- MODULE RubyOracle -----------------------------
EXTENDS RubySuite, TLC

Refused == {"occupied","candidate","tool","ruby","listing","lock"}
Active == {"good","failure","dry","repeat","partial","pending","outside","filtered",
           "missing","both","interrupted","lost","name","stream"}
Cases == Refused \cup Active \cup {"launch"}
Ticket == [known |-> TRUE, attempt |-> "current", candidate |-> "commit",
           inputs |-> <<"ruby","bundle","eng","project","selection">>]
A == [slot |-> "first"]
B == [slot |-> "second"]
Example(k) ==
    [request |-> Ticket, subject |-> IF k = "candidate"
        THEN [Ticket EXCEPT !.candidate = "other"] ELSE Ticket,
     fresh |-> k # "occupied", verified |-> k \notin {"tool","ruby","listing","lock"},
     launch |-> k # "launch", selected |-> {"first","second"},
     executed |-> CASE k = "dry" -> <<>>
                    [] k = "repeat" -> <<A,B,A>>
                    [] k = "partial" -> <<B>>
                    [] OTHER -> <<B,A>>,
     drained |-> k # "stream", exited |-> k # "interrupted",
     received |-> k # "lost", failure |-> k \in {"failure","outside","both","interrupted","lost"},
     report |-> k \notin {"missing","both","pending","filtered","name","outside"}]

Exact ==
    /\ phase = "running" => profile \in Active
    /\ Done => /\ (profile \in Active => seen = Channels)
               /\ answer = <<profile \in Active,
                    profile \in {"failure","outside","both","interrupted","lost"},
                    profile \in {"good","failure"}>>
Eventually == <>Done
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF Done THEN PrintT(<<profile,Bit(answer[1]),Bit(answer[2]),Bit(answer[3])>>) ELSE TRUE
IgnoreAttendance(r) == TRUE
SameSet(r) == {r.executed[i].slot : i \in DOMAIN r.executed} = r.selected
Reuse(r) == Identity(r.request,r) /\ r.verified
Forget(r) == r.failure /\ r.report
===========================================================================
