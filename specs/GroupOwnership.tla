--------------------------- MODULE GroupOwnership ----------------------------
EXTENDS FiniteSets, Naturals, Sequences

\* GROUP-001. Direct membership claims include contradictory inputs.
DirectGroups(links, p) == {l.group : l \in {l \in links : l.component = p}}
Members(links, g) == {l.component : l \in {l \in links : l.group = g}}

MembershipConflicts(links) ==
    {p \in {l.component : l \in links} : Cardinality(DirectGroups(links, p)) > 1}

\* GROUP-002. Owners and participants of a requirement are explicit.
Component(id) == [kind |-> "component", name |-> id]
Group(name) == [kind |-> "group", name |-> name]

RequirementsFor(requirements, p) ==
    {r \in requirements : p \in r.participants}

ChecksFor(tests, requirement) ==
    {t \in tests : t.requirement = requirement}

\* GROUP-003. These queries cover test projects with one governing scope.
OwnedBy(tests, scope) == {t \in tests : t.requirement.owner = scope}
Exercising(tests, p) == {t \in tests : p \in t.exercises}

\* GROUP-004. A nonempty chain of recognized boundaries starts with an
\* optional group followed by zero or more components. A missing declaration
\* invalidates a claim but leaves the component boundary visible.
LocalOwners(chain, resolved) == {chain[Len(chain)]} \cap resolved
GroupsIn(chain) == IF chain[1].kind = "group" THEN {chain[1].name} ELSE {}
=============================================================================
