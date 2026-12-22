------------------------------ MODULE Batch --------------------------------
EXTENDS AptRepository, Naturals

\* Three amd64 versions in one slot. The first one already exists.
Item(n) == [suite |-> "stable", slots |-> {1}, id |-> n, digest |-> n]
Ordered == <<Item(1), Item(2), Item(3)>>
First == {Item(1)}

VARIABLES run, cursor, attempts
batch == <<run, cursor, attempts>>
state == <<vars, batch>>

Start == Init /\ run = "blocked" /\ cursor = 1 /\ attempts = 0

\* First call: replay one and observe two failed pool uploads for two.
Retry ==
    /\ run = "blocked" /\ cursor = 2 /\ attempts < 2
    /\ attempts' = attempts + 1
    /\ UNCHANGED <<vars, run, cursor>>

Expire ==
    /\ run = "blocked" /\ cursor = 2 /\ attempts = 2
    /\ run' = "timeout"
    /\ UNCHANGED <<vars, attempts, cursor>>

Rerun ==
    /\ run = "timeout" /\ run' = "healthy" /\ cursor' = 1
    /\ UNCHANGED <<vars, attempts>>

AddNext ==
    /\ run = "healthy" /\ cursor \in Publishers
    /\ ~Contains(catalogs["stable"], cursor)
    /\ Publish(cursor)
    /\ UNCHANGED batch

Advance ==
    /\ run \in {"blocked", "healthy"} /\ cursor \in Publishers
    /\ Confirm(cursor)
    /\ cursor' = cursor + 1
    /\ UNCHANGED <<run, attempts>>

Return ==
    /\ cursor = 4 /\ run = "healthy" /\ run' = "success"
    /\ UNCHANGED <<vars, cursor, attempts>>

Move == Retry \/ Expire \/ Rerun \/ AddNext \/ Advance \/ Return
BatchSpec == Start /\ [][Move \/ (run = "success" /\ UNCHANGED state)]_state
             /\ WF_state(Move)

PrefixSafe ==
    /\ run \in {"blocked", "timeout"} =>
         (cursor <= 2 /\ catalogs["stable"] = InitialCatalog("stable"))
    /\ \A i \in Publishers : i < cursor => i \in acknowledged
    /\ \A i \in Publishers : i > cursor => ~Contains(catalogs["stable"], i)
    /\ run = "success" => acknowledged = Publishers

\* Progress assumes the modeled deadline, external rerun and restored service.
Finishes == <>(run = "timeout") /\ <>(run = "success")

SkipBlocked ==
    /\ run = "blocked" /\ cursor = 2 /\ attempts = 2
    /\ cursor' = 3
    /\ UNCHANGED <<vars, run, attempts>>
SkipSpec == Start /\ [][Move \/ SkipBlocked]_state

\* The final catalog alone cannot distinguish this reordered rerun.
ThirdFirst ==
    /\ run = "healthy" /\ cursor = 2
    /\ ~Contains(catalogs["stable"], 2) /\ ~Contains(catalogs["stable"], 3)
    /\ Publish(3)
    /\ UNCHANGED batch
ReorderSpec ==
    Start /\ [][Move \/ ThirdFirst \/ (run = "success" /\ UNCHANGED state)]_state
=============================================================================
