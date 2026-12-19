-------------------------- MODULE ImpactOracle -----------------------------
EXTENDS ChangeImpact, TLC

\* Six scope fixture plus a standalone component. C is nested under P
\* but both are direct members of G. J is a contract between C and S.
R == <<>>
G == <<"Team">>
P == Append(G,"Parent")
C == Append(P,"Child")
J == <<"Joint">>
S == <<"Peer">>
U == <<"Spare">>
Roots == {R,G,P,C,J,S,U}
Community == {G,P,C,J,S}
VARIABLES edit, prior
Init ==
    /\ edit \in {"empty","add","delete","move","shared","nested","peer","joint",
                 "config","extra","basis"}
    /\ prior \in {"none","valid","broken"}
Next == UNCHANGED <<edit,prior>>

\* The extra link on Spare's refinement and Child's secondary basis
\* are explicit references, not membership or new inheritance.
Edges == {<<G,P>>,<<G,C>>,<<J,C>>,<<J,S>>}
Files(o) == CASE o = U -> {"extra"} [] o = C -> {"basis"} [] OTHER -> {}
Seed == CASE edit \in {"add","move"} -> {U}
          [] edit = "extra" -> {R}
          [] edit = "shared" -> {G}
          [] edit = "nested" -> {C}
          [] edit \in {"peer","basis"} -> {S}
          [] edit = "joint" -> {J}
          [] OTHER -> {}
Graph == [seeds |-> Seed, edges |-> Edges,
          routes |-> {[owner |-> o, files |-> Files(o)] : o \in Roots}]
Inputs(ok) == [valid |-> ok, components |-> {[id |-> o] : o \in {P,C,S,U}}]
Answer == Plan(Inputs(prior = "valid"), Inputs(TRUE), prior # "none", Roots, {edit}, Graph)

Want == CASE edit \in {"add","move"} -> {U}
          [] edit = "extra" -> {R}
          [] edit \in {"empty","delete","config"} -> {}
          [] OTHER -> Community
WantRefs == CASE edit = "basis" -> {C} [] edit = "extra" -> {U} [] OTHER -> {}
WantView == [scopes |-> Want, guides |-> IF Want = {} THEN {} ELSE Want \cup {R},
             references |-> WantRefs]
ExactPlan ==
    /\ Answer.show = (prior # "broken")
    /\ Answer.work = IF prior = "broken" THEN {} ELSE Roots
    /\ Answer.impact = IF prior = "broken" THEN {} ELSE {WantView}
    /\ Answer.comparison = IF prior = "valid"
           THEN {[known |-> TRUE, added |-> {}, removed |-> {}]} ELSE {}
Flag(items, owner) == IF owner \in items THEN 1 ELSE 0
Bits(items) == <<Flag(items,R),Flag(items,G),Flag(items,P),Flag(items,C),
                 Flag(items,J),Flag(items,S),Flag(items,U)>>
Emit ==
    LET impact == Answer.impact
    IN PrintT(<<edit,prior,IF Answer.show THEN 1 ELSE 0,
         Bits(UNION {i.scopes : i \in impact}), Bits(UNION {i.guides : i \in impact}),
         Bits(UNION {i.references : i \in impact}), Bits(Answer.work)>>)

NoExpansion(seen,edges) == seen
UseHints(roots,related) == related
TrustOld(requested,old) == TRUE
=============================================================================
