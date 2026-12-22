--------------------------- MODULE HistoryReplay ---------------------------
EXTENDS AptRepository, Naturals, Sequences
CONSTANT Rows
VARIABLE pos
allVars == <<vars, pos>>

\* main/amd64, main/arm64, contrib/amd64, contrib/arm64
A == [id |-> "portable", digest |-> "a"]
B == [id |-> "native", digest |-> "b"]
At(pkg, suite, slots) == [id |-> pkg.id, digest |-> pkg.digest,
                          suite |-> suite, slots |-> slots]
Calls == <<At(A, "stable", {1, 2}), At(B, "stable", {3}),
           At(A, "stable", {3, 4}), At(A, "testing", {1, 2}),
           At(B, "testing", {3}), At(A, "stable", {3, 4})>>

Decode(cell) == CASE cell = "" -> {}
                  [] cell = "A" -> {A}
                  [] cell = "B" -> {B}
                  [] cell = "AB" -> {A, B}
ReadSlots(r) == [i \in Slots |-> Decode(r.slots[i])]

\* Reconstruct the observed state without using the actions under test.
Record(r) ==
    CASE r.event = "commit" ->
            /\ catalogs' = [catalogs EXCEPT ![r.suite] = ReadSlots(r)]
            /\ UNCHANGED <<acknowledged, pinned>>
      [] r.event = "confirm" ->
            /\ acknowledged' = acknowledged \cup {r.actor}
            /\ UNCHANGED <<catalogs, pinned>>
      [] r.event = "pin" ->
            /\ pinned' = {View(r.suite, ReadSlots(r))}
            /\ UNCHANGED <<catalogs, acknowledged>>

ReplayNext ==
    \/ /\ pos < Len(Rows)
       /\ pos' = pos + 1
       /\ Record(Rows[pos'])
    \/ /\ pos = Len(Rows)
       /\ UNCHANGED allVars
ReplaySpec == Init /\ pos = 0 /\ [][ReplayNext]_allVars

\* Spec also allows stuttering and a choice of publisher. For each named
\* observation additionally require the precise actor and a visible effect.
Matches(r) ==
    /\ r.actor \in Publishers
    /\ r.suite = Requests[r.actor].suite
    /\ vars' # vars
    /\ CASE r.event = "commit" -> Publish(r.actor)
         [] r.event = "confirm" -> Confirm(r.actor)
         [] r.event = "pin" -> Observe(r.suite)
ExactEvents == [][pos < Len(Rows) /\ Matches(Rows[pos + 1])]_allVars
AllConfirmed == pos = Len(Rows) => acknowledged = Publishers
=============================================================================
