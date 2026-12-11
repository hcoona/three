------------------------ MODULE ExchangeLocalChecks ------------------------
EXTENDS ExchangeLocalSigning

\* Faults at separate boundaries, with all other transitions unchanged.
StaleSpec == LocalInit /\ [][LocalNext \/
    (\E i \in CallIds : SubmitWith(i, TRUE) /\ UNCHANGED signatures)]_localVars
RebaseSpec == LocalInit /\ [][LocalNext \/
    (\E i \in CallIds : FinishWith(i, [ClaimsFor(lanes[i].order) EXCEPT
                                       !.exp = clock + Calls[i].ttl]))]_localVars
BroadenSpec == LocalInit /\ [][LocalNext \/
    (\E i \in CallIds : FinishWith(i, [ClaimsFor(lanes[i].order) EXCEPT
                                       !.actions = ObjectOps]))]_localVars
EarlySpec == LocalInit /\ [][LocalNext \/
    (\E i \in CallIds : Deliver(i) /\ UNCHANGED signatures)]_localVars

\* A stale Worker clock could authorize commit at the actual deadline.
UncheckedCommit(i) ==
    /\ lanes[i].phase = "issued" /\ signatures[i] # Unsigned
    /\ lanes' = [lanes EXCEPT ![i].phase = "delivered", ![i].reply = lanes[i].issued]
    /\ UNCHANGED <<signatures, clock>>
UncheckedSpec == LocalInit /\ [][LocalNext \/ \E i \in CallIds : UncheckedCommit(i)]_localVars

\* Witnesses on the unmodified design. Completion and commit can be late.
NoLateFinishDelivered ==
    \A i \in CallIds : lanes[i].phase = "delivered" => signatures[i].at < Calls[i].tokenEnd
NoExpiredLoss ==
    \A i \in CallIds : lanes[i].phase = "lost" /\ signatures[i] # Unsigned =>
                            signatures[i].at < lanes[i].issued.ends
=============================================================================
