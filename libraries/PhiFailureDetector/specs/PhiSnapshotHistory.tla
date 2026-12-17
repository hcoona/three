---- MODULE PhiSnapshotHistory ----
EXTENDS Naturals
CONSTANTS MaxTime, Fault
VARIABLES clock, model, impl, pc, captured, allowed, result
vars == <<clock, model, impl, pc, captured, allowed, result>>

Idle == [monitoring |-> FALSE, last |-> 0, count |-> 0]
Snapshot(s, t) ==
  IF s.monitoring THEN [monitoring |-> TRUE, elapsed |-> t - s.last, count |-> s.count]
  ELSE [monitoring |-> FALSE, elapsed |-> "none", count |-> 0]

Heartbeat(s) ==
  [monitoring |-> TRUE, last |-> clock,
   count |-> IF s.monitoring THEN s.count + 1 ELSE s.count]

Init ==
  /\ clock = 1
  /\ model = [monitoring |-> TRUE, last |-> 1, count |-> 1]
  /\ impl = model
  /\ pc = "idle"
  /\ captured = Idle
  /\ allowed = {}
  /\ result = Snapshot(Idle, 0)

Remember(s, t) ==
  allowed' = IF pc \in {"invoked", "captured"} THEN allowed \cup {Snapshot(s, t)} ELSE allowed

Tick ==
  /\ clock < MaxTime
  /\ clock' = clock + 1
  /\ Remember(model, clock')
  /\ UNCHANGED <<model, impl, pc, captured, result>>

Write ==
  /\ model.last < clock
  /\ model' = Heartbeat(model)
  /\ impl' = Heartbeat(impl)
  /\ Remember(model', clock)
  /\ UNCHANGED <<clock, pc, captured, result>>

Reset ==
  /\ model.monitoring
  /\ model' = Idle
  /\ impl' = IF Fault = "leakyReset" THEN [Idle EXCEPT !.count = impl.count] ELSE Idle
  /\ Remember(model', clock)
  /\ UNCHANGED <<clock, pc, captured, result>>

Invoke ==
  /\ pc = "idle"
  /\ pc' = "invoked"
  /\ allowed' = {Snapshot(model, clock)}
  /\ UNCHANGED <<clock, model, impl, captured, result>>

Capture ==
  /\ pc = "invoked"
  /\ pc' = "captured"
  /\ captured' = impl
  /\ result' = Snapshot(impl, clock)
  /\ UNCHANGED <<clock, model, impl, allowed>>

Return ==
  /\ pc = "captured"
  /\ pc' = "returned"
  /\ result' = IF Fault = "splitClock" THEN Snapshot(captured, clock) ELSE result
  /\ UNCHANGED <<clock, model, impl, captured, allowed>>

Recycle ==
  /\ pc = "returned"
  /\ pc' = "idle"
  /\ UNCHANGED <<clock, model, impl, captured, allowed, result>>

Next == Tick \/ Write \/ Reset \/ Invoke \/ Capture \/ Return \/ Recycle
Spec == Init /\ [][Next]_vars
LegalSnapshot == pc = "returned" => result \in allowed
ShapeOnly ==
  pc = "returned" =>
      IF result.monitoring THEN result.elapsed \in Nat /\ result.count \in Nat
      ELSE result.elapsed = "none" /\ result.count = 0
====
