------------------------- MODULE CheckGroupOwnership -------------------------
EXTENDS GroupOwnership

VARIABLES links, tests

Components == {"Orders", "Billing", "Checkout.Client", "checkout-review", "TaxRates"}
Groups == {"Checkout", "Pricing"}
Claims == [component : Components, group : Groups]

Validation == [id |-> "validation", owner |-> Component("Orders"),
               participants |-> {"Orders"}]
Decline == [id |-> "decline", owner |-> Component("Orders"),
            participants |-> {"Orders", "Billing"}]
PaidOrder == [id |-> "paid", owner |-> Group("Checkout"),
              participants |-> {"Orders", "Billing"}]
Requirements == {Validation, Decline, PaidOrder}

Unit == [name |-> "Orders.UnitTests", requirement |-> Validation,
         exercises |-> {"Orders"}]
Integration == [name |-> "Orders.IntegrationTests", requirement |-> Decline,
                exercises |-> {"Orders", "Billing"}]
EndToEnd == [name |-> "Checkout.EndToEndTests", requirement |-> PaidOrder,
             exercises |-> {"Orders", "Billing"}]

\* Changes to membership and the presence of tests are independent.
Init == links = {} /\ tests = {}
Toggle(items, x) == IF x \in items THEN items \ {x} ELSE items \cup {x}
Next ==
    \/ /\ \E l \in Claims : links' = Toggle(links, l)
       /\ UNCHANGED tests
    \/ /\ \E t \in {Unit, Integration, EndToEnd} : tests' = Toggle(tests, t)
       /\ UNCHANGED links

DirectMembership ==
    /\ MembershipConflicts(links) = Members(links, "Checkout") \cap Members(links, "Pricing")
    /\ \A p \in Components, g \in Groups :
        LET claimed == [component |-> p, group |-> g] \in links
        IN  /\ (g \in DirectGroups(links, p)) = claimed
            /\ (p \in Members(links, g)) = claimed

SharedRequirement ==
    /\ \A p \in Components :
        (PaidOrder \in RequirementsFor(Requirements, p)) = (p \in {"Orders", "Billing"})
    /\ ChecksFor(tests, PaidOrder) = tests \cap {EndToEnd}
    /\ ChecksFor(tests, Decline) = tests \cap {Integration}

OwnershipAndCoverage ==
    /\ OwnedBy(tests, Component("Orders")) = tests \cap {Unit, Integration}
    /\ OwnedBy(tests, Group("Checkout")) = tests \cap {EndToEnd}
    /\ OwnedBy(tests, Component("Billing")) = {}
    /\ Exercising(tests, "Billing") = tests \cap {Integration, EndToEnd}
    /\ Exercising(tests, "Orders") = tests

\* For each unambiguous placement of Orders, add a hypothetical child.
\* Test both a distinct name and a component named after its group.
NestedScopes ==
    LET names == DirectGroups(links, "Orders")
        orders == Component("Orders")
        parents == IF names = {} THEN {<<orders>>}
                   ELSE {<<Group(g), orders>> : g \in names}
    IN  Cardinality(names) <= 1 =>
        \A parent \in parents :
            LET known == {parent[i] : i \in DOMAIN parent}
            IN  /\ \A g \in names :
                    LocalOwners(<<Group(g)>>, known \cup {Component(g)}) = {Group(g)}
                /\ LocalOwners(parent, known) = {orders}
                /\ GroupsIn(parent) = names
                /\ \A child \in {Component(n) : n \in names \cup {"Rules"}} :
                    LET nested == Append(parent, child)
                    IN  /\ GroupsIn(nested) = names
                        /\ LocalOwners(nested, known \cup {child}) = {child}
                        /\ LocalOwners(nested, known) = {}

\* Mutations for the negative configurations.
AllowTwoGroups(ls) == {}
MatchParticipants(ts, r) ==
    {t \in ts : t.requirement.participants = r.participants}
OwnershipAsCoverage(ts, p) == OwnedBy(ts, Component(p))
FallBackToParent(chain, resolved) ==
    IF chain[Len(chain)] \notin resolved /\ Len(chain) > 1
    THEN {chain[Len(chain) - 1]}
    ELSE {chain[Len(chain)]} \cap resolved
=============================================================================
