------------------------- MODULE CheckInputProtocol -------------------------
EXTENDS InputProtocol

Submissions == {"selected", "stageAll", "stash", "failedHook", "wrongTree", "wrongParent"}
Reviews == {"same", "append", "edit", "concern", "move", "partial", "unreviewed",
            "noReview", "candidateRules", "wrongBase", "staleReview",
            "newConcern", "unconfirmed", "unresolved", "brokenReference",
            "rulesOnly", "skipRules", "hiddenInput", "partialDiff", "wrongCandidate",
            "selfReview", "missedRuleChange", "missedInput", "withCode", "missedCode"}
Cases == Submissions \cup Reviews

Selection == [branch |-> "main", parent |-> "B", tree |-> "S"]
Prepared(s) ==
    [local |-> TRUE, key |-> Selection, checks |-> s # "failedHook",
     action |-> [known |-> TRUE, moves |-> {}, protected |-> {"note"},
         writes |-> IF s = "stash" THEN {"note"} ELSE {},
         selected |-> {"first"}, submitted |-> IF s = "stageAll" THEN {"both"} ELSE {"first"}],
     prepared |-> [parent |-> IF s = "wrongParent" THEN "P" ELSE "B",
                   tree |-> IF s = "wrongTree" THEN "T" ELSE "S"]]

Before == [note |-> <<"original">>, chat |-> <<"question">>]
Moving(s) == s \in {"move", "brokenReference"}
Subject(s) ==
    [base |-> "B", candidate |-> "C", round |-> "current",
     moves |-> IF Moving(s) THEN {<<"note", "new">>} ELSE {}]
NoInputs == {"same", "noReview", "selfReview", "rulesOnly", "skipRules"}
ChangedCriteria == {"candidateRules", "rulesOnly", "skipRules", "hiddenInput", "missedRuleChange"}
Omitted == {"hiddenInput", "missedInput"}
After(s) ==
    CASE s \in NoInputs -> Before
      [] Moving(s) -> [new |-> Before.note, chat |-> Before.chat]
      [] s \in Omitted -> [Before EXCEPT !.chat = Append(@, "answer")]
      [] s \in {"edit", "unconfirmed"} -> [Before EXCEPT !.note = <<"corrected">>]
      [] OTHER -> [Before EXCEPT !.note = Append(@, "more")]

Assessment(s) ==
    LET key == Subject(s)
        paths == {"note", "new", "chat"}
        code == IF s \in {"same", "noReview", "selfReview", "withCode", "missedCode"}
                THEN {"source"} ELSE {}
        older == [key EXCEPT !.round = "earlier"]
        observed == CASE s = "wrongBase" -> [key EXCEPT !.base = "other"]
                      [] s = "wrongCandidate" -> [key EXCEPT !.candidate = "other"]
                      [] OTHER -> key
    IN [local |-> FALSE, key |-> key,
        diff |-> [key |-> observed, old |-> Before, new |-> After(s), supported |-> paths,
            complete |-> s # "partialDiff", criteria |-> s \in ChangedCriteria, ordinary |-> code,
            references |-> s # "brokenReference"],
        review |-> [trusted |-> s \notin {"unreviewed", "noReview"}, independent |-> s # "selfReview",
            criteriaChecked |-> s \notin {"skipRules", "missedRuleChange"},
            pair |-> IF s = "staleReview" THEN older ELSE key,
            paths |-> CASE s = "partial" -> {"new"}
                        [] s \in Omitted -> {"note"}
                        [] s = "missedCode" -> paths
                        [] OTHER -> paths \cup code,
            concerns |-> IF s \in {"newConcern", "concern", "unresolved"}
                         THEN {"note"} ELSE {}],
        confirmation |-> [trusted |-> s \notin {"unconfirmed", "unresolved"},
            pair |-> IF s = "newConcern" THEN older ELSE key, paths |-> paths]]

Inputs(s) == IF s \in Submissions THEN Prepared(s) ELSE Assessment(s)
ChangesDuring(s) ==
    IF s \in Submissions
    THEN {[Selection EXCEPT !.tree = "new"], [Selection EXCEPT !.parent = "P"],
          [Selection EXCEPT !.branch = "feature"]}
    ELSE LET key == Subject(s)
         IN {[key EXCEPT !.candidate = "next"], [key EXCEPT !.base = "next"],
             [key EXCEPT !.round = "next"],
             [key EXCEPT !.moves = {<<"note", "other">>}]}

\* External observations of one attempt, independent of the phase logic.
Approved == {"selected", "same", "append", "edit", "concern", "move",
             "candidateRules", "rulesOnly", "withCode"}
Expected == request \in Approved /\ live = Inputs(request).key
ExactUse == published = <<>> \/ published = <<Expected>>
SafePreparation ==
    request \in {"stageAll", "stash"} => phase \notin {"check", "inspect", "ready"}
ScopedReview ==
    /\ (request \in {"wrongBase", "wrongCandidate", "partialDiff"}
         => phase \notin {"review", "confirm"})
    /\ (request \in {"hiddenInput", "missedInput", "noReview", "selfReview", "skipRules", "missedRuleChange", "missedCode"}
         => phase # "ready")
    /\ (phase = "confirm" =>
         request \in {"move", "brokenReference", "edit", "unconfirmed", "concern",
                      "newConcern", "unresolved"})

\* Observation and checking steps stutter. A change to the live subject
\* is visible, as is one final boolean response.
Decision == published = <<>> /\ published' = <<Expected>> /\ UNCHANGED <<request, live>>
Drift == published = <<>> /\ live' \in ChangesDuring(request) /\ UNCHANGED <<request, published>>
Refines == [][Decision \/ Drift]_<<request, live, published>>
Completion == <>(published # <<>>)

IgnoreIndex(a, b) ==
    IF "tree" \in DOMAIN a THEN a.branch = b.branch /\ a.parent = b.parent ELSE a = b
IgnoreRound(a, b) ==
    IF "round" \in DOMAIN a THEN [a EXCEPT !.round = b.round] = b ELSE a = b
TrustPrepared(k, p) == p.parent = k.parent
TrustCandidate(k, r) == r.trusted /\ r.pair = k
IgnoreOmission(k, r) == IF r.independent THEN Covered(k, r) \cup {"chat"} ELSE {}
SkipCriteria(diff, r) == TRUE
SkipOrdinary(diff, r) == TRUE
AllowStash(a) == a.submitted = a.selected
ReuseAnswer(k, e) ==
    IF e.trusted /\ [e.pair EXCEPT !.round = k.round] = k THEN e.paths ELSE {}
SkipRecheck(a, b) == TRUE
Stall == UNCHANGED vars
=============================================================================
