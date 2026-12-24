-------------------------- MODULE ObservedRows ------------------------------
EXTENDS UpdateHttpExamples, FiniteSets

\* FED-002: do not let set conversion hide a missing or repeated example.
CONSTANT Observations
Row == Observations[1]
DeploymentSet == {Row.deploy[i] : i \in DOMAIN Row.deploy}
ExchangeSet == {Row.exchange[i] : i \in DOMAIN Row.exchange}
AllInputs == /\ checked /\ Len(Observations) = 1
             /\ Len(Row.deploy) = 3 /\ Cardinality(DeploymentSet) = 3
             /\ Len(Row.exchange) = 6 /\ Cardinality(ExchangeSet) = 6

\* checked is true initially and never changes. A state-level disagreement
\* gives an invariant violation, not a constant configuration error.
ResponsesAgree == checked /\ ExamplesAgree
=============================================================================
