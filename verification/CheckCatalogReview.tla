----------------------- MODULE CheckCatalogReview ---------------------------
EXTENDS CatalogReview

VARIABLES before, after, library, command, publish

\* Orders stays registered when its client leaves. An invalid inventory
\* and an intentionally empty one can have identical observed rows.
Cases == {"nested", "moved", "renamed", "parentOnly", "empty", "invalid"}
Choices == {"public", "private", "missing"}
Parent == [id |-> "Orders", root |-> "Checkout/Orders"]

Client(case, lib, app, published) ==
    LET fields == [k \in {"app", "lib"} |-> IF k = "app" THEN app ELSE lib]
        present == {k \in DOMAIN fields : fields[k] # "missing"}
    IN [id |-> IF case = "renamed" THEN "Client2" ELSE "Client",
        root |-> IF case = "moved" THEN "Client" ELSE "Checkout/Orders/Client",
        group |-> IF case = "moved" THEN "" ELSE "Checkout",
        contracts |-> [k \in present |-> fields[k]], publish |-> published]

Snapshot(case, client) ==
    [valid |-> case # "invalid",
     components |-> CASE case \in {"empty", "invalid"} -> {}
                    [] case = "parentOnly" -> {Parent}
                    [] OTHER -> {Parent, client}]

\* The expected ID sets are independent of directory and record equality.
Expected(case) ==
    CASE case = "empty" -> {}
      [] case = "parentOnly" -> {"Orders"}
      [] case = "renamed" -> {"Orders", "Client2"}
      [] OTHER -> {"Orders", "Client"}

RevisionComparison ==
    LET base == Snapshot(before, Client(before, "public", "private", TRUE))
        candidate == Snapshot(after, Client(after, library, command, publish))
        diff == Changes(base, candidate)
    IN IF "invalid" \in {before, after}
       THEN diff = [known |-> FALSE, removed |-> {}, added |-> {}]
       ELSE /\ diff.known
            /\ diff.removed = Expected(before) \ Expected(after)
            /\ diff.added = Expected(after) \ Expected(before)

PerUseAudience ==
    LET client == Client(after, library, command, publish)
    IN  /\ Audience(client, "app") = {command} \ {"missing"}
        /\ Audience(client, "lib") = {library} \ {"missing"}

Init ==
    /\ before = "nested" /\ after = "nested"
    /\ library = "public" /\ command = "private" /\ publish = TRUE

Next ==
    \/ /\ before' \in Cases /\ UNCHANGED <<after, library, command, publish>>
    \/ /\ after' \in Cases /\ UNCHANGED <<before, library, command, publish>>
    \/ /\ library' \in Choices /\ UNCHANGED <<before, after, command, publish>>
    \/ /\ command' \in Choices /\ UNCHANGED <<before, after, library, publish>>
    \/ /\ publish' = ~publish /\ UNCHANGED <<before, after, library, command>>

\* Negative configurations vary one decision at a time.
LostRoots(old, new) ==
    LET retained == {p.root : p \in new}
    IN {p.id : p \in {q \in old : q.root \notin retained}}

CompareByPath(b, c) ==
    IF b.valid /\ c.valid
    THEN [known |-> TRUE,
          removed |-> LostRoots(b.components, c.components),
          added |-> LostRoots(c.components, b.components)]
    ELSE [known |-> FALSE, removed |-> {}, added |-> {}]

AssumeEmpty(b, c) ==
    [known |-> TRUE, removed |-> Ids(b) \ Ids(c), added |-> Ids(c) \ Ids(b)]

DefaultPrivate(p, k) ==
    IF k \in DOMAIN p.contracts THEN {p.contracts[k]} ELSE {"private"}
=============================================================================
