-------------------------- MODULE ExchangeContract --------------------------
EXTENDS ExchangeValues

VARIABLES clock, book
vars == <<clock, book>>
Init == clock = 0 /\ book = [i \in CallIds |-> EmptyEntry]

\* The pin and issuance are specification observations at dispatch and provider mint.
Start(i, rev) ==
    /\ book[i].phase = "idle" /\ rev \in Policies
    /\ book' = [book EXCEPT ![i] = Entry("pending", rev, NoOrder, NoGrant, NoGrant)]
    /\ UNCHANGED clock

Submit(i) ==
    /\ book[i].phase = "pending"
    /\ TrustedAt(Calls[i], clock) /\ AllowedScope(Calls[i], book[i].pin)
    /\ book' = [book EXCEPT ![i].phase = "submitted", ![i].order = OrderFor(i, clock)]
    /\ UNCHANGED clock

Issue(i) ==
    /\ book[i].phase = "submitted"
    /\ book' = [book EXCEPT ![i].phase = "issued", ![i].issued = Expected(i, clock)]
    /\ UNCHANGED clock

Refuse(i) == /\ book[i].phase \in {"pending", "submitted"}
             /\ book' = [book EXCEPT ![i].phase = "denied"] /\ UNCHANGED clock
Deliver(i) ==
    /\ book[i].phase = "issued" /\ clock < book[i].issued.ends
    /\ book' = [book EXCEPT ![i].phase = "delivered", ![i].reply = book[i].issued]
    /\ UNCHANGED clock
Lose(i) == /\ book[i].phase = "issued"
           /\ book' = [book EXCEPT ![i].phase = "lost"] /\ UNCHANGED clock
Tick == clock < LastTick /\ clock' = clock + 1 /\ UNCHANGED book
Internal == Tick \/ \E i \in CallIds : Submit(i) \/ Issue(i) \/ Refuse(i) \/ Deliver(i) \/ Lose(i)
Next == Internal \/ \E i \in CallIds, rev \in Policies : Start(i, rev)
Spec == Init /\ [][Next]_vars

ScopedIssuance ==
    \A i \in CallIds : LET g == book[i].issued
                           o == book[i].order IN
        /\ o = NoOrder \/ (TrustedAt(Calls[i], o.at) /\ AllowedScope(Calls[i], book[i].pin)
                           /\ o = OrderFor(i, o.at))
        /\ g = NoGrant \/ (o # NoOrder /\ o.at <= g.born /\ g = Expected(i, g.born))
NeverIssued == \A i \in CallIds : book[i].issued = NoGrant
PrivateParent ==
    \A i \in CallIds : book[i].reply = NoGrant
                       \/ (book[i].reply.kind = "temporary" /\ book[i].reply = book[i].issued)
=============================================================================
