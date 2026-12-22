--------------------------- MODULE RequestWindow ---------------------------
EXTENDS Naturals, Sequences

\* FR-031/032. One interactive root, no queued work. All three questions
\* have the same text. Observe every resolution prefix before dispatch.
CONSTANT Fault
ASSUME Fault \in {"none", "kind", "id", "early", "abort"}
VARIABLES answers, pending, stop, completion
vars == <<answers, pending, stop, completion>>
Keys == <<<<"elicitation", 1>>, <<"elicitation", 2>>, <<"user_input", 1>>>>
Requests == DOMAIN Keys
Unanswered == Requests \ {answers[i] : i \in DOMAIN answers}

Init == /\ answers = <<>> /\ pending = Requests
        /\ stop = "open" /\ completion = FALSE

Matches(i, j) ==
    CASE Fault = "kind" -> Keys[i][1] = Keys[j][1]
      [] Fault = "id" -> Keys[i][2] = Keys[j][2]
      [] OTHER -> Keys[i] = Keys[j]

Answer(i) ==
    /\ i \in Unanswered
    /\ answers' = Append(answers, i)
    /\ pending' = {j \in pending : ~Matches(i, j)}
    /\ UNCHANGED <<stop, completion>>

Idle ==
    /\ stop' = "idle"
    /\ completion' = (pending = {} \/ Fault = "early")
    /\ UNCHANGED <<answers, pending>>

Abort ==
    /\ stop' = "aborted"
    /\ pending' = IF Fault = "abort" THEN pending ELSE {}
    /\ UNCHANGED <<answers, completion>>

Advance == /\ stop = "open"
           /\ (Idle \/ Abort \/ \E i \in Requests : Answer(i))
Next == Advance \/ (stop # "open" /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Advance)

ExactPending == pending = IF stop = "aborted" THEN {} ELSE Unanswered
RootReady == completion = (stop = "idle" /\ Unanswered = {})
Settles == <>(stop # "open")
=============================================================================
