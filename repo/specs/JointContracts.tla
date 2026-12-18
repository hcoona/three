---------------------------- MODULE JointContracts ---------------------------
EXTENDS GroupOwnership

\* JOINT-001. Inputs are independent: group membership, participant
\* references, and the role of a proposed local project or child.
References(ids) == {ids[i] : i \in DOMAIN ids}
Enough(ids) ==
    /\ Len(ids) >= 2
    /\ Cardinality(References(ids)) = Len(ids)
Resolves(ids, registered) == References(ids) \subseteq registered
Permitted(field) == field \in {"none", "test", "child"}

\* "child" is a separate registration under the joint root, not a field.
\* It can pass decoding but cannot be a valid boundary.
Decision(groupMembers, ids, registered, field) ==
    IF groupMembers = {} \/ ~Enough(ids) \/ ~Permitted(field)
    THEN "catalog-evaluation"
    ELSE IF field = "child" THEN "root-conflict"
    ELSE IF ~Resolves(ids, registered) THEN "invalid-participant"
    ELSE "ok"
=============================================================================
