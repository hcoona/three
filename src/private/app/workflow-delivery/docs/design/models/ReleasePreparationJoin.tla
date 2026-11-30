----------------------- MODULE ReleasePreparationJoin -----------------------
EXTENDS Naturals, Sequences, FiniteSets, ReleaseRules

Ports == INSTANCE DeliveryPortAlgebra

VARIABLES scenario, slot, channel, mode, requestVersion, producerVersion
vars == <<scenario, slot, channel, mode, requestVersion, producerVersion>>

Roster == <<"linux-x64", "linux-arm64", "win-x64", "osx-x64", "osx-arm64">>
Slots == 1..Len(Roster)
Rids == {Roster[i] : i \in Slots}
Archive(rid) == rid
Files == {Archive(rid) : rid \in Rids}
Request == [execution |-> <<"run", 1>>, unit |-> "portable-fixture",
            revision |-> "source-control", inputs |-> "frozen-inputs",
            coordinate |-> [version |-> requestVersion], files |-> Files,
            channel |-> channel, destination |-> "originals", mode |-> mode,
            clearance |-> "first"]
LeftSubject == Ports!LeftUnitSubject(Request)
NativeIdentity == [pkgName |-> "portable-fixture", version |-> requestVersion, notesReady |-> TRUE]

CheckSet == {"publish", "contents", "clean-consumer"}
Asset(k) == [length |-> k, digest |-> <<k, "qualified">>]
Part(i) == [producer |-> Roster[i], delivery |-> Roster[i], subject |-> LeftSubject,
            version |-> producerVersion, file |-> Archive(Roster[i]),
            passed |-> CheckSet, original |-> Asset(i), received |-> Asset(i),
            present |-> TRUE]
Clean == [i \in Slots |-> Part(i)]
Other == IF slot = 1 THEN 2 ELSE 1

Faulted ==
    CASE scenario = "ordered" -> Clean
      [] scenario = "reversed" -> [i \in Slots |-> Clean[Len(Roster) + 1 - i]]
      [] scenario = "missing" -> SubSeq(Clean, 1, slot - 1) \o SubSeq(Clean, slot + 1, Len(Roster))
      [] scenario = "duplicate" -> Append(Clean, Clean[slot])
      [] scenario = "substituted" -> [Clean EXCEPT ![slot] = Clean[Other]]
      [] scenario = "unexpected" -> [Clean EXCEPT ![slot].producer = "unplanned"]
      [] scenario = "wrong-delivery" -> [Clean EXCEPT ![slot].delivery = Roster[Other]]
      [] scenario = "stale-run" -> [Clean EXCEPT ![slot].subject.execution = <<"earlier", 1>>]
      [] scenario = "stale-attempt" -> [Clean EXCEPT ![slot].subject.execution = <<"run", 2>>]
      [] scenario = "wrong-revision" -> [Clean EXCEPT ![slot].subject.revision = "other-revision"]
      [] scenario = "wrong-inputs" -> [Clean EXCEPT ![slot].subject.inputs = "other-inputs"]
      [] scenario = "wrong-unit" -> [Clean EXCEPT ![slot].subject.unit = "other-unit"]
      [] scenario = "wrong-channel" -> [Clean EXCEPT ![slot].subject.channel = "other-channel"]
      [] scenario = "wrong-mode" -> [Clean EXCEPT ![slot].subject.mode = "other-mode"]
      [] scenario = "wrong-version" -> [Clean EXCEPT ![slot].version =
            IF requestVersion = "1.0.0" THEN "2.0.0" ELSE "1.0.0"]
      [] scenario = "unanimous-wrong-version" -> Clean
      [] scenario = "failed-check" -> [Clean EXCEPT ![slot].passed = CheckSet \ {"clean-consumer"}]
      [] scenario = "wrong-output" -> [Clean EXCEPT ![slot].file = Clean[Other].file]
      [] scenario = "missing-original" -> [Clean EXCEPT ![slot].present = FALSE]
      [] scenario = "wrong-length" -> [Clean EXCEPT ![slot].received.length = 0]
      [] scenario = "wrong-bytes" -> [Clean EXCEPT ![slot].received.digest = <<slot, "other-digest">>]

Positives == {"ordered", "reversed"}
Scenarios == Positives \cup {"missing", "duplicate", "substituted", "unexpected", "wrong-delivery",
    "stale-run", "stale-attempt", "wrong-revision", "wrong-inputs", "wrong-unit",
    "wrong-channel", "wrong-mode", "wrong-version", "unanimous-wrong-version",
    "failed-check", "wrong-output",
    "missing-original", "wrong-length", "wrong-bytes"}

Seen(parts) == {parts[i].producer : i \in DOMAIN parts}
BoundPart(subject, version, p) ==
    /\ p.delivery = p.producer /\ p.subject = subject /\ p.version = version
    /\ p.file = Archive(p.producer) /\ p.passed = CheckSet
    /\ p.present /\ p.received = p.original
JoinValid(subject, version, files, parts) ==
    /\ Len(parts) = Cardinality(Rids) /\ Seen(parts) = Rids
    /\ {parts[i].file : i \in DOMAIN parts} = files
    /\ \A i \in DOMAIN parts : BoundPart(subject, version, parts[i])
