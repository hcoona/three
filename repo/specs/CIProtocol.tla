---------------------------- MODULE CIProtocol ------------------------------
EXTENDS CIEvidence

\* CI-001 to CI-003. One assessment with a possible change before use.
CONSTANTS Scenarios, Initial(_), Replacement(_), Deliveries(_, _)
VARIABLES scenario, live, received, prepared, published
vars == <<scenario, live, received, prepared, published>>

ForCheck(wanted, r) == Matches(wanted, r)
ItemResults(records, item) ==
    {IF r.located THEN r.outcome ELSE "inconclusive" :
        r \in {p \in records : p.item = item}}

\* A process exit cannot supply the missing test selection.
Complete(work, exits, records) ==
    /\ work # {}
    /\ \A i \in work \cup exits : Conclusive(ItemResults(records, i))

\* Extra results in the current attempt indicate selection drift. Keep
\* verifiable failures even when the suite also has a coverage gap.
ExpectedItemsOnly(items, records) == \A r \in records : r.item \in items

Summary(request, check, observations) ==
    LET wanted == Subject(request, check)
        work == request.work[check]
        exits == request.exits[check]
        items == work \cup exits
        records == {r \in observations : ForCheck(wanted, r)}
        failed == \E r \in records : r.located /\ r.outcome = "failed"
        complete == ExpectedItemsOnly(items, records) /\ Complete(work, exits, records)
    IN [subject |-> wanted, located |-> \E r \in records : r.located,
        complete |-> complete,
        outcome |-> IF failed THEN "failed" ELSE IF complete THEN "passed" ELSE "inconclusive"]

Summaries(request, observations) ==
    {Summary(request, c, observations) : c \in Required(request.commits)}

Init ==
    /\ scenario \in Scenarios
    /\ live = Initial(scenario)
    /\ received = {} /\ prepared = <<>> /\ published = <<>>

\* Deliveries lists what actually arrives by closure, including late
\* observations for earlier attempts. Expected work comes from live.
Pending == Deliveries(scenario, live) \ received
Collect ==
    /\ published = <<>> /\ prepared = <<>>
    /\ \E r \in Pending : received' = received \cup {r}
    /\ UNCHANGED <<scenario, live, prepared, published>>

Closed(pending) == pending = {}
Prepare ==
    /\ published = <<>> /\ prepared = <<>> /\ Closed(Pending)
    /\ prepared' = <<live, Assess(live, Summaries(live, received))>>
    /\ UNCHANGED <<scenario, live, received, published>>

Change ==
    /\ published = <<>> /\ live = Initial(scenario)
    /\ Replacement(scenario) # live
    /\ live' = Replacement(scenario)
    /\ UNCHANGED <<scenario, received, prepared, published>>

\* Discard a stale decision. Unchanged observations can still contribute.
Current(selected, actual) == selected = actual
Use ==
    /\ published = <<>> /\ prepared # <<>>
    /\ published' = IF Current(prepared[1], live) THEN prepared ELSE <<>>
    /\ prepared' = <<>>
    /\ UNCHANGED <<scenario, live, received>>

Done == published # <<>> /\ UNCHANGED vars
Next == Collect \/ Prepare \/ Change \/ Use \/ Done
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
=============================================================================
