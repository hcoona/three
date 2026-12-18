----------------------- MODULE JointContractOracle --------------------------
EXTENDS JointContracts, TLC

VARIABLE example
Fixture(role, ids) == [role |-> role, ids |-> ids]
Pair == <<"Orders", "Billing">>
Cases ==
    {Fixture(r, Pair) : r \in {"none", "test", "member", "primary", "product",
                               "child", "emptyGroup"}}
    \cup {Fixture("none", ids) : ids \in
        {<<"Orders">>, <<"Orders", "Orders">>, <<"Orders", "Unknown">>,
         <<"Orders", "Store">>, <<"Billing", "Orders">>}}
Init == example \in Cases
Next == UNCHANGED example

Store == IF example.role = "emptyGroup" THEN {}
         ELSE {[component |-> "Orders", group |-> "Store"]}
Registered == {"Orders", "Billing"}
Answer == Decision(Members(Store, "Store"), example.ids, Registered,
                   IF example.role = "emptyGroup" THEN "none" ELSE example.role)
ExactDecision ==
    Answer = CASE example.role = "child" -> "root-conflict"
               [] example.role \in {"none", "test"} /\ example.ids \in
                   {Pair, <<"Billing", "Orders">>} -> "ok"
               [] example.ids \in {<<"Orders", "Unknown">>, <<"Orders", "Store">>}
                   -> "invalid-participant"
               [] OTHER -> "catalog-evaluation"
Record == PrintT(<<example.role, example.ids, Answer>>)

AsGroup(field) == field \in {"none", "test", "child", "member"}
TrustNames(ids, registered) == TRUE
=============================================================================
