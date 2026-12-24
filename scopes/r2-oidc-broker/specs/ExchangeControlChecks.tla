------------------------ MODULE ExchangeControlChecks -----------------------
EXTENDS BrokerExchangeProtocol

\* Add one different transition to the otherwise unmodified concrete protocol.
Stale(i) == SubmitWith(i, TRUE)
StaleSpec == Init /\ [][Next \/ \E i \in CallIds : Stale(i)]_vars

RoundUp(i) ==
    /\ Calls[i].ops = {"put"} /\ lanes[i].pin = "r1"
    /\ PrepareWith(i, WritePreset)
RoundedSpec == Init /\ [][Next \/ \E i \in CallIds : RoundUp(i)]_vars

ParentReply(i) == ReplyWith(i, [lanes[i].issued EXCEPT !.kind = "parent"])
ParentSpec == Init /\ [][Next \/ \E i \in CallIds : ParentReply(i)]_vars

\* A valid response returned to, and held by, the caller can expire there.
NoHeldExpiry == \A i \in CallIds : lanes[i].phase = "delivered" => clock < lanes[i].reply.ends
NoLateMint == \A i \in CallIds : lanes[i].issued # NoGrant => lanes[i].issued.born < Calls[i].tokenEnd
=============================================================================
