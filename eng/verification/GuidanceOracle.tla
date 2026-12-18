-------------------------- MODULE GuidanceOracle ----------------------------
EXTENDS CheckPaths, TLC

\* ENG-001. Keep the abstract Lookup and the independent CheckPaths laws.
\* The observer serializes successful snapshots, not a new lookup algorithm.
Queries == << Main, Rule, ViaDocs,
              Row(Append(Suite(Child), "case"), FALSE, Child, TRUE, Append(C, Suite(Child))),
              Row(Append(Suite(Group), "case"), FALSE, Group, TRUE, Append(G, Suite(Group))),
              Row(Parent \o <<"tests-old", "note.md">>, FALSE, Parent, FALSE, P) >>
Locations == << <<>>, Group, Parent, Child, Suite(Child), Suite(Group), Docs >>
Code(paths, path) == CHOOSE i \in DOMAIN paths : paths[i] = path
Bit(flag) == IF flag THEN 1 ELSE 0

Fixtures ==
    /\ query \in {Queries[i] : i \in DOMAIN Queries}
    /\ child = "valid"
    /\ suites = Roots
    /\ obstruction = {}
    /\ localRules \in BOOLEAN
    /\ hasReadmes \in BOOLEAN
Same == UNCHANGED <<query, child, suites, obstruction, localRules, hasReadmes>>

Record ==
    LET owner == CHOOSE s \in Answer.owners : TRUE
        instructions == Answer.instructions
    IN PrintT(<< Code(Queries, query), Bit(localRules), Bit(hasReadmes),
                 Code(Locations, owner.root), Bit(Answer.readmes # {}) >>
              \o [i \in DOMAIN instructions |-> Code(Locations, instructions[i])])
=============================================================================
