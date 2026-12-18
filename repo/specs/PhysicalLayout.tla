-------------------------- MODULE PhysicalLayout --------------------------
EXTENDS Sequences, Naturals

\* LAYOUT-001: roots use checkout-relative segments. The repository is
\* implicit. Native identity, membership and test conflicts are checked
\* independently before publishing a view.
Parent(r) == SubSeq(r, 1, Len(r) - 2)
Child(roots, r) ==
    IF Len(r) < 2 THEN FALSE
    ELSE r[Len(r)-1] = "scopes" /\ Parent(r) \in roots \cup {<<>>}

\* Finite representatives of exact, case-equivalent and ordinary
\* spellings. The reader maps the whole case-insensitive equivalence
\* class other than "scopes" to the representative "Scopes".
Slot(s) == s \in {"scopes", "Scopes"}
PlacementInputs(git, projects) == git \cup projects

\* Walk only the child slots at the boundary of a scope. Native content
\* can contain unrelated names such as src/scopes or tests/fixtures.
RECURSIVE Located(_, _, _)
Located(roots, owner, suffix) ==
    IF suffix = <<>> THEN FALSE
    ELSE IF ~Slot(Head(suffix)) THEN owner # <<>>
    ELSE IF Head(suffix) # "scopes" THEN FALSE
    ELSE IF Len(suffix) < 3 THEN FALSE
    ELSE LET child == owner \o SubSeq(suffix, 1, 2)
         IN child \in roots /\ Located(roots, child, SubSeq(suffix, 3, Len(suffix)))

Fits(roots, files, repositoryFiles) ==
    /\ \A r \in roots : Child(roots, r)
    /\ \A f \in files \ repositoryFiles : Located(roots, <<>>, f)
=============================================================================
