-------------------------- MODULE CheckCIProtocol ---------------------------
EXTENDS CIProtocol, FiniteSets, Naturals
Models == <<"models">>
Others == {<<"files">>, <<"repository">>, <<"native">>, <<"message", "A">>}
Cases == {"pass", "fail", "omitted", "duplicate", "repeat", "noExit", "exitFailure", "emptySuite",
          "skipped", "conflict", "unlinked", "failAndMiss", "retry", "mixedRuns",
          "newCandidate", "newInputs", "newMessage", "incompleteHistory",
          "extra", "extraFailure", "split", "missingExit", "secondExitFails"}

\* All subjects have one observation except the suite with two cases and
\* one or two process exits. Changing one suite leaves the other attempts intact.
Plan(s, changed) ==
    LET extra == changed /\ s = "newMessage"
        checks == Others \cup {Models} \cup (IF extra THEN {<<"message", "B">>} ELSE {})
    IN [candidate |-> IF changed /\ s = "newCandidate" THEN "next" ELSE "merge",
        commits |-> IF extra THEN {"A", "B"} ELSE {"A"},
        complete |-> ~(changed /\ s = "incompleteHistory"),
        identified |-> checks,
        inputs |-> [c \in checks |->
            IF changed /\ s = "newInputs" /\ c = Models THEN "new" ELSE "original"],
        attempts |-> [c \in checks |->
            IF changed /\ s \in {"retry", "mixedRuns"} /\ c = Models
            THEN <<"second", 1>> ELSE <<"first", 1>>],
        exits |-> [c \in checks |->
            IF c # Models THEN {}
            ELSE IF s \in {"split", "missingExit", "secondExitFails"} THEN {"exit", "exit2"}
            ELSE {"exit"}],
        work |-> [c \in checks |->
            IF c # Models THEN {"whole"} ELSE IF s = "emptySuite" THEN {} ELSE {"x", "y"}]]
First(s) == Plan(s, FALSE)
Later(s) == Plan(s, TRUE)

Event(plan, c, i) ==
    [subject |-> Subject(plan, c), item |-> i, located |-> TRUE,
     outcome |-> "passed", source |-> "worker"]
Suite(s) ==
    LET x == Event(First(s), Models, "x")
        y == Event(First(s), Models, "y")
        exit == Event(First(s), Models, "exit")
        second == Event(First(s), Models, "exit2")
        extra == Event(First(s), Models, "z")
        failed == [x EXCEPT !.outcome = "failed"]
        copy == [x EXCEPT !.source = "another"]
    IN CASE s \in {"fail", "retry"} -> {failed, y, exit}
         [] s = "failAndMiss" -> {failed, exit}
         [] s = "omitted" -> {x, exit}
         [] s = "duplicate" -> {x, copy, exit}
         [] s = "repeat" -> {x, y, copy, exit}
         [] s = "extra" -> {x, y, exit, extra}
         [] s = "extraFailure" -> {x, y, exit, [extra EXCEPT !.outcome = "failed"]}
         [] s = "split" -> {x, y, exit, second}
         [] s = "secondExitFails" -> {x, y, exit, [second EXCEPT !.outcome = "failed"]}
         [] s = "noExit" -> {x, y}
         [] s = "emptySuite" -> {exit}
         [] s = "exitFailure" -> {x, y, [exit EXCEPT !.outcome = "failed"]}
         [] s = "skipped" -> {x, [y EXCEPT !.outcome = "skipped"], exit}
         [] s = "conflict" -> {x, failed, y, exit}
         [] s = "unlinked" -> {x, [failed EXCEPT !.located = FALSE], y, exit}
         [] OTHER -> {x, y, exit}
Arrivals(s, plan) ==
    LET fresh == IF plan = First(s) THEN {}
                 ELSE CASE s = "retry" -> {"x", "y", "exit"}
                        [] s = "mixedRuns" -> {"x", "exit"}
                        [] OTHER -> {}
    IN {Event(First(s), c, "whole") : c \in Others} \cup Suite(s)
       \cup {Event(plan, Models, i) : i \in fresh}

\* Supply the L2 assessment with expected whole-check facts, independently
\* of event order, partition matching and the implementation of Summary.
Changed == live # First(scenario)
Failed(c) ==
    c = Models /\ (scenario \in {"fail", "exitFailure", "conflict", "failAndMiss",
                                "extraFailure", "secondExitFails"}
                   \/ (scenario = "retry" /\ ~Changed))
Gap(c) ==
    \/ Changed /\ scenario = "newCandidate"
    \/ c = <<"message", "B">>
    \/ /\ c = Models
       /\ \/ scenario \in {"omitted", "duplicate", "noExit", "emptySuite", "skipped",
                            "conflict", "unlinked", "failAndMiss", "extra", "extraFailure", "missingExit"}
          \/ Changed /\ scenario \in {"mixedRuns", "newInputs"}
ExpectedReport(c) ==
    [subject |-> Subject(live, c), located |-> TRUE, complete |-> ~Gap(c),
     outcome |-> IF Failed(c) THEN "failed" ELSE "passed"]
Expected == Assess(live, {ExpectedReport(c) : c \in Required(live.commits)})

WaitForReports == prepared = <<>> \/ prepared[1] # live \/ Pending = {}
ExactResult == published = <<>> \/ published = <<live, Expected>>
Commit == published = <<>> /\ published' = <<live, Expected>> /\ UNCHANGED <<scenario, live>>
Update ==
    /\ published = <<>> /\ ~Changed /\ live' = Later(scenario)
    /\ UNCHANGED <<scenario, published>>
Refines == [][Commit \/ Update]_<<scenario, live, published>>
Completion == <>(published # <<>>)

\* One fault per configuration.
CountResults(work, exits, records) ==
    /\ work # {}
    /\ Cardinality(records) >= Cardinality(work \cup exits)
    /\ \A r \in records : r.located /\ r.outcome \in {"passed", "failed"}
AcceptAnyExit(work, exits, records) ==
    /\ work # {}
    /\ \A i \in work : Conclusive(ItemResults(records, i))
    /\ exits = {} \/ \E e \in exits : Conclusive(ItemResults(records, e))
IgnoreUnexpected(items, records) == TRUE
IgnoreExit(work, exits, records) ==
    work # {} /\ \A i \in work : Conclusive(ItemResults(records, i))
AllowEmpty(work, exits, records) ==
    \A i \in work \cup exits : Conclusive(ItemResults(records, i))
SameNumber(t, r) == Matches(t, [r EXCEPT !.subject.attempt[1] = t.attempt[1]])
IgnorePending(pending) == TRUE
UseStale(selected, actual) == TRUE
Stall == UNCHANGED vars
=============================================================================
