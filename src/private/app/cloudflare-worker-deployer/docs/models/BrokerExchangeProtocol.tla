------------------------ MODULE BrokerExchangeProtocol ----------------------
EXTENDS ExchangePolicy

VARIABLES clock, lanes
vars == <<clock, lanes>>
InitialLane == [phase |-> "idle", pin |-> NoPolicy, preset |-> NoPreset,
                order |-> NoOrder, issued |-> NoGrant, reply |-> NoGrant]
Init == clock = 0 /\ lanes = [i \in CallIds |-> InitialLane]
ViewPhase(p) == IF p \in {"received", "verified", "prepared"} THEN "pending" ELSE p
View == [i \in CallIds |-> Entry(ViewPhase(lanes[i].phase), lanes[i].pin,
                                  lanes[i].order, lanes[i].issued, lanes[i].reply)]
Interface == INSTANCE ExchangeContract WITH book <- View
RefinesExchange == Interface!Spec
ScopedIssuance == Interface!ScopedIssuance
PrivateParent == Interface!PrivateParent
NeverIssued == Interface!NeverIssued

Start(i, rev) ==
    /\ lanes[i].phase = "idle" /\ rev \in Policies
    /\ lanes' = [lanes EXCEPT ![i].phase = "received", ![i].pin = rev] /\ UNCHANGED clock
Verify(i) ==
    /\ lanes[i].phase = "received"
    /\ lanes' = [lanes EXCEPT ![i].phase = IF PublisherAt(Calls[i], clock) THEN "verified" ELSE "denied"]
    /\ UNCHANGED clock
PrepareWith(i, p) ==
    /\ lanes[i].phase = "verified"
    /\ lanes' = [lanes EXCEPT ![i].phase = IF p = NoPreset THEN "denied" ELSE "prepared",
                              ![i].preset = p]
    /\ UNCHANGED clock
Prepare(i) == PrepareWith(i, ChoosePreset(Calls[i], lanes[i].pin))

SubmitWith(i, fresh) ==
    /\ lanes[i].phase = "prepared"
    /\ IF fresh
       THEN lanes' = [lanes EXCEPT ![i].order = Order(Bucket, PresetOps(lanes[i].preset),
                                                       Calls[i].ttl, clock), ![i].phase = "submitted"]
       ELSE lanes' = [lanes EXCEPT ![i].phase = "denied"]
    /\ UNCHANGED clock
Submit(i) == SubmitWith(i, InWindow(Calls[i], clock))
Mint(i) ==
    /\ lanes[i].phase = "submitted" /\ ServiceAccepts(lanes[i].order)
    /\ lanes' = [lanes EXCEPT ![i].issued = ServiceGrant(i, lanes[i].order, clock), ![i].phase = "issued"]
    /\ UNCHANGED clock
Unavailable(i) == /\ lanes[i].phase \in {"prepared", "submitted"}
                  /\ lanes' = [lanes EXCEPT ![i].phase = "denied"] /\ UNCHANGED clock
ReplyWith(i, g) ==
    /\ lanes[i].phase = "issued" /\ clock < lanes[i].issued.ends
    /\ lanes' = [lanes EXCEPT ![i].phase = "delivered", ![i].reply = g] /\ UNCHANGED clock
Deliver(i) == ReplyWith(i, lanes[i].issued)
Lose(i) == /\ lanes[i].phase = "issued"
           /\ lanes' = [lanes EXCEPT ![i].phase = "lost"] /\ UNCHANGED clock
Tick == clock < LastTick /\ clock' = clock + 1 /\ UNCHANGED lanes
Advance(i) == Verify(i) \/ Prepare(i) \/ Submit(i) \/ Mint(i) \/ Deliver(i)
Internal == Tick \/ \E i \in CallIds : Advance(i) \/ Unavailable(i) \/ Lose(i)
Next == Internal \/ \E i \in CallIds, rev \in Policies : Start(i, rev)
Spec == Init /\ [][Next]_vars

\* Responsive issuer, a compatible serving policy, and a clock fixed within the token window.
Progress(i) == Start(i, "r1") \/ Advance(i)
ResponsiveSpec == Init /\ [][\E i \in CallIds : Progress(i)]_vars
                  /\ \A i \in CallIds : WF_vars(Progress(i))
AllDelivered == <>(\A i \in CallIds : lanes[i].phase = "delivered")
AllDenied == <>(\A i \in CallIds : lanes[i].phase = "denied")
=============================================================================
