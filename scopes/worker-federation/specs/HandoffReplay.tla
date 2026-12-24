-------------------------- MODULE HandoffReplay -----------------------------
EXTENDS LocalSigningFederation

\* FED-003: one synthetic deployment, one publisher, one edge. Accept
\* only a whole recorded history through the unmodified local composition.
CONSTANT Events
VARIABLE cursor
observedVars == <<localVars, audit, cursor>>
ReplayInit == LocalInit /\ audit = EmptyAudit /\ cursor = 0

Step(e) ==
    CASE e.kind = "bootstrap" -> Update!Bootstrap
      [] e.kind = "route" -> ObserveRoute /\ edge'.version = e.version
      [] e.kind = "review" -> Update!Authenticate(1)
      [] e.kind = "authorize" -> Update!Authorize(1)
      [] e.kind = "upload" -> Update!Upload(1) /\ store'.images[e.version] = A
      [] e.kind = "bind" -> Update!Bind(1)
      [] e.kind = "send" -> Update!Send(1) /\ client'.outbox[1] = Command(Broker, e.version)
      [] e.kind = "apply" -> Update!Activate(1)
                           /\ [job |-> 1, version |-> e.version, deployment |-> e.id] \in store'.ledger
      [] e.kind = "confirm" -> Update!Confirm(1)
                             /\ Receipt(1, e.revision, e.version, e.id) \in client'.reports
      [] e.kind = "unknown" -> Update!LoseReply(1)
      [] e.kind = "restore" -> Update!Restore(BaseVersion)
      [] e.kind = "dispatch" -> edge.version = e.version /\ DispatchFrom(1, edge)
      [] e.kind = "verify" -> Local!Verify(1)
      [] e.kind = "prepare" -> Local!LocalPrepare(1)
      [] e.kind = "tick" -> Local!Tick
      [] e.kind = "capture" -> Local!Submit(1) /\ clock = e.at
                             /\ lanes'[1].phase = IF e.denied THEN "denied" ELSE "submitted"
      [] e.kind = "freeze" -> Local!Freeze(1)
      [] e.kind = "finish" -> Local!Finish(1)
      [] e.kind = "timeout" -> Local!Lose(1) /\ clock = e.at /\ clock >= lanes[1].issued.ends
      [] e.kind = "deliver" -> Local!Commit(1) /\ clock = e.at
                             /\ lanes'[1].reply = Grant("temporary", 1, e.bucket,
                                    {e.actions[i] : i \in DOMAIN e.actions}, e.born, e.ends)

ReplayNext == /\ cursor < Len(Events) /\ LocalNext /\ UNCHANGED audit
              /\ Step(Events[cursor + 1]) /\ cursor' = cursor + 1
Replay == ReplayInit /\ [][ReplayNext]_observedVars
\* Violation is a witness. A legal prefix alone is not evidence.
NoCompleteMatch == cursor < Len(Events)
=============================================================================
