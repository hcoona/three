------------------------- MODULE ChangeImpact ------------------------------
EXTENDS Traceability, CatalogReview

\* ENG-009. Edges express direct membership and participation, not
\* enclosure. The least closed neighborhood includes the original seeds.
RECURSIVE Reach(_, _)
Reach(seen, edges) ==
    LET more == UNION {{e[1],e[2]} : e \in {p \in edges : p[1] \in seen \/ p[2] \in seen}}
    IN IF more \subseteq seen THEN seen ELSE Reach(seen \cup more, edges)

\* The current observation and Git paths are required. A prior observation
\* is optional, but a supplied one has to match the requested base.
OldSide(requested, prior) == ~requested \/ prior.valid
Selected(roots, related) == roots
Review(roots, paths, graph) ==
    LET active == Reach(graph.seeds, graph.edges)
        chain == UNION {Guides(root, roots) : root \in active}
        refs == {r.owner : r \in {q \in graph.routes : \E p \in paths : References(q,[file |-> p])}}
    IN [scopes |-> active, guides |-> chain, references |-> refs]

Plan(base, current, requested, roots, paths, graph) ==
    LET ready == current.valid /\ OldSide(requested, base)
        view == Review(roots, paths, graph)
    IN [show |-> ready,
        impact |-> IF ready THEN {view} ELSE {},
        comparison |-> IF ready /\ requested THEN {Changes(base, current)} ELSE {},
        work |-> IF ready THEN Selected(roots, view.scopes) ELSE {}]
=============================================================================
