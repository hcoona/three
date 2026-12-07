-------------------------- MODULE AptPublicationMC -------------------------
EXTENDS AptPublication, AptFixtures

\* Under a loss-free, crash-free schedule, each continuously enabled caller
\* and store operation eventually takes a step. Used with compatible inputs.
FairSpec ==
    /\ Init /\ [][NormalNext]_vars
    /\ \A p \in Publishers : WF_vars(Advance(p)) /\ WF_vars(ResolveFor(p))
BothSucceed == <>(Acknowledged = Publishers)

\* Counterexamples alter one protocol obligation at a time.
UncheckedCreate ==
    \E m \in pending : ~m.base.exists /\ Deliver(m, TRUE)
RacingCreateSpec == Init /\ [][Next \/ UncheckedCreate]_vars

UncheckedReplace ==
    \E m \in pending : m.base.exists /\ Deliver(m, TRUE)
StaleReplaceSpec == Init /\ [][Next \/ UncheckedReplace]_vars

EarlyCommitSpec == Init /\ [][Next \/ (\E p \in Publishers : Enqueue(p))]_vars

PruneOldIndex ==
    \E object \in indexes :
        /\ object.hash # head[object.suite].refs[object.slot]
        /\ \E v \in history : v.suite = object.suite /\ v.catalog[object.slot] = object.hash
        /\ indexes' = indexes \ {object}
        /\ UNCHANGED <<head, pool, worker, pending, history, pinned>>
PruningSpec == Init /\ [][Next \/ PruneOldIndex]_vars

OverwritePackage(p) ==
    /\ worker[p].phase = "pool" /\ ~Compatible(pool, Package(p))
    /\ pool' = {pkg \in pool : pkg.id # Package(p).id} \cup {Package(p)}
    /\ worker' = [worker EXCEPT ![p].phase = "indexes"]
    /\ UNCHANGED <<head, indexes, pending, history, pinned>>
OverwriteSpec == Init /\ [][Next \/ (\E p \in Publishers : OverwritePackage(p))]_vars

AssumeSuccess(p) ==
    /\ worker[p].phase = "waiting"
    /\ worker' = [worker EXCEPT ![p] = Local("done", Missing)]
    /\ UNCHANGED <<head, pool, indexes, pending, history, pinned>>
AssumedSuccessSpec == Init /\ [][Next \/ (\E p \in Publishers : AssumeSuccess(p))]_vars

\* Reachability checks use the correct protocol. Each deliberately false
\* property identifies an interleaving a passing safety run alone need never visit.
NoOldPinAfterBothSucceed ==
    ~(Acknowledged = Publishers /\ \E v \in pinned : v.catalog # head[v.suite].refs)
NoDelayedCommit ==
    [][~(\E m \in pending :
        LET p == m.publisher
            s == Requests[p].suite
        IN  /\ worker[p] = Reading
            /\ ~Contains(head[s].refs, p) /\ Contains(head'[s].refs, p))]_vars
NoSuccessOnReread ==
    [][~(\E p \in Publishers : worker[p] = Reading /\ worker'[p].phase = "done")]_vars
NoOrphanConflict ==
    [][~(\E p, q \in Publishers :
        /\ worker[p].phase = "pool" /\ worker'[p].phase = "conflict"
        /\ worker[q] = Reading /\ Package(q) \in pool
        /\ Package(q).id = Package(p).id /\ Package(q).digest # Package(p).digest
        /\ \A s \in Suites : ~head[s].exists)]_vars
=============================================================================
