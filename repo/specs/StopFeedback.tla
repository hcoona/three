------------------------- MODULE StopFeedback -----------------------------
EXTENDS CompletionEvidence, Sequences, Naturals

\* PLATFORM-011. One host/session/worktree. Events include any forced
\* continuation. No assumption that a host will display or obey a reply.
CONSTANTS Histories, Events(_)
VARIABLES scenario, position, anchor, noticed, turns, replies
state == <<scenario,position,anchor,noticed,turns,replies>>
Init ==
    /\ scenario \in Histories /\ position = 1 /\ anchor = "absent"
    /\ noticed = {} /\ turns = {} /\ replies = <<>>
Done == position > Len(Events(scenario))
event == Events(scenario)[position]
Capture(old,e) == IF old = "absent" /\ e.fresh THEN e.stamp ELSE old
Start ==
    /\ ~Done /\ event.start
    /\ anchor' = Capture(anchor,event) /\ position' = position + 1
    /\ UNCHANGED <<scenario,noticed,turns,replies>>

FirstStop(e) == e.eligible /\ ~e.active
Changed(initial,e) == initial # e.stamp \/ e.explicit
NewState(seen,v) == v \notin seen
NewTurn(seen,t) == t = "" \/ t \notin seen
Respond ==
    /\ ~Done /\ ~event.start
    /\ LET unknown == anchor = "absent" \/ event.stamp = "unknown"
           key == IF unknown THEN "unknown" ELSE event.stamp
           needed == unknown \/ (Changed(anchor,event)
                       /\ ~Quiet(event.matched,event.passed,event.reviewed))
           ask == FirstStop(event) /\ needed /\ NewState(noticed,key)
                     /\ NewTurn(turns,event.turn)
       IN /\ replies' = Append(replies,IF ask THEN 1 ELSE 0)
          /\ noticed' = IF ask THEN noticed \cup {key} ELSE noticed
          /\ turns' = IF ask THEN turns \cup {event.turn} ELSE turns
    /\ position' = position + 1
    /\ UNCHANGED <<scenario,anchor>>
Next == Start \/ Respond \/ (Done /\ UNCHANGED state)
Spec == Init /\ [][Next]_state /\ WF_state(Next)
===========================================================================
