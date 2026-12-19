---------------------------- MODULE Bootstrap ------------------------------
EXTENDS CheckoutExecution

\* PLATFORM-002. One request, including the publication visible to later calls.
\* A private build establishes a match by construction for this call only.
Lookup(saved, r) == r.reusable /\ r.tool \in saved
Intact(event) == event # "damaged"
Publish(saved, r, success) ==
    IF r.reusable /\ success THEN saved \cup {r.tool} ELSE saved
Launch(selected, r) == IF selected = {} THEN "stop" ELSE r.tool

Acquire(saved, r, event) ==
    LET hit == Lookup(saved, r)
        offer == [origin |-> r, output |-> r.tool,
                  known |-> ~hit \/ Intact(event),
                  succeeded |-> hit \/ event # "failed",
                  present |-> hit \/ event # "missing"]
        selected == SelectBuild(r, offer)
    IN [build |-> ~hit, run |-> Launch(selected, r),
        published |-> Publish(saved, r, ~hit /\ selected # {})]
=============================================================================
