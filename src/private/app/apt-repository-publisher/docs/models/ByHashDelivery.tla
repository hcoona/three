--------------------------- MODULE ByHashDelivery --------------------------
EXTENDS Naturals

\* Two successive signed versions select distinct ideal index digests.
\* The reader goes through a CDN. The publisher commits at the origin.
Old == 1
New == 2
Versions == {Old, New}
VARIABLES head, named, objects, hits, misses, pin, result
vars == <<head, named, objects, hits, misses, pin, result>>

Init ==
    /\ head = Old /\ named = Old /\ objects = {Old}
    /\ hits = {} /\ misses = {}
    /\ pin = 0 /\ result = "idle"

Upload ==
    /\ objects' = objects \cup {New}
    /\ UNCHANGED <<head, named, hits, misses, pin, result>>

Commit ==
    /\ New \in objects
    /\ head' = New
    /\ UNCHANGED <<named, objects, hits, misses, pin, result>>

UpdateNamedIndex ==
    /\ New \in objects
    /\ named' = New
    /\ UNCHANGED <<head, objects, hits, misses, pin, result>>

Warm(v, cacheMiss) ==
    /\ hits' = IF v \in objects /\ v \notin misses THEN hits \cup {v} ELSE hits
    /\ misses' = IF v \notin objects /\ cacheMiss THEN misses \cup {v} ELSE misses
    /\ UNCHANGED <<head, named, objects, pin, result>>

ReadInRelease ==
    /\ pin' = head /\ result' = "idle"
    /\ UNCHANGED <<head, named, objects, hits, misses>>

Fetch(byHash) ==
    /\ pin \in Versions
    /\ result' = IF byHash
                  THEN IF pin \in misses \/ pin \notin (hits \cup objects)
                       THEN "missing" ELSE "ok"
                  ELSE IF named = pin THEN "ok" ELSE "hash-mismatch"
    /\ UNCHANGED <<head, named, objects, hits, misses, pin>>

Next == Upload \/ Commit \/ UpdateNamedIndex \/ ReadInRelease \/ Fetch(TRUE)
        \/ \E v \in Versions : Warm(v, FALSE)
Spec == Init /\ [][Next]_vars
PinnedFetchSucceeds == result \in {"idle", "ok"}

NegativeCachingSpec ==
    Init /\ [][Next \/ (\E v \in Versions : Warm(v, TRUE))]_vars
MutablePathSpec == Init /\ [][Next \/ Fetch(FALSE)]_vars
=============================================================================
