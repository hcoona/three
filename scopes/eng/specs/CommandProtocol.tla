-------------------------- MODULE CommandProtocol ---------------------------
EXTENDS CatalogInputs, CheckoutInventory, CommandResults

\* One recognized invocation after build selection. Observations are fixed
\* for the duration of the call. A failed observation also completes a step.
CONSTANT Requests, Inputs(_)
VARIABLES request, data, received, published
vars == <<request, data, received, published>>
ExportSteps == {"document", "exit"}
Inspection ==
    IF ~AcceptExport(data.evaluation) THEN {}
    ELSE IF request.command = "verify" THEN {"claims", "inventory", "directories"}
         ELSE {"claims", "local"}

\* Reconcile only the requested declaration. Ordinary queries never
\* inspect an independent inventory of other files.
LocalProject(d, p) ==
    LET claims == ClaimsFor(d.claims, p)
        observed == Discovery(FALSE, {p}, claims, d.files, d.owners)
        checked == CheckPlacement(observed, d.scopes, d.declaredTests \cap {p})
    IN Registration({p}, claims, checked, p)

OwnerIdentity(s) == <<s.kind, s.id>>

ProjectInfo(c) ==
    [path |-> SubSeq(c.path, Len(c.owner) + 1, Len(c.path)), primary |-> c.isPrimary]

\* A deployment record can name any file. Check the route before using
\* local evidence, then classify unlocked manifests and ordinary paths.
QueryKind(d) ==
    LET q == d.query
        origin == IF q.isDir THEN "none" ELSE DeploymentStatus(q.path, d.digest, d.deployments)
    IN IF ~Usable(q, d.unreadable) THEN "unresolved"
       ELSE IF ~Usable(q, d.blocked) THEN "blocked"
       ELSE IF origin # "none" THEN
           IF Classify([projectUse |-> d.projectUse], origin) = "outside"
           THEN "deployment" ELSE "unresolved"
       ELSE IF ~q.candidate THEN "ordinary"
       ELSE IF d.files[q.path] = "outside" THEN "configuration"
       ELSE d.files[q.path]

LocalResponse(d, known) ==
    LET q == d.query
        root == Boundary(d.scopes, QueryDirectory(q))
        dirs == DirectoryChecks({root} \ {<<>>}, d.directories)
        snapshot == [complete |-> known, scopes |-> d.scopes, tests |-> dirs.suites,
                     blocked |-> d.blocked \cup d.unreadable, authored |-> {}, readmes |-> {}]
        lookup == Lookup(snapshot, q)
        kind == QueryKind(d)
        outside == kind \in {"configuration", "deployment"}
        reliable == outside \/ kind = "blocked" \/ (known /\ kind # "unresolved")
        project == IF kind = "project" THEN LocalProject(d, q.path) ELSE {}
        answer == IF outside THEN {<<kind, "">>}
                  ELSE IF kind = "ordinary" \/ project # {}
                  THEN {OwnerIdentity(s) : s \in lookup.owners} ELSE {}
        extras == d.guidanceComplete /\
            (outside \/ (dirs.invalid = {} /\ dirs.unknown = {} /\ ~SuiteConflict(d.scopes, root)))
        result == ContextResult(reliable, answer, extras)
    IN [status |-> result.status, answer |-> result.answer,
        tests |-> IF result.answer = {} \/ outside THEN {} ELSE lookup.tests,
        project |-> IF result.answer = {} THEN {} ELSE {ProjectInfo(c) : c \in project}]

VerifyResponse(d, known) ==
    LET scan == Inventory(d.covered, d.tracked, d.added, d.claims, d.files, d.owners)
        checked == CheckPlacement(scan, d.scopes, d.declaredTests)
    IN VerificationResult(TRUE, known, d.scopes, d.directories, checked)

Response(d) ==
    IF ~AcceptExport(d.evaluation) THEN [status |-> "incomplete"]
    ELSE LET known == CompleteClaims(d.evaluation, d.claims, d.identities)
         IN IF request.command = "verify" THEN VerifyResponse(d, known)
            ELSE LocalResponse(d, known)

Init ==
    /\ request \in Requests
    /\ data = Inputs(request)
    /\ received = {}
    /\ published = <<>>

\* Output and exit can arrive in either order. Observations within the
\* selected branch can also finish in any order.
Pending ==
    IF ExportSteps \subseteq received THEN Inspection \ received
    ELSE ExportSteps \ received
Ready == Pending = {}
Open == published = <<>>

Collect ==
    /\ Open /\ \E step \in Pending : received' = received \cup {step}
    /\ UNCHANGED <<request, data, published>>

Publish ==
    /\ Open /\ Ready
    /\ \E body \in {Response(data)} :
         published' = Append(published, [body |-> body, exit |-> ExitCode(body.status)])
    /\ UNCHANGED <<request, data, received>>

Finished == published # <<>> /\ UNCHANGED vars
Next == Collect \/ Publish \/ Finished
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
=============================================================================
