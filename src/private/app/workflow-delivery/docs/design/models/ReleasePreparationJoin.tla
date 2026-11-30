----------------------- MODULE ReleasePreparationJoin -----------------------
EXTENDS Naturals, Sequences, FiniteSets, ReleaseRules

Ports == INSTANCE DeliveryPortAlgebra
CONSTANT Weaken

VARIABLES layout, channel, mode, run, attempt, receipts, failed, duplicate, decision
vars == <<layout, channel, mode, run, attempt, receipts, failed, duplicate, decision>>
fixed == <<layout, channel, mode>>

Producers == <<"linux-x64", "linux-arm64", "win-x64", "osx-x64", "osx-arm64">>
Rids == {Producers[i] : i \in DOMAIN Producers}
RetryProducer == Producers[1]
Extra == "manifest"
OwnerFiles(p) ==
    {p} \cup IF (p = RetryProducer /\ layout # "portable") \/
                 (p = Producers[2] /\ layout = "overlap")
             THEN {Extra} ELSE {}
Files == UNION {OwnerFiles(p) : p \in Rids}
Digest(f) == <<f, "qualified">>
Originals == [f \in Files |-> Digest(f)]
Empty == [p \in {} |-> p]
Execution == <<run, attempt>>
Receipt(p) == [execution |-> Execution, files |-> [f \in OwnerFiles(p) |-> Digest(f)]]

Init ==
    /\ layout \in {"portable", "multi-file", "overlap"}
    /\ channel \in {"official", "buddy"} /\ mode \in {"live", "dry"}
    /\ run = 1 /\ attempt = 1 /\ receipts = Empty
    /\ failed = FALSE /\ duplicate = FALSE /\ decision = "pending"

LiveRerun == mode = "live" /\ attempt # 1
EntryAllowed == ~LiveRerun \/ Weaken = "live-rerun"
CanCollect == decision = "pending" /\ EntryAllowed
Settled == DOMAIN receipts \cup (IF failed THEN {RetryProducer} ELSE {}) = Rids

Deliver(p) ==
    /\ CanCollect /\ p \notin DOMAIN receipts
    /\ ~(p = RetryProducer /\ failed)
    /\ receipts' = [q \in DOMAIN receipts \cup {p} |->
                        IF q = p THEN Receipt(p) ELSE receipts[q]]
    /\ UNCHANGED <<fixed, run, attempt, failed, duplicate, decision>>

FailProducer ==
    /\ CanCollect /\ run = 1 /\ attempt = 1
    /\ RetryProducer \notin DOMAIN receipts /\ ~failed
    /\ failed' = TRUE
    /\ UNCHANGED <<fixed, run, attempt, receipts, duplicate, decision>>

\* Preserve previous receipts to challenge the join independently of the
\* concrete workflow's earlier attempt-bound plan handoff.
Rerun(keepSuccessful) ==
    /\ run = 1 /\ attempt = 1 /\ failed /\ Settled
    /\ decision \in {"pending", "refused"}
    /\ attempt' = 2 /\ failed' = FALSE /\ duplicate' = FALSE
    /\ receipts' = IF keepSuccessful THEN receipts ELSE Empty
    /\ decision' = "pending"
    /\ UNCHANGED <<fixed, run>>

FreshDispatch ==
    /\ decision = "refused" /\ run = 1
    /\ run' = 2 /\ attempt' = 1 /\ receipts' = Empty
    /\ failed' = FALSE /\ duplicate' = FALSE /\ decision' = "pending"
    /\ UNCHANGED fixed

InterruptPublication ==
    /\ run = 1 /\ mode = "live" /\ layout = "portable" /\ decision = "accepted"
    /\ decision' = "partial"
    /\ UNCHANGED <<fixed, run, attempt, receipts, failed, duplicate>>

RecoverRetained(intact) ==
    /\ decision = "partial"
    /\ run' = 2 /\ attempt' = 1
    /\ decision' = IF intact /\ ~duplicate /\ attempt = 1 /\
                       \A p \in Rids : receipts[p] = Receipt(p)
                   THEN "recovered" ELSE "refused"
    /\ UNCHANGED <<fixed, receipts, failed, duplicate>>

DuplicateDelivery ==
    /\ CanCollect /\ Settled /\ DOMAIN receipts = Rids /\ ~duplicate
    /\ duplicate' = TRUE
    /\ UNCHANGED <<fixed, run, attempt, receipts, failed, decision>>

DamageTransfer(removeFile) ==
    /\ CanCollect /\ Settled /\ RetryProducer \in DOMAIN receipts
    /\ LET files == receipts[RetryProducer].files
           f == IF layout = "portable" THEN RetryProducer ELSE Extra
       IN /\ f \in DOMAIN files /\ files[f] = Digest(f)
          /\ receipts' = [receipts EXCEPT ![RetryProducer].files =
               IF removeFile THEN [a \in DOMAIN files \ {f} |-> files[a]]
               ELSE [files EXCEPT ![f] = <<f, "changed">>]]
    /\ UNCHANGED <<fixed, run, attempt, failed, duplicate, decision>>

DeliveredFiles == UNION {DOMAIN receipts[p].files : p \in DOMAIN receipts}
RosterDisjoint == \A p, q \in Rids : p # q => OwnerFiles(p) \cap OwnerFiles(q) = {}
MatchesRoster ==
    \A p \in DOMAIN receipts : DOMAIN receipts[p].files = OwnerFiles(p)
JoinedOriginals ==
    [f \in DeliveredFiles |-> receipts[CHOOSE p \in DOMAIN receipts :
        f \in DOMAIN receipts[p].files].files[f]]

