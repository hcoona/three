--------------------------- MODULE CheckInventory ---------------------------
EXTENDS CheckoutInventory

VARIABLES source, state, registered, covered
Init ==
    /\ source = "tracked" /\ state = "project" /\ registered = TRUE /\ covered = TRUE
Next ==
    \/ /\ source' \in {"tracked", "added", "ignored"}
       /\ UNCHANGED <<state, registered, covered>>
    \/ /\ state' \in {"project", "outside", "unresolved", "absent", "unseen"}
       /\ UNCHANGED <<source, registered, covered>>
    \/ /\ registered' = ~registered /\ UNCHANGED <<source, state, covered>>
    \/ /\ covered' = ~covered /\ UNCHANGED <<source, state, registered>>

File == "Orders/Client/package.json"
Deleted == "Orders/Gone.csproj"
Claim(p) == [path |-> p, owner |-> "Orders", isPrimary |-> FALSE]
Claims == IF registered THEN {Claim(File)} ELSE {}
Tracked == IF source = "tracked" THEN {File} ELSE {}
Added == IF source = "added" THEN {File} ELSE {}
Seen == IF state = "unseen" THEN {} ELSE {File}
Evidence == [p \in Seen \cup {Deleted} |-> IF p = Deleted THEN "absent" ELSE state]
Owners == [p \in {File, Deleted} |-> "Orders"]
Run(cs) == Inventory(covered, Tracked, Added, cs, Evidence, Owners)
Report == Run(Claims)
InScope == source # "ignored" \/ registered
Complete == covered /\ (~InScope \/ state # "unseen")

CurrentFile ==
    /\ (File \in Report.unregistered) <=> (InScope /\ state = "project" /\ ~registered)
    /\ (File \in Report.conflicting) <=> (registered /\ state = "outside")
    /\ (File \in Report.unresolved) <=> (InScope /\ state = "unresolved")
    /\ (File \in Report.missing) <=> (Complete /\ registered /\ state = "absent")

\* An unresolved file does not suppress a separate known absence.
\* A gap in enumeration does, even if other files have been inspected.
ScanCoverage ==
    /\ Report.complete = Complete
    /\ (Deleted \in Run(Claims \cup {Claim(Deleted)}).missing) <=> Complete

SkipAdditions(tracked, additions, claims) == tracked \cup PathsOf(claims)
SkipIgnoredClaims(tracked, additions, claims) == tracked \cup additions
TrustListing(paths, evidence) == paths \cap DOMAIN evidence
TrustExitCode(done, paths, evidence) == paths \subseteq DOMAIN evidence
SkipUnseen(done, paths, evidence) == done
=============================================================================
