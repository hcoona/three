---------------------------- MODULE ContextPaths ----------------------------
EXTENDS CatalogOwnership

\* ENG-001. Paths are sequences of segments below the checkout root.
\* The supplied observations concern an ordinary source, directory or
\* test query. Known copies and project declarations have separate checks.
Chain(path) == [i \in 1..(Len(path) + 1) |-> SubSeq(path, 1, i - 1)]

\* via records visited directories absent from the final path after "..".
Usable(query, blocked) == (Prefixes(query.path) \cup query.via) \cap blocked = {}

\* Include unresolved and competing registrations before checking identity.
\* The empty path denotes the repository, which has no catalog entry.
Boundary(scopes, directory) ==
    LET candidates == RegisteredRoots(scopes) \cap Prefixes(directory)
    IN CHOOSE r \in candidates \cup {<<>>} :
        \A other \in candidates : Len(other) <= Len(r)

\* Directories are represented by the path just above tests/. Ordinary
\* file names and runner search paths do not establish additional roots.
LocalSuites(scopes, directories) == RegisteredRoots(scopes) \cap directories

\* Registered directories are required, their direct suites are optional.
\* Never probe a suite through an inaccessible or prohibited owner root.
DirectoryChecks(roots, evidence) ==
    LET present == {r \in roots \cap DOMAIN evidence : evidence[r] = "directory"}
        paths == roots \cup {Append(r, "tests") : r \in present}
        observed == paths \cap DOMAIN evidence
    IN [suites |-> {r \in present :
                      /\ Append(r, "tests") \in observed
                      /\ evidence[Append(r, "tests")] = "directory"},
        invalid |-> {p \in observed :
                        evidence[p] = "prohibited" \/ (p \in roots /\ evidence[p] = "absent")},
        unknown |-> (paths \ observed) \cup {p \in observed : evidence[p] = "unreadable"}]

\* Only an explicit test project declaration supplies evidence of placement.
MisplacedTests(scopes, declaredTests) ==
    {p \in declaredTests :
        LET dir == SubSeq(p, 1, Len(p) - 1)
            root == Boundary(scopes, dir)
        IN root = <<>> \/ Append(root, "tests") \notin Prefixes(dir)}

CheckPlacement(report, scopes, declaredTests) ==
    [report EXCEPT !.misplaced = @ \cup MisplacedTests(scopes, declaredTests)]

\* Locations name the directories containing AGENTS.md or tests/README.md.
Instructions(directory, authored) ==
    SelectSeq(Chain(directory), LAMBDA p : p \in authored)

SuiteGuidance(directory, localTests, readmes) ==
    {r \in localTests \cap readmes : Append(r, "tests") \in Prefixes(directory)}

NoLookup == [owners |-> {}, tests |-> {},
             instructions |-> <<>>, readmes |-> {}]

QueryDirectory(query) ==
    IF query.isDir THEN query.path ELSE SubSeq(query.path, 1, Len(query.path) - 1)

Lookup(snapshot, query) ==
    IF ~Usable(query, snapshot.blocked) THEN NoLookup
    ELSE LET dir == QueryDirectory(query)
             root == Boundary(snapshot.scopes, dir)
             reply == Context(snapshot.complete, snapshot.scopes, root, root \in snapshot.tests)
         IN IF reply.owners = {} THEN NoLookup
            ELSE [owners |-> reply.owners, tests |-> reply.tests,
                  instructions |-> Instructions(dir, snapshot.authored),
                  \* A conflicting descendant can make a suite unsafe for
                  \* collection while its README still applies to siblings.
                  readmes |-> SuiteGuidance(dir, {root} \cap snapshot.tests, snapshot.readmes)]
=============================================================================
