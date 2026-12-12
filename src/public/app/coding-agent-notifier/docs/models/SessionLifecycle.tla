-------------------- MODULE SessionLifecycle --------------------
\* SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

EXTENDS Naturals, Sequences

CONSTANT Fault
ASSUME Fault \in {"none", "queue", "nonce", "pending", "child", "autopilot"}
VARIABLES s, history, decisions

Summary == INSTANCE SummaryHandoff
Vars == <<s, history, decisions>>
Facts == [scope : {1}, kind : {"question", "completion"}, id : 1..2,
          root : BOOLEAN, finished : BOOLEAN]
Intent == INSTANCE NotificationIntent
RefinesIntent == Intent!Spec

\* One root question per turn in this fixture. CLI and Local use different
\* evidence for readiness. A CLI task gate models autopilot.
Begin(t, mode) ==
    [turn |-> t, mode |-> mode, open |-> TRUE, queued |-> FALSE,
     task |-> FALSE, request |-> "none", summary |-> Summary!Empty,
     pending |-> mode = "local", result |-> "none"]
Modes == {"local", "interactive", "autopilot"}
Init ==
    /\ s \in {Begin(1, m) : m \in Modes}
    /\ history = <<>> /\ decisions = <<>>

Internal(next) == s' = next /\ UNCHANGED <<history, decisions>>
Collect ==
    \/ /\ s.mode # "local"
       /\ Internal([s EXCEPT !.queued = ~@])
    \/ /\ s.mode = "autopilot"
       /\ Internal([s EXCEPT !.task = TRUE])
    \/ /\ s.request = "waiting"
       /\ Internal([s EXCEPT !.request = "answered"])
    \/ \E payload \in Summary!Possible(s.turn) :
           Internal([s EXCEPT !.summary = payload, !.pending = FALSE])
    \/ Internal([s EXCEPT !.open = FALSE, !.result = "aborted"])

\* The abstract truth is independent of the implementation guard.
Finished == /\ ~s.queued /\ s.request # "waiting"
            /\ (s.mode # "autopilot" \/ s.task)
Record(kind, root, accept) ==
    /\ history' = Append(history, [scope |-> 1, kind |-> kind, id |-> s.turn,
                                  root |-> root, finished |-> Finished])
    /\ decisions' = Append(decisions, accept)

Ask(root) ==
    /\ s.request = "none"
    /\ Record("question", root, root \/ Fault = "child")
    /\ s' = IF root THEN [s EXCEPT !.request = "waiting"] ELSE s

Resolution == Summary!Resolve(s.turn, s.summary, s.pending /\ Fault # "pending", Fault # "nonce")
Ready == /\ s.request # "waiting" /\ (~s.queued \/ Fault = "queue")
         /\ (s.mode # "autopilot" \/ s.task \/ Fault = "autopilot")
Stop(root) ==
    LET publish == root /\ Ready
    IN  /\ ~publish \/ Resolution # "wait"
        /\ Record("completion", root, publish)
        /\ s' = IF publish THEN [s EXCEPT !.open = FALSE, !.result = Resolution] ELSE s

Next ==
    \/ /\ s.open
       /\ \/ Collect
          \/ /\ Len(history) < 3
             /\ \E root \in BOOLEAN : Ask(root) \/ Stop(root)
    \/ /\ ~s.open /\ s.turn = 1
       /\ Internal(Begin(2, s.mode))
    \/ UNCHANGED Vars
Spec == Init /\ [][Next]_Vars

Assigned == s.result = "summary" => s.summary = Summary!Summary(s.turn, s.turn, TRUE)
NoPrematureFallback == s.result = "fallback" => ~s.pending
NoSecondResult == ~(s.turn = 2 /\ s.result = "summary"
                    /\ \E i \in DOMAIN history :
                        history[i].kind = "completion" /\ history[i].id = 1 /\ decisions[i])
=============================================================================
