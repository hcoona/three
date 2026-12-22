--------------------------- MODULE AptPublication --------------------------
EXTENDS AptPackages

VARIABLES head, pool, indexes, worker, pending, history, pinned
vars == <<head, pool, indexes, worker, pending, history, pinned>>

\* An index digest denotes its exact bytes (the canonical set of entries).
\* The signed InRelease carries that digest per slot. The By-Hash objects and
\* DEBs have separate storage. The absent pointer is distinct from a manifest.
Missing == [exists |-> FALSE, refs |-> EmptyCatalog]
Signed(refs) == [exists |-> TRUE, refs |-> refs]
Pointers == {Missing} \cup {Signed(c) : c \in Catalogs}
Local(phase, base) == [phase |-> phase, base |-> base]
Reading == Local("read", Missing)
Request(p, base) == [publisher |-> p, base |-> base]
Index(s, slot, hash, bytes) ==
    [suite |-> s, slot |-> slot, hash |-> hash, bytes |-> bytes]

VerifiedIndexes(s, refs) ==
    \A slot \in Slots : Index(s, slot, refs[slot], refs[slot]) \in indexes

Readable(s, refs) ==
    /\ VerifiedIndexes(s, refs)
    /\ Entries(refs) \subseteq pool

Candidate(p, base) == AddPackage(base.refs, p)
CatalogsAtHead == [s \in Suites |-> head[s].refs]
Acknowledged == {p \in Publishers : worker[p].phase = "done"}
Public == INSTANCE AptRepository WITH catalogs <- CatalogsAtHead,
             acknowledged <- Acknowledged, pinned <- pinned
RefinesRepository == Public!Spec
AcknowledgedPresent == Public!AcknowledgedPresent

Init ==
    LET existing == {s \in Suites : InitialCatalog(s) # EmptyCatalog} IN
    /\ head = [s \in Suites |-> IF s \in existing THEN Signed(InitialCatalog(s)) ELSE Missing]
    /\ pool = {BytesOf(r) : r \in Seed}
    /\ indexes = {Index(s, slot, InitialCatalog(s)[slot], InitialCatalog(s)[slot]) :
                    s \in existing, slot \in Slots}
    /\ history = {View(s, InitialCatalog(s)) : s \in existing}
    /\ worker = [p \in Publishers |-> Reading]
    /\ pending = {} /\ pinned = {}

\* A read returns the authenticated pointer and validator together. Indexes
\* are resolved from that pointer. The bucket's orphan objects are invisible.
ReadBase(p) ==
    LET s == Requests[p].suite
        base == head[s]
    IN  /\ worker[p].phase = "read"
        /\ ~base.exists \/ VerifiedIndexes(s, base.refs)
        /\ worker' = [worker EXCEPT ![p] =
               IF Contains(base.refs, p) THEN Local("done", Missing)
               ELSE Local("pool", base)]
        /\ UNCHANGED <<head, pool, indexes, pending, history, pinned>>

\* The global pool path is determined by identity across suites and slots.
\* Create-only and verification of an existing object's bytes are atomic here.
PutPackage(p) ==
    /\ worker[p].phase = "pool"
    /\ LET ok == Compatible(pool, Package(p)) IN
       /\ pool' = IF ok THEN pool \cup {Package(p)} ELSE pool
       /\ worker' = [worker EXCEPT ![p] =
              IF ok THEN Local("indexes", @.base) ELSE Local("conflict", Missing)]
    /\ UNCHANGED <<head, indexes, pending, history, pinned>>

PutIndex(p, slot) ==
    LET s == Requests[p].suite
        bytes == Candidate(p, worker[p].base)[slot]
        object == Index(s, slot, bytes, bytes)
    IN  /\ worker[p].phase = "indexes"
        /\ ~\E other \in indexes :
               other.suite = s /\ other.slot = slot /\ other.hash = bytes
        /\ indexes' = indexes \cup {object}
        /\ UNCHANGED <<head, pool, worker, pending, history, pinned>>

