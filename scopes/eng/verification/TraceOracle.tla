--------------------------- MODULE TraceOracle ------------------------------
EXTENDS Traceability, TLC

\* Both nested components are direct members of Team. Joint references
\* Child and Peer. Every scope has PRICE-001 and an accepted ADR-0001.
VARIABLES source, link, focus
R == <<>>
G == <<"Team">>
P == Append(G, "Parent")
C == Append(P, "Child")
S == <<"Peer">>
J == <<"Joint">>
Roots == {R, G, P, C, S, J}
Init ==
    /\ source \in {"self","parent","group","repo","peer","joint","participant","manual"}
    /\ link \in {"test","review","cross","proposal"}
    /\ focus \in {"full","child","shared","joint","basis"}
Next == UNCHANGED <<source, link, focus>>

Lender == CASE source = "parent" -> P [] source = "group" -> G
            [] source = "repo" -> R [] source = "peer" -> S
            [] source = "joint" -> J [] OTHER -> C
Route(o) ==
    LET witness == CASE o = C -> Lender
                     [] o = J /\ source = "participant" -> C
                     [] OTHER -> o
        manual == (o \notin {C, S} /\ ~(o = J /\ source = "participant"))
                  \/ (o = C /\ source = "manual")
    IN [owner |-> o, id |-> "PRICE-001", suite |-> witness, manual |-> manual,
        files |-> (IF manual THEN {} ELSE {Append(witness,"test")})
                  \cup (IF o = C THEN {Append(S,"basis")} ELSE {})]
Target == IF link = "cross" THEN S ELSE C
Decision(o) ==
    [owner |-> o, id |-> "ADR-0001", liveRule |-> o # R \/ link # "proposal",
     target |-> [owner |-> IF o = R THEN Target ELSE o, id |-> "PRICE-001"],
     test |-> o = R /\ link # "review"]
Query ==
    [all |-> focus = "full",
     owner |-> CASE focus = "child" -> C [] focus = "joint" -> J [] focus = "basis" -> S [] OTHER -> G,
     file |-> CASE focus = "shared" -> Append(G,"test")
               [] focus = "basis" -> Append(S,"basis") [] OTHER -> <<"unmapped">>]
View == TraceView(Roots, Roots, {Route(o) : o \in Roots}, {Decision(o) : o \in Roots}, Query, TRUE)

\* Expectations by concrete scenario, not by running the decision again.
Good ==
    /\ source \notin {"peer","joint","participant"}
    /\ link # "proposal"
    /\ ~(source = "manual" /\ link = "test")
Ancestors == CASE focus = "full" -> Roots [] focus = "child" -> {R,G,P,C}
               [] focus = "joint" -> {R,J} [] focus = "basis" -> {R,S} [] OTHER -> {R,G}
Promises == CASE focus = "full" -> Roots [] focus = "child" -> {G,P,C,Target}
              [] focus = "joint" -> {J,Target} [] focus = "basis" -> {C,S}
              [] OTHER -> {G,Target} \cup (IF source = "group" THEN {C} ELSE {})
Deciders == {d.owner : d \in View.decisions}
Owners == {r.owner : r \in View.routes}
ExactTrace ==
    /\ View.status = IF Good THEN "ok" ELSE "failed"
    /\ View.guides = IF Good THEN Ancestors ELSE {}
    /\ Deciders = IF Good THEN Ancestors ELSE {}
    /\ Owners = IF Good THEN Promises ELSE {}
Flag(s, o) == IF o \in s THEN 1 ELSE 0
Bits(s) == <<Flag(s,R),Flag(s,G),Flag(s,P),Flag(s,C),Flag(s,S),Flag(s,J)>>
Emit == PrintT(<<source,link,focus,View.status,Bits(View.guides),Bits(Deciders),Bits(Owners)>>)

AnyOwner(a,b) == a.id = b.id
TrustHeading(d) == TRUE
AnySuite(r,roots,suites) == r.manual \/ r.suite \in suites
AllScopes(o,roots) == roots
NoReverse(r,q) == FALSE
=============================================================================
