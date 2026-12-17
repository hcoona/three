-------------------------- MODULE CheckDiscovery ----------------------------
EXTENDS CatalogOwnership

Main == "Checkout/Orders/src/Orders.csproj"
Child == "Checkout/Orders/Rules/Orders.Rules.csproj"
Client == "Client/package.json"
Unit == "Checkout/Orders/tests/Orders.UnitTests/Orders.UnitTests.csproj"
Suite == "Checkout/tests/Checkout.EndToEndTests/Checkout.EndToEndTests.csproj"

Component(id) == <<"component", id>>
Group(path) == <<"group", path>>
Claim(path, owner, isPrimary) == [path |-> path, owner |-> owner, isPrimary |-> isPrimary]
Parent == Claim(Main, Component("Orders"), TRUE)
Additional == Claim(Child, Component("Orders"), FALSE)
Promoted == Claim(Child, Component("Orders.Rules"), TRUE)
Standalone == Claim(Client, Component("Client"), TRUE)
ComponentTest == Claim(Unit, Component("Orders"), FALSE)
GroupTest == Claim(Suite, Group("Checkout"), FALSE)
Participant == Claim(Suite, Component("Orders"), FALSE)
Namesake == Claim(Suite, Component("Checkout"), FALSE)
WrongOwners == {Participant, Namesake}

Paths == {Child, Client, Unit, Suite}
Options == {Additional, Promoted, Standalone, ComponentTest, GroupTest} \cup WrongOwners
VARIABLES scanned, observed, registered, nonProjects

Init ==
    /\ scanned = TRUE
    /\ observed = {}
    /\ registered = {}
    /\ nonProjects = {}

Toggle(items, x) == IF x \in items THEN items \ {x} ELSE items \cup {x}

Next ==
    \/ /\ scanned' = ~scanned
       /\ UNCHANGED <<observed, registered, nonProjects>>
    \/ /\ \E p \in Paths : observed' = Toggle(observed, p)
       /\ UNCHANGED <<scanned, registered, nonProjects>>
    \/ /\ \E c \in Options : registered' = Toggle(registered, c)
       /\ UNCHANGED <<scanned, observed, nonProjects>>
    \/ /\ \E p \in {Child, Client} : nonProjects' = Toggle(nonProjects, p)
       /\ UNCHANGED <<scanned, observed, registered>>

Files == observed \cup {Main}
Claims == registered \cup {Parent}
\* A promoted child has its own boundary. Group tests stay at the group.
Local == [p \in Paths \cup {Main} |->
    CASE p = Suite -> Group("Checkout")
      [] p = Client -> Component("Client")
      [] p = Child /\ Promoted \in Claims -> Component("Orders.Rules")
      [] OTHER -> Component("Orders")]
Category(p, excluded) == IF p \in excluded THEN "outside" ELSE "project"
Categories(excluded) == [p \in Files |-> Category(p, excluded)]
Report == Discovery(scanned, Files, Claims, Categories(nonProjects), Local)

\* Derive the expected results from the individual examples.
At(p) == {c \in Claims : c.path = p}
Competing(p) ==
    \/ p = Child /\ {Additional, Promoted} \subseteq Claims
    \/ p = Suite /\ Cardinality(({GroupTest} \cup WrongOwners) \cap Claims) > 1

ExactFindings ==
    /\ Report.complete = scanned
    /\ Report.unresolved = {}
    /\ \A p \in Paths \cup {Main} :
        /\ (p \in Report.unregistered) <=>
            (p \in Files /\ p \notin nonProjects /\ At(p) = {})
        /\ (p \in Report.conflicting) <=>
            (Competing(p) \/ (p \in Files \cap nonProjects /\ At(p) # {}))
        /\ (p \in Report.misplaced) <=>
            (WrongOwners \cap At(p) # {} \/ (p = Child /\ Competing(p)))
        /\ (p \in Report.missing) <=> (scanned /\ p \notin Files /\ At(p) # {})

AllDeclarationsAccountedFor ==
    AccountedFor(Report) <=>
        /\ scanned
        /\ WrongOwners \cap Claims = {}
        /\ \A c \in Claims : c.path \in Files \ nonProjects
        /\ \A p \in Files \ nonProjects : Cardinality(At(p)) = 1

ExactRegistration ==
    \A p \in Paths \cup {Main} :
        Registration(Files, Claims, Report, p) =
            IF p \in Files \ nonProjects /\ ~Competing(p) /\ WrongOwners \cap At(p) = {}
            THEN At(p) ELSE {}

\* After resolving the catalog boundary, a direct lookup only observes
\* this file and the claims at its path. It has no enumeration verdict.
DirectRegistration(p) ==
    LET claims == At(p)
        report == Discovery(FALSE, {p}, claims,
                            [f \in {p} |-> Category(f, nonProjects)],
                            [f \in {p} |-> Local[f]])
    IN Registration({p}, claims, report, p)

LocalRegistration ==
    \A p \in Files : DirectRegistration(p) = Registration(Files, Claims, Report, p)

OnlyPrimaryProjects ==
    PrimaryProjects(Claims) = {c.path : c \in Claims \cap {Parent, Promoted, Standalone}}

\* Each negative configuration changes one observable result.
TrustParent ==
    [Discovery(scanned, Files, Claims, Categories(nonProjects), Local)
        EXCEPT !.unregistered = @ \ {Child}]

RequireRegistrationForAll == Discovery(scanned, Files, Claims, Categories({}), Local)

TreatTestsAsFixtures ==
    Discovery(scanned, Files, Claims, Categories(nonProjects \cup {Unit, Suite}), Local)

AssumeMissing ==
    [Discovery(scanned, Files, Claims, Categories(nonProjects), Local)
        EXCEPT !.missing = PathsOf(Claims) \ Files]

IgnoreOwnerType ==
    LET claims == {[c EXCEPT !.owner = c.owner[2]] : c \in Claims}
        owners == [p \in DOMAIN Local |-> Local[p][2]]
    IN Discovery(scanned, Files, claims, Categories(nonProjects), owners)

TrustParticipant(fs, cs, report, p) ==
    IF p \in fs \ report.conflicting THEN ClaimsFor(cs, p) ELSE {}

RequireCleanInventory(p) ==
    IF AccountedFor(Report) THEN Registration(Files, Claims, Report, p) ELSE {}

AllProjectsAsPrimary(cs) == PathsOf(cs)
=============================================================================
