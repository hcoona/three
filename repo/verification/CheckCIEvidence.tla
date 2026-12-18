-------------------------- MODULE CheckCIEvidence ---------------------------
EXTENDS CIEvidence

VARIABLES history, focus, example, companion

\* Two incoming commits, only A observed, no history, or a known empty range.
Histories == {"pair", "partial", "unknown", "empty"}
Fixed == {<<"files">>, <<"repository">>, <<"models">>, <<"native">>}
Checks(h) ==
    CASE h = "pair" -> Fixed \cup {<<"message", "A">>, <<"message", "B">>}
      [] h = "partial" -> Fixed \cup {<<"message", "A">>}
      [] OTHER -> Fixed
Scope ==
    [candidate |-> "merge", complete |-> history \in {"empty", "pair"},
     commits |-> CASE history = "pair" -> {"A", "B"}
                   [] history = "partial" -> {"A"}
                   [] OTHER -> {},
     inputs |-> [c \in Checks(history) |-> "current"],
     attempts |-> [c \in Checks(history) |-> IF c = focus THEN 2 ELSE 1],
     identified |-> IF example = "unknownInputs" THEN Checks(history) \ {focus}
                    ELSE Checks(history)]

Examples == {"passed", "failed", "missing", "skipped", "cancelled", "inconclusive",
             "head", "oldInputs", "unknownInputs", "unlinked", "otherCheck",
             "pendingRetry", "retryPassed", "retryFailed", "conflict", "priorFailure",
             "partialPass", "partialFailure", "unlinkedConflict"}
Companions == {"passed", "failed", "missing"}
Other == IF focus = <<"files">> THEN <<"models">> ELSE <<"files">>

Report(c, status) ==
    [subject |-> [candidate |-> "merge", check |-> c, inputs |-> "current",
                  attempt |-> IF c = focus THEN 2 ELSE 1,
                  known |-> ~(c = focus /\ example = "unknownInputs")],
     outcome |-> status, located |-> TRUE, complete |-> TRUE]
Observed(c, status) == IF status = "missing" THEN {} ELSE {Report(c, status)}
Sample ==
    LET pass == Report(focus, "passed")
        fail == Report(focus, "failed")
        previous == [pass EXCEPT !.subject.attempt = 1]
    IN CASE example = "head" -> {[pass EXCEPT !.subject.candidate = "B"]}
         [] example = "oldInputs" -> {[pass EXCEPT !.subject.inputs = "old"]}
         [] example = "unknownInputs" -> {pass}
         [] example = "unlinked" -> {[pass EXCEPT !.located = FALSE]}
         [] example = "unlinkedConflict" -> {pass, [fail EXCEPT !.located = FALSE]}
         [] example = "partialPass" -> {[pass EXCEPT !.complete = FALSE]}
         [] example = "partialFailure" -> {[fail EXCEPT !.complete = FALSE]}
         [] example = "otherCheck" -> {[pass EXCEPT !.subject.check = <<"extra">>]}
         [] example = "pendingRetry" -> {previous}
         [] example = "retryPassed" -> {pass, [previous EXCEPT !.outcome = "failed"]}
         [] example = "retryFailed" -> {fail, previous}
         [] example = "conflict" -> {pass, fail}
         [] example = "priorFailure" -> {[previous EXCEPT !.outcome = "failed"]}
         [] OTHER -> Observed(focus, example)
Reports ==
    {Report(c, "passed") : c \in Checks(history) \ {focus, Other}}
    \cup Observed(Other, companion) \cup Sample

\* Specify the expected observations by case independently of record matching.
Answer == Assess(Scope, Reports)
FullScope == Required(Scope.commits) = Checks(history)
CurrentEvidence ==
    Outcomes(Subject(Scope, focus), Reports) =
        CASE example \in {"passed", "retryPassed"} -> {"passed"}
          [] example \in {"failed", "retryFailed"} -> {"failed"}
          [] example = "conflict" -> {"passed", "failed"}
          [] example \in {"partialPass", "unlinked"} -> {"inconclusive"}
          [] example = "partialFailure" -> {"failed", "inconclusive"}
          [] example = "unlinkedConflict" -> {"passed", "inconclusive"}
          [] example \in {"skipped", "cancelled", "inconclusive"} -> {example}
          [] OTHER -> {}

Listed(c, condition) == IF condition THEN {c} ELSE {}
Verdict ==
    LET ok == example \in {"passed", "retryPassed"}
        bad == example \in {"failed", "retryFailed"}
        known == history \in {"pair", "empty"}
    IN Answer =
        [passed |-> known /\ ok /\ companion = "passed", scopeKnown |-> known,
         failures |-> Listed(focus, bad \/ example \in {"conflict", "partialFailure"})
                      \cup Listed(Other, companion = "failed"),
         gaps |-> Listed(focus, ~ok /\ ~bad) \cup Listed(Other, companion = "missing")]

Init ==
    /\ history = "empty" /\ focus = <<"files">>
    /\ example = "passed" /\ companion = "passed"
Next ==
    \/ /\ history' \in Histories /\ focus' \in Checks(history')
       /\ UNCHANGED <<example, companion>>
    \/ /\ example' \in Examples /\ UNCHANGED <<history, focus, companion>>
    \/ /\ companion' \in Companions /\ UNCHANGED <<history, focus, example>>

\* Deliberate faults, each selected by a separate TLC configuration.
OmitMessages(commits) == Fixed
UseHead(t, r) == t.known /\ t = [r.subject EXCEPT !.candidate = t.candidate]
IgnoreCheck(t, r) == t.known /\ t = [r.subject EXCEPT !.check = t.check]
IgnoreInputs(t, r) == t.known /\ t = [r.subject EXCEPT !.inputs = t.inputs]
ReuseAttempt(t, r) == t.known /\ t = [r.subject EXCEPT !.attempt = t.attempt]
UseUnknown(t, r) == t = r.subject
TrustSummary(r) == Verified(r)
TrustSubset(r) == {r.outcome}
AcceptPartial(complete, failures, gaps) == failures = {} /\ gaps = {}
SkipIsPass(results) == results \in {{"passed"}, {"failed"}, {"skipped"}}
HideConflict(results) == "passed" \in results \/ results = {"failed"}
=============================================================================
