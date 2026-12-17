---------------------------- MODULE CheckInputs -----------------------------
EXTENDS CatalogInputs

VARIABLES result, primary, helper, scanned
Good == [succeeded |-> TRUE, singleDocument |-> TRUE, conforms |-> TRUE]
Results == [succeeded : BOOLEAN, singleDocument : BOOLEAN, conforms : BOOLEAN]
PrimaryCases == {"distinct", "collision", "absent", "invalid", "unreadable", "unobserved"}
HelperCases == {"named", "unreadable", "unobserved"}

Init == result = Good /\ primary = "distinct" /\ helper = "named" /\ scanned = TRUE
Next ==
    \/ /\ result' \in Results /\ UNCHANGED <<primary, helper, scanned>>
    \/ /\ primary' \in PrimaryCases /\ UNCHANGED <<result, helper, scanned>>
    \/ /\ helper' \in HelperCases /\ UNCHANGED <<result, primary, scanned>>
    \/ /\ scanned' = ~scanned /\ UNCHANGED <<result, primary, helper>>

\* Keep the same apparent registrations even after a failed evaluation.
\* Neither command may rely on them in that case.
Main == "Orders/Orders.csproj"
Other == "Client/package.json"
Helper == "Client/tests/Unit.csproj"
Claims == {[path |-> Main, isPrimary |-> TRUE],
           [path |-> Other, isPrimary |-> TRUE],
           [path |-> Helper, isPrimary |-> FALSE]}
State(p) ==
    CASE p = Main -> "named"
      [] p = Helper -> helper
      [] p = Other /\ primary \in {"distinct", "collision"} -> "named"
      [] OTHER -> primary
Observed == {p \in PathsOf(Claims) : State(p) # "unobserved"}
Evidence == [p \in Observed |-> State(p)]

Component(root, id) ==
    [root |-> <<root>>, rootKey |-> <<root>>, group |-> <<>>,
     kind |-> "component", id |-> id, idKey |-> id]
Orders == Component("Orders", "Orders")
Client == Component("Client", CASE primary = "distinct" -> "Client"
                               [] primary = "collision" -> "Orders"
                               [] OTHER -> "")
Scopes == {Orders, Client}
Ready == CompleteClaims(result, Claims, Evidence)
Covered == scanned /\ helper = "named" /\ primary \in {"distinct", "collision"}

\* Even an empty result has to satisfy the same export contract.
EmptyInventory ==
    Passes(CompleteClaims(result, {}, [p \in {} |-> "named"]), {}, {}, TRUE) <=>
        result = Good

LookupEvidence ==
    /\ Context(Ready, Scopes, Orders.root, FALSE).owners =
        IF result = Good /\ primary \in {"distinct", "absent", "invalid"}
        THEN {Orders} ELSE {}
    /\ Context(Ready, Scopes, Client.root, FALSE).owners =
        IF result = Good /\ primary = "distinct" THEN {Client} ELSE {}

VerificationEvidence ==
    Passes(Ready, Scopes, {}, Covered) <=>
        result = Good /\ primary = "distinct" /\ helper = "named" /\ scanned

IgnoreEvaluatorFailure(r) == r.singleDocument /\ r.conforms
IgnoreDocumentBoundary(r) == r.succeeded /\ r.conforms
TrustMalformedExport(r) == r.succeeded /\ r.singleDocument
AssumeNoIdentity(r, claims, observations) == AcceptExport(r)
TrustPartialScan == helper = "named" /\ primary \in {"distinct", "collision"}
=============================================================================
