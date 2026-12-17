--------------------------- MODULE CommandResults ---------------------------
EXTENDS ContextPaths

\* A known violation can coexist with gaps in the observations.
Status(complete, valid) ==
    IF ~complete THEN "incomplete" ELSE IF valid THEN "ok" ELSE "failed"

\* An answer is a singleton containing an owner or a confirmed non-owner role.
\* Optional context can be unavailable even with an established owner.
ContextResult(known, available, extras) ==
    LET answer == IF known THEN available ELSE {}
    IN [status |-> Status(known /\ (answer = {} \/ extras), answer # {}),
        answer |-> answer]

\* Preserve the findings for diagnostics even when the scan has gaps.
\* A rejected export cannot supply usable registrations for comparison.
VerificationResult(evaluated, known, scopes, directories, report) ==
    IF ~evaluated THEN [status |-> "incomplete", reports |-> {}, invalid |-> {}, unknown |-> {}]
    ELSE LET paths == DirectoryChecks(RegisteredRoots(scopes), directories)
             complete == known /\ report.complete /\ report.unresolved = {} /\ paths.unknown = {}
             valid == Passes(known, scopes, paths.suites,
                             AccountedFor(report) /\ paths.invalid = {})
         IN [status |-> Status(complete, valid), reports |-> {report},
             invalid |-> paths.invalid, unknown |-> paths.unknown]

ExitCode(status) == IF status = "ok" THEN 0 ELSE 1
=============================================================================
