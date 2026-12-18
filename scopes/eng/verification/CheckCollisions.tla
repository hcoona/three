-------------------------- MODULE CheckCollisions ---------------------------
EXTENDS ContextPaths

\* Supply comparison keys separately from the spelling returned to a caller.
VARIABLES path, name, kind
Init == path = "Rules" /\ name = "Rules" /\ kind = "component"
Next ==
    \/ /\ path' \in {"Rules", "orders", "OrdersExtra"}
       /\ UNCHANGED <<name, kind>>
    \/ /\ name' \in {"Rules", "ORDERS", "Orders"}
       /\ UNCHANGED <<path, kind>>
    \/ /\ kind' \in {"component", "group"}
       /\ UNCHANGED <<path, name>>

Orders == [root |-> <<"Orders">>, rootKey |-> <<"orders">>, kind |-> kind,
           id |-> "Orders", idKey |-> "orders", group |-> <<>>]
Other == [root |-> <<path>>, kind |-> "component", group |-> <<>>,
          rootKey |-> <<CASE path = "Rules" -> "rules"
                           [] path = "orders" -> "orders"
                           [] OTHER -> "ordersextra">>,
          id |-> name, idKey |-> IF name = "Rules" THEN "rules" ELSE "orders"]
Unrelated == [root |-> <<"Tools">>, rootKey |-> <<"tools">>, kind |-> "component",
              id |-> "Tools", idKey |-> "tools", group |-> <<>>]
Scopes == {Orders, Other, Unrelated}
Snapshot == [scopes |-> Scopes, complete |-> TRUE, tests |-> {},
             blocked |-> {}, authored |-> {}, readmes |-> {}]
At(owner) == Lookup(Snapshot, [path |-> Append(owner.root, "note.md"),
                               via |-> {}, isDir |-> FALSE]).owners

Collision == path = "orders" \/ (kind = "component" /\ name \in {"Orders", "ORDERS"})
UniqueClaims ==
    /\ Passes(TRUE, Scopes, {}, TRUE) = ~Collision
    /\ At(Unrelated) = {Unrelated}
    /\ \A s \in {Orders, Other} : At(s) = IF Collision THEN {} ELSE {s}

CompareRootSpelling(a, b) == a.root = b.root
CompareIdSpelling(a, b) == a.kind = b.kind /\ a.id = b.id
=============================================================================
