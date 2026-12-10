-------------------------- MODULE CiDocumentationRoute --------------------------
\* The native providers own the input facts. Explore admission and the host's required
\* join, including ordinary fallback and a failed or substituted producer.
EXTENDS TLC
VARIABLES change, proof, execution
vars == <<change, proof, execution>>

Ordinary == INSTANCE CiComponentComposition WITH ctx <- "verify", mode <- "selective",
    directNodes <- {}, planAnomaly <- "inert-path", focus <- <<"tool", "prepare">>, fault <- "passed"

Changes == {"prose", "package", "verification", "source", "empty", "add", "delete", "rename",
            "mode", "mixed", "full"}
Proofs == {"current", "missing", "untrusted", "foreign-attempt", "stale-tree", "reconfigured"}
Executions == {"ordinary", "docs", "failed-docs", "failed-ordinary", "missing-scope",
               "both", "cancelled", "failed-preflight", "unknown-route"}
Init == /\ change \in Changes /\ proof \in Proofs /\ execution \in Executions
Idle == UNCHANGED vars
Spec == Init /\ [][Idle]_vars

OrdinaryRecords == {"prose", "package", "verification"}
ProductFree == {"prose", "verification"}
VerificationFree == {"prose", "package"}
Classified == OrdinaryRecords \cap ProductFree \cap VerificationFree
Edits == CASE change = "empty" -> {}
           [] change = "mixed" -> {"prose", "source"}
           [] OTHER -> {change}
Route == Ordinary!ValidationRoute(change = "full", Edits, Classified,
    proof \in {"current", "stale-tree", "reconfigured"},
    proof \notin {"stale-tree", "reconfigured"})
Reported == IF execution = "unknown-route" THEN "unknown" ELSE Route
DocsScope == execution \in {"docs", "failed-docs", "both"}
Docs == CASE execution = "failed-docs" -> "failure"
          [] execution \in {"docs", "missing-scope", "both"} -> "success"
          [] OTHER -> "skipped"
Native == CASE execution = "failed-ordinary" -> "failure"
            [] execution \in {"ordinary", "both"} /\ Ordinary!Verdict -> "success"
            [] OTHER -> "skipped"
Preflight == CASE execution = "cancelled" -> "cancelled"
               [] execution = "failed-preflight" -> "failure"
               [] OTHER -> "success"
Pass == Ordinary!ValidationJoin(Reported, Preflight, DocsScope, Docs, Native)

Admission == (Route = "docs") <=> (change = "prose" /\ proof = "current")
RequiredJoin == Pass <=> ((Route = "docs" /\ execution = "docs") \/
                           (Route = "ordinary" /\ execution = "ordinary"))
=============================================================================