Enqueue(p) ==
    /\ worker[p].phase = "indexes"
    /\ pending' = pending \cup {Request(p, worker[p].base)}
    /\ worker' = [worker EXCEPT ![p].phase = "waiting"]
    /\ UNCHANGED <<head, pool, indexes, history, pinned>>

Submit(p) ==
    /\ VerifiedIndexes(Requests[p].suite, Candidate(p, worker[p].base))
    /\ Enqueue(p)

\* An outstanding PUT belongs to the store, so a publisher restart cannot
\* withdraw it. Only a matching live attempt can receive its reply.
Deliver(m, applied) ==
    LET p == m.publisher
        s == Requests[p].suite
        refs == Candidate(p, m.base)
        waiting == worker[p] = Local("waiting", m.base)
    IN  /\ m \in pending
        /\ pending' = pending \ {m}
        /\ head' = IF applied THEN [head EXCEPT ![s] = Signed(refs)] ELSE head
        /\ history' = IF applied THEN history \cup {View(s, refs)} ELSE history
        /\ worker' = IF waiting
                      THEN [worker EXCEPT ![p] =
                             IF applied THEN Local("reply", Missing) ELSE Reading]
                      ELSE worker
        /\ UNCHANGED <<pool, indexes, pinned>>

\* Missing matches only an absent InRelease (create). An existing pointer
\* matches only the validator read by the attempt (replace).
Resolve(m) == Deliver(m, head[Requests[m.publisher].suite] = m.base)

Drop(m) ==
    /\ m \in pending
    /\ pending' = pending \ {m}
    /\ UNCHANGED <<head, pool, indexes, worker, history, pinned>>

Confirm(p) ==
    /\ worker[p].phase = "reply"
    /\ worker' = [worker EXCEPT ![p] = Local("done", Missing)]
    /\ UNCHANGED <<head, pool, indexes, pending, history, pinned>>

Restart(p) ==
    /\ worker[p].phase \in {"pool", "indexes", "waiting", "reply"}
    /\ worker' = [worker EXCEPT ![p] = Reading]
    /\ UNCHANGED <<head, pool, indexes, pending, history, pinned>>

Pin(s) ==
    /\ head[s].exists
    /\ pinned' = {View(s, head[s].refs)}
    /\ UNCHANGED <<head, pool, indexes, worker, pending, history>>

Advance(p) == ReadBase(p) \/ PutPackage(p) \/ Submit(p) \/ Confirm(p)
              \/ \E slot \in Slots : PutIndex(p, slot)
ResolveFor(p) == \E m \in pending : m.publisher = p /\ Resolve(m)
NormalNext == (\E p \in Publishers : Advance(p) \/ ResolveFor(p)) \/ (\E s \in Suites : Pin(s))
Next == NormalNext \/ (\E p \in Publishers : Restart(p)) \/ (\E m \in pending : Drop(m))
Spec == Init /\ [][Next]_vars

TypeOK ==
    /\ head \in [Suites -> Pointers]
    /\ pool \subseteq Packages
    /\ indexes \subseteq [suite : Suites, slot : Slots,
                          hash : SUBSET Packages, bytes : SUBSET Packages]
    /\ worker \in [Publishers -> [phase : {"read", "pool", "indexes", "waiting",
                                            "reply", "done", "conflict"},
                                   base : Pointers]]
    /\ pending \subseteq [publisher : Publishers, base : Pointers]
    /\ history \subseteq [suite : Suites, catalog : Catalogs]
    /\ pinned \subseteq history

HistoryReadable ==
    /\ \A s \in Suites : head[s].exists => View(s, head[s].refs) \in history
    /\ \A v \in history : Readable(v.suite, v.catalog)
PinnedReadable ==
    \A v \in pinned : Readable(v.suite, v.catalog)
StoreIntegrity ==
    /\ \A pkg \in pool : Compatible(pool, pkg)
    /\ \A object \in indexes : object.hash = object.bytes
ConflictJustified ==
    \A p \in Publishers : worker[p].phase = "conflict" => ~Compatible(pool, Package(p))
ImmutableObjects ==
    [][pool \subseteq pool' /\ indexes \subseteq indexes']_vars
=============================================================================
