-------------------------- MODULE CheckEvidence -----------------------------
EXTENDS CatalogOwnership

\* Vary project evidence and deployment records independently of registration.
VARIABLES evidence, registered, example
Examples == {"absent", "sample", "other", "match", "mixed", "changed",
             "noLockedDigest", "noFileDigest", "neitherDigest"}
Init ==
    /\ evidence = [usable |-> TRUE, declaration |-> TRUE, projectUse |-> FALSE,
                   configuration |-> FALSE]
    /\ registered = TRUE
    /\ example = "absent"
Next ==
    \/ /\ \E field \in DOMAIN evidence :
              evidence' = [evidence EXCEPT ![field] = ~@]
       /\ UNCHANGED <<registered, example>>
    \/ /\ registered' = ~registered
       /\ UNCHANGED <<evidence, example>>
    \/ /\ example' \in Examples
       /\ UNCHANGED <<evidence, registered>>

Sample == "Orders/tests/fixtures/Orders.csproj"
File == IF example = "sample" THEN Sample ELSE "Orders/.agents/skills/review-adr/apm.yml"
Other == "Orders/.agents/skills/review-adr/copy/apm.yml"
RecordedPaths ==
    CASE example \in {"absent", "sample"} -> {}
      [] example = "other" -> {Other}
      [] example = "mixed" -> {File, Other}
      [] OTHER -> {File}
Deployments == [p \in RecordedPaths |->
    CASE example = "changed" -> "previous"
      [] example \in {"noLockedDigest", "neitherDigest"} -> ""
      [] OTHER -> "current"]
FileDigest == IF example \in {"noFileDigest", "neitherDigest"} THEN "" ELSE "current"
Attribution == DeploymentStatus(File, FileDigest, Deployments)

Claim == [path |-> File, owner |-> "Orders", isPrimary |-> FALSE]
Claims == IF registered THEN {Claim} ELSE {}
Kind == Classify(evidence, Attribution)
Observe(claims) ==
    Discovery(TRUE, {File}, claims, [p \in {File} |-> Kind],
              [p \in PathsOf(claims) |-> "Orders"])
Scan(claims) == Observe(claims)
Report == Scan(Claims)

\* Independent conditions for a positive finding in either direction.
NoRecord == example \in {"absent", "sample", "other"}
Verified == example \in {"match", "mixed"}
ExactOrigin ==
    /\ (Attribution = "none") <=> NoRecord
    /\ (Attribution = "verified") <=> Verified
    /\ (Attribution = "disputed") <=> (~NoRecord /\ ~Verified)
IsProject ==
    /\ evidence.usable /\ NoRecord
    /\ evidence.declaration \/ evidence.projectUse
Outside ==
    /\ ~evidence.projectUse
    /\ Verified
       \/ (NoRecord /\ evidence.usable /\ evidence.configuration /\ ~evidence.declaration)

FindingsMatchEvidence ==
    /\ (Kind = "project") <=> IsProject
    /\ (Kind = "outside") <=> Outside
    /\ (Kind = "unresolved") <=> (~IsProject /\ ~Outside)
    /\ (File \in Report.unregistered) <=> (IsProject /\ ~registered)
    /\ (File \in Report.conflicting) <=> (Outside /\ registered)
    /\ (File \in Report.unresolved) <=> (~IsProject /\ ~Outside)
    /\ AccountedFor(Report) <=> ((IsProject /\ registered) \/ (Outside /\ ~registered))

LookupNeedsEvidence ==
    Registration({File}, Claims, Report, File) = IF IsProject THEN Claims ELSE {}

\* Uncertainty at one path cannot prevent reporting a known absence.
SeparateAbsence ==
    LET absent == [Claim EXCEPT !.path = "Orders/Missing.csproj"]
    IN  /\ Report.missing = {}
        /\ Scan(Claims \cup {absent}).missing = {absent.path}

\* Deliberate mistakes in classification and direct lookup.
TrustSameContent ==
    IF \E p \in DOMAIN Deployments : DigestMatches(FileDigest, Deployments[p])
    THEN "verified" ELSE DeploymentStatus(File, FileDigest, Deployments)
IgnoreDrift(actual, recorded) == actual # "" /\ recorded # ""
TrustEmptyDigests(actual, recorded) == actual = recorded
TrustFixturePath ==
    IF File = Sample THEN "outside" ELSE Classify(evidence, Attribution)
TrustConfiguration ==
    IF evidence.configuration THEN "outside" ELSE Classify(evidence, Attribution)
TrustCopiedName ==
    IF Verified /\ evidence.declaration THEN "project" ELSE Classify(evidence, Attribution)
GuessFromCatalog ==
    LET finding == Classify(evidence, Attribution)
    IN IF registered /\ finding = "unresolved" THEN "project" ELSE finding
ReturnUnresolved(fs, cs, report, p) ==
    IF p \in fs \ (report.conflicting \cup report.misplaced) THEN ClaimsFor(cs, p) ELSE {}
SuppressMissing(cs) ==
    IF Kind = "unresolved" THEN [Observe(cs) EXCEPT !.missing = {}] ELSE Observe(cs)
=============================================================================
