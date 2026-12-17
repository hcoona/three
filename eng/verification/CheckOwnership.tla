--------------------------- MODULE CheckOwnership ---------------------------
EXTENDS CatalogOwnership, TLC

VARIABLES complete, scopes, testRoots, covered

Roots == {<<"Checkout">>, <<"Checkout", "Client">>, <<"Other">>}
Components == [slot : {1, 2}, kind : {"component"}, root : Roots, group : {<<>>},
             id : {"Checkout", "@example/client", ""}]
Group == [slot |-> 0, kind |-> "group", root |-> <<"Checkout">>, id |-> "Checkout"]

Init == complete = TRUE /\ scopes = {} /\ testRoots = {} /\ covered = TRUE

\* Slots preserve competing claims even if all other fields match.
AddScope ==
    /\ \E s \in Components \cup {Group} :
        /\ \A other \in scopes : other.slot # s.slot
        /\ scopes' = scopes \cup {s}
    /\ UNCHANGED testRoots

RemoveScope ==
    /\ \E s \in scopes : scopes' = scopes \ {s}
    /\ UNCHANGED testRoots

ToggleTestRoot ==
    /\ \E root \in Roots :
        testRoots' = IF root \in testRoots THEN testRoots \ {root}
                     ELSE testRoots \cup {root}
    /\ UNCHANGED scopes

Next ==
    \/ /\ (AddScope \/ RemoveScope \/ ToggleTestRoot)
       /\ UNCHANGED <<complete, covered>>
    \/ /\ complete' = ~complete
       /\ UNCHANGED <<scopes, testRoots, covered>>
    \/ /\ covered' = ~covered
       /\ UNCHANGED <<scopes, testRoots, complete>>

Identity(s) == <<s.kind, s.id>>

\* The examples here use distinct spellings for distinct comparison keys.
\* CheckCollisions varies spelling and CheckBoundaries varies membership.
Bound(s) ==
    LET keyed == s @@ [rootKey |-> s.root, idKey |-> s.id]
    IN IF s.kind = "component" /\ Group \in scopes /\ s.root = <<"Checkout", "Client">>
       THEN [keyed EXCEPT !.group = Group.root] ELSE keyed
Catalog == {Bound(s) : s \in scopes}

\* Derive the expected answer directly from the registrations.
ExpectedOwners(root) ==
    {s \in Catalog :
        /\ complete
        /\ s.root = root
        /\ s.id # ""
        \* A standalone Checkout competing with the group would require
        \* Client to be both grouped and standalone.
        /\ ~(root = <<"Checkout", "Client">> /\ Group \in scopes /\
             \E p \in scopes \ {Group} : p.root = Group.root)
        /\ {t \in Catalog : t.root = root} = {s}
        /\ {t \in Catalog : Identity(t) = Identity(s)} = {s}}

Answer(root) == Context(complete, Catalog, root, root \in testRoots)

NoFalseOwner ==
    \A root \in Roots : Answer(root).owners \subseteq ExpectedOwners(root)

ExpectedPass ==
    /\ complete
    /\ covered
    /\ \A s \in scopes : s.id # ""
    /\ Cardinality({s.root : s \in scopes}) = Cardinality(scopes)
    /\ Cardinality({Identity(s) : s \in scopes}) = Cardinality(scopes)
    /\ \A root \in testRoots : \E s \in scopes : s.root = root

VerificationMatchesRules ==
    Passes(complete, Catalog, testRoots, covered) <=> ExpectedPass

PairedLookups ==
    \A s \in Catalog :
        s \in ExpectedOwners(s.root) =>
            /\ Answer(s.root).owners = {s}
            /\ Answer(s.root).tests =
                {root \in testRoots : Answer(root).owners = {s}}

LocalAnswer ==
    \A root \in Roots :
        LET owners == ExpectedOwners(root)
        IN Answer(root) = [owners |-> owners,
                           tests |-> IF owners = {} THEN {} ELSE {root} \cap testRoots]

\* Mutations checked by separate negative configurations.
MatchPathAsId(ready, ss, root) == {s \in ss : ready /\ <<s.id>> = root}

TrustPartialCatalog(ready, ss, root) ==
    {s \in ss : s.root = root} \ (Unresolved(ss) \cup Conflicts(ss))

AcceptUnreadableCatalog(ready, ss, ts, ok) ==
    /\ ok /\ Unresolved(ss) = {} /\ Conflicts(ss) = {}
    /\ Orphans(ss, ts) = {}

IgnoreDiscovery(ready, ss, ts, ok) ==
    /\ ready /\ Unresolved(ss) = {} /\ Conflicts(ss) = {}
    /\ Orphans(ss, ts) = {}

PerRootConflicts(ss) ==
    {s \in ss : \E t \in ss \ {s} : s.root = t.root}

IgnoreMissingPrimary(ss) == {}

RequireTests(ready, ss, ts, ok) ==
    /\ ready /\ ok
    /\ Unresolved(ss) = {} /\ Conflicts(ss) = {}
    /\ ts = {s.root : s \in ss}

HideTestRoots(ss, root, present) == {}

RejectOnMissingPrimary(ready, ss, root, present) ==
    [owners |-> PossibleOwners(ready /\ Unresolved(ss) = {}, ss, root),
     tests |-> SourceTestRoots(ss, root, present)]

GateLookup(root) ==
    IF covered THEN Context(complete, Catalog, root, root \in testRoots)
    ELSE [owners |-> {}, tests |-> {}]
=============================================================================