Join(subject, identity, files, parts) ==
    LET valid == JoinValid(subject, identity.version, files, parts)
    IN [unitSubject |-> subject, origin |-> "release", complete |-> valid, clean |-> valid,
        nativeIdentity |-> identity, originals |->
           IF valid THEN [f \in files |->
              parts[CHOOSE i \in DOMAIN parts : parts[i].file = f].received]
           ELSE [f \in {} |-> f]]

LeftJoined == Join(LeftSubject, NativeIdentity, Files, Faulted)
Joined == [subject |-> Request, origin |-> LeftJoined.origin,
           complete |-> LeftJoined.complete, clean |-> LeftJoined.clean,
           originals |-> LeftJoined.originals]
Bound == Qualified(Request, Joined, Request.revision, Joined.originals)
SelectedRoute == Route(Request, Bound, {channel}, "missing")

Init == /\ scenario \in Scenarios /\ slot \in Slots
        /\ channel \in {"official", "buddy"} /\ mode \in {"live", "dry"}
        /\ requestVersion \in {"1.0.0", "2.0.0"} /\ producerVersion \in {"1.0.0", "2.0.0"}
        /\ (producerVersion # requestVersion) <=> (scenario = "unanimous-wrong-version")
Spec == Init /\ [][UNCHANGED vars]_vars

JoinRefinesPreparation ==
    /\ Bound <=> scenario \in Positives
    /\ Ports!ValidLeftPrepEnvelope(Request, LeftJoined, Request.revision, Files) <=> Bound
    /\ Bound => Joined.originals = [f \in Files |->
                     Asset(CHOOSE i \in Slots : Archive(Roster[i]) = f)]
RoutingDiscipline ==
    /\ SelectedRoute = (IF scenario \notin Positives THEN "blocked"
                         ELSE IF mode = "dry" THEN "simulation" ELSE "publisher")
    /\ PublisherAccess(Request, SelectedRoute, Bound, {channel}, TRUE, "isolated-publisher")
          <=> (scenario \in Positives /\ mode = "live")
    /\ ~PublisherAccess(Request, SelectedRoute, Bound, {channel}, TRUE, "build-or-CI")

\* An output-name union loses duplicate deliveries and byte binding.
OutputUnionSuffices ==
    {Faulted[i].file : i \in DOMAIN Faulted} = Files => Bound

UploadOps == [i \in Slots |-> Archive(Roster[i])]
DestOps == <<"container">> \o UploadOps
DestSet == Files \cup {"container"}
Profile == Ports!MakeRightProfile({"buddy", "official"}, {"buddy", "official"},
    "unpriv-always", "served-bytes", DestOps,
    [op \in DestSet |-> IF op = "container" THEN {} ELSE {"container"}],
    [op \in DestSet |-> IF op = "container" THEN {} ELSE {op}],
    (SUBSET Files \ {{}}) \cup {DestSet})
Target(prep) == Ports!BindTargetEnvelope(Profile, channel = "official",
    Request.destination, Request, prep, Request.revision, Files)
TargetBinding ==
    LET target == Target(LeftJoined)
        noNotes == [LeftJoined EXCEPT !.nativeIdentity.notesReady = FALSE]
    IN /\ target.bound <=> Bound
       /\ target.bound => target.selectedOriginals = LeftJoined.originals
       /\ target.coordinate.version = Request.coordinate.version
       /\ Target(noNotes).bound <=> (Bound /\ channel = "buddy")
       /\ Ports!SelectRoute(Profile, Request, target.bound, {channel}, "missing") = SelectedRoute

\* The existing recovery law requires the whole set to reproduce even if an
\* interrupted earlier upload left only a subset missing. Served completion
\* separately requires all five originals, not a successful upload receipt.
RecoveryAndReadback ==
    LET prior == [Request EXCEPT !.execution = <<"prior", 1>>]
        expected == [f \in Files |-> Asset(CHOOSE i \in Slots : Archive(Roster[i]) = f)]
        partial == [f \in Files \ {Archive(Roster[slot])} |-> expected[f]]
        changed == [expected EXCEPT ![Archive(Roster[slot])].digest = <<slot, "other-digest">>]
        observed == [op \in DestSet |-> IF op = Archive(Roster[slot]) THEN "missing" ELSE "established"]
        conflict == [observed EXCEPT ![Archive(Roster[Other])] = "conflict"]
    IN /\ Ports!IsValidRightProfile(Profile, Files)
       /\ Ports!MissingOps(Profile, observed) = {Archive(Roster[slot])}
       /\ Ports!AggregateObsState(Profile, observed) = "missing"
       /\ Ports!AggregateObsState(Profile, conflict) = "conflict"
       /\ FreshRecoveryOf(prior, Request, "manual-dispatch", expected = expected)
              <=> (mode = "live")
       /\ ~FreshRecoveryOf(prior, Request, "manual-dispatch", changed = expected)
       /\ PositiveProof("originals", TRUE, TRUE, partial = expected, "upload-ack") = "no-proof"
       /\ PositiveProof("originals", TRUE, TRUE, expected = expected, "readback") = "served-originals"
=============================================================================
