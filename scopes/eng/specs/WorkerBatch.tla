---------------------------- MODULE WorkerBatch ----------------------------
EXTENDS WorkerHandoff, Naturals

\* ENG-010/017. The split shared project; a smaller serial project has
\* no overlapping pair. Both waves observe loss as well as success.
CONSTANTS Scenarios, Observation(_, _)
VARIABLES scenario, bound, running, finished, steps, answer
vars == <<scenario, bound, running, finished, steps, answer>>
FirstWave == {"regular","independent"}
\* Default. The admitted companion instance adds one non-CLI slot.
SecondWave == {"models"}
Slots == FirstWave \cup SecondWave
Start ==
    /\ scenario \in Scenarios
    /\ bound = FALSE /\ running = {} /\ finished = {}
    /\ steps = [w \in Slots |-> 0] /\ answer = <<>>

Seal ==
    /\ ~bound /\ bound' = TRUE
    /\ UNCHANGED <<scenario,running,finished,steps,answer>>

Ordered(w, done) == w \in FirstWave \/ FirstWave \subseteq done
Dispatch(w) ==
    /\ bound /\ answer = <<>> /\ w \notin running \cup finished
    /\ Ordered(w, finished)
    /\ running' = running \cup {w}
    /\ UNCHANGED <<scenario,bound,finished,steps,answer>>

\* Observe actual collection, bound phases, finish or its absence, OS exit
\* and drained output. On a missing launch all five observations are gaps.
Advance(w) ==
    /\ w \in running /\ steps[w] < 5
    /\ steps' = [steps EXCEPT ![w] = @ + 1]
    /\ UNCHANGED <<scenario,bound,running,finished,answer>>
Observed(w) == steps[w] = 5
Close(w) ==
    /\ w \in running /\ Observed(w)
    /\ running' = running \ {w} /\ finished' = finished \cup {w}
    /\ UNCHANGED <<scenario,bound,steps,answer>>

Closed(done) == done = Slots
MatchesInvocation(row) == row.bound
NeedsFinish(row) == row.closed
Evidence(w) ==
    LET r == Observation(scenario,w)
    IN Terminal([r EXCEPT !.bound = MatchesInvocation(r), !.closed = NeedsFinish(r)])
       /\ r.drained /\ r.complete
Failures == {w \in Slots : Observation(scenario,w).failure}
Gaps == {w \in Slots : ~Evidence(w)}
Publish ==
    /\ bound /\ answer = <<>> /\ Closed(finished)
    /\ answer' = <<Failures,Gaps,Success(TRUE,Failures,Gaps)>>
    /\ UNCHANGED <<scenario,bound,running,finished,steps>>
Done == answer # <<>>
Next == Seal \/ (\E w \in Slots : Dispatch(w) \/ Advance(w) \/ Close(w))
        \/ Publish \/ (Done /\ UNCHANGED vars)
Spec == Start /\ [][Next]_vars /\ WF_vars(Next)
=============================================================================