\* The weakened configurations remove one guard and keep the downstream checks.
AcceptJoin ==
    /\ DOMAIN receipts = Rids /\ DeliveredFiles = Files /\ MatchesRoster
    /\ (Weaken = "output-union" \/ ~duplicate)
    /\ (Weaken = "overlap" \/ RosterDisjoint)
    /\ (Weaken = "attempt" \/ \A p \in Rids : receipts[p].execution = Execution)
    /\ (Weaken = "bytes" \/ JoinedOriginals = Originals)

Decide ==
    /\ decision = "pending"
    /\ IF ~EntryAllowed
       THEN decision' = "refused"
       ELSE /\ Settled
            /\ decision' = IF AcceptJoin THEN "accepted" ELSE "refused"
    /\ UNCHANGED <<fixed, run, attempt, receipts, failed, duplicate>>

Next ==
    \/ \E p \in Rids : Deliver(p)
    \/ FailProducer
    \/ \E keepSuccessful \in BOOLEAN : Rerun(keepSuccessful)
    \/ FreshDispatch
    \/ InterruptPublication
    \/ \E intact \in BOOLEAN : RecoverRetained(intact)
    \/ DuplicateDelivery
    \/ \E removeFile \in BOOLEAN : DamageTransfer(removeFile)
    \/ Decide
    \/ decision # "pending" /\ UNCHANGED vars

Spec == Init /\ [][Next]_vars

Request == [execution |-> Execution, unit |-> "portable-fixture",
            revision |-> "source-control", inputs |-> "frozen-inputs",
            coordinate |-> [version |-> "1.0.0"], files |-> Files,
            channel |-> channel, destination |-> "originals", mode |-> mode,
            clearance |-> "first"]
Accepted == decision \in {"accepted", "recovered"}
OriginalExecution == IF decision = "recovered" THEN <<1, 1>> ELSE Execution
LeftJoined == [unitSubject |-> Ports!LeftUnitSubject(Request),
               origin |-> "release", complete |-> Accepted, clean |-> Accepted,
               nativeIdentity |-> [pkgName |-> "portable-fixture",
                                   version |-> "1.0.0", notesReady |-> TRUE],
               originals |-> IF Accepted THEN JoinedOriginals ELSE Empty]
Joined == [subject |-> Request, origin |-> LeftJoined.origin,
           complete |-> LeftJoined.complete, clean |-> LeftJoined.clean,
           originals |-> LeftJoined.originals]
QualifiedJoin == Qualified(Request, Joined, Request.revision, Joined.originals)
RouteFromJoin == Route(Request, QualifiedJoin, {channel}, "missing")

DestOps == <<"container">> \o Producers \o (IF layout = "portable" THEN <<>> ELSE <<Extra>>)
DestSet == Files \cup {"container"}
Profile == Ports!MakeRightProfile({"buddy", "official"}, {"buddy", "official"},
    "unpriv-always", "served-bytes", DestOps,
    [op \in DestSet |-> IF op = "container" THEN {} ELSE {"container"}],
    [op \in DestSet |-> IF op = "container" THEN {} ELSE {op}],
    (SUBSET Files \ {{}}) \cup {DestSet})
Target(prep) == Ports!BindTargetEnvelope(Profile, channel = "official",
    Request.destination, Request, prep, Request.revision, Files)
TargetBound == Target(LeftJoined).bound

ExactlyOnce == TargetBound => ~duplicate /\ DOMAIN receipts = Rids
OneOwnerPerFile == TargetBound =>
    \A f \in Files : \E p \in Rids :
        f \in DOMAIN receipts[p].files /\
        \A q \in Rids \ {p} : f \notin DOMAIN receipts[q].files
NoMixedAttempts == TargetBound => Cardinality({OriginalExecution} \cup
    {receipts[p].execution : p \in DOMAIN receipts}) = 1
ExactOriginals == TargetBound => Target(LeftJoined).selectedOriginals = Originals
NoLiveRerun == LiveRerun => ~TargetBound

BoundaryAgreement ==
    LET withoutNotes == [LeftJoined EXCEPT !.nativeIdentity.notesReady = FALSE]
    IN /\ Ports!IsValidRightProfile(Profile, Files)
       /\ Ports!ValidLeftPrepEnvelope(Request, LeftJoined, Request.revision, Files) = Accepted
       /\ QualifiedJoin = Accepted /\ TargetBound = Accepted
       /\ Target(LeftJoined).coordinate.version = Request.coordinate.version
       /\ Target(withoutNotes).bound = (Accepted /\ channel = "buddy")
       /\ Ports!SelectRoute(Profile, Request, TargetBound, {channel}, "missing") = RouteFromJoin
       /\ RouteFromJoin = (IF ~TargetBound THEN "blocked"
                           ELSE IF mode = "dry" THEN "simulation" ELSE "publisher")
       /\ PublisherAccess(Request, RouteFromJoin, QualifiedJoin, {channel}, TRUE, "isolated-publisher")
              = (TargetBound /\ mode = "live")
       /\ ~PublisherAccess(Request, RouteFromJoin, QualifiedJoin, {channel}, TRUE, "build-or-CI")

\* A fresh run can finish a valid multi-file join after a refused run.
NoFreshMultiFileSuccess == ~(run = 2 /\ layout = "multi-file" /\ mode = "live" /\ TargetBound)
NoRetainedRecoverySuccess == ~(decision = "recovered" /\ TargetBound)
NoDryFullRerunSuccess == ~(mode = "dry" /\ attempt = 2 /\ TargetBound)
=============================================================================
