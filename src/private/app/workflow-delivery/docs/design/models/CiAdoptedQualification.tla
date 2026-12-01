----------------------- MODULE CiAdoptedQualification -----------------------
\* One owner has a native test and can adopt three independently selected
\* checks. Facts, the original plan and partitioned receipts cross the same
\* component boundaries as ordinary CI. A variant is fixed in this instance.
EXTENDS Naturals
VARIABLES coverage, adoption, changed, phase, receipt
vars == <<coverage, adoption, changed, phase, receipt>>

Key(kind) == <<"app", kind, "linux">>
KindOrder == <<"model", "native", "oracle", "replay">>
Kinds == {KindOrder[i] : i \in DOMAIN KindOrder}
Formal == Kinds \ {"native"}
Paths == {"config", "module", "former-module", "checker", "source", "build-props",
          "oracle-test", "driver", "preset", "inert", "unknown"}
Adoptions == {"adopted", "advisory-replay", "none", "invalid"}

CI == INSTANCE CiComponentComposition WITH ctx <- phase, mode <- coverage,
    planAnomaly <- "none", directNodes <- {}, focus <- Key("replay"),
    fault <- IF receipt \in {"foreign-group-plan", "foreign-contract"} THEN "passed" ELSE receipt
Faults == CI!BoundaryFaults \cup {"foreign-group-plan", "foreign-contract"}

\* The basis retains a removed module and an inherited build input. Their
\* surviving consumers are reached through edges supplied by the candidate.
BasisEdges == {<<"former-module", "shared-model">>, <<"build-props", "dependency">>}
CandidateEdges ==
    {<<"module", "shared-model">>, <<"config", "model">>, <<"dependency", "product">>,
     <<"source", "product">>, <<"oracle-test", "oracle">>, <<"driver", "replay">>}
    \cup {<<"shared-model", k>> : k \in Formal}
    \cup {<<"checker", k>> : k \in Formal}
    \cup {<<"product", k>> : k \in {"native", "oracle", "replay"}}
    \cup {<<"preset", k>> : k \in Kinds}

PlanUsing(candidateEdges) ==
    LET nodes == IF adoption \in {"adopted", "advisory-replay"} THEN Kinds ELSE {"native"}
        facts == [provider |-> "project", subject |-> CI!ExpectedSubject,
                  complete |-> adoption # "invalid",
                  pathConsumers |-> [p \in {changed} |->
                      IF p \in {"inert", "unknown"} THEN {} ELSE {p}],
                  accountedPaths |-> {changed} \cap {"inert"},
                  basisEdges |-> BasisEdges, candEdges |-> candidateEdges,
                  candidateNodes |-> nodes, owners |-> [k \in nodes |-> "app"],
                  nodeChecks |-> [k \in nodes |-> {CI!SpecEntry(Key(k), ~(k = "replay" /\ adoption = "advisory-replay"),
                      IF k = "model" THEN "grp-core" ELSE "grp-ext")}],
                  advisoryChecks |-> {}, baselineGroups |-> {"grp-core"}]
    IN CI!ComposeCiPlan(coverage, {changed}, CI!ExpectedSubject, {"project"},
                        [p \in {"project"} |-> facts])
Plan == PlanUsing(CandidateEdges)

\* An independent specification of the owner's obligations. It uses no
\* provider edges, reachability routine, plan or execution observations.
Known == adoption # "invalid" /\ changed # "unknown"
ExpectedKeys ==
    LET native == coverage = "full" \/ changed \in {"source", "build-props", "preset"}
        model == coverage = "full" \/ changed \in {"module", "former-module", "checker", "preset"}
        selected == (IF native THEN {"native"} ELSE {}) \cup
            (IF adoption = "none" THEN {} ELSE
                (IF model \/ changed = "config" THEN {"model"} ELSE {}) \cup
                (IF model \/ native \/ changed = "oracle-test" THEN {"oracle"} ELSE {}) \cup
                (IF model \/ native \/ changed = "driver" THEN {"replay"} ELSE {}))
    IN IF Known THEN {Key(k) : k \in selected} ELSE {}
ExpectedAdvice == IF adoption = "advisory-replay" THEN ExpectedKeys \cap {Key("replay")} ELSE {}
ExpectedWork == ExpectedKeys \ ExpectedAdvice
ExpectedGroups == IF ~Known THEN {} ELSE {"grp-core"} \cup
    (IF ExpectedKeys \ {Key("model")} # {} THEN {"grp-ext"} ELSE {})

Envelopes ==
    LET emitted == CI!EmitGroupEnvelopes(Plan)
        delivered(e) ==
            CASE receipt = "foreign-group-plan" ->
                     [e EXCEPT !.subject.scope.groups = @ \cup {"foreign"}]
              [] receipt = "foreign-contract" /\ e.group = "grp-ext" /\ Key("replay") \in DOMAIN Plan.contracts ->
                     [e EXCEPT !.subject.scope.contracts[Key("replay")] = <<"alternate", Key("replay")>>]
              [] OTHER -> e
    IN {delivered(e) : e \in emitted}
Passes == CI!VerdictFor(Plan, Envelopes)
ReplayOutcomes == {r.outcome : r \in {r \in UNION {e.receipts : e \in Envelopes} : r.check = Key("replay")}}

Init ==
    /\ coverage \in {"selective", "full"} /\ adoption \in Adoptions /\ changed \in Paths
    /\ phase = "unpriv" /\ receipt = "passed"
Next ==
    \/ /\ phase = "unpriv" /\ phase' = "verify" /\ receipt' \in Faults
       /\ UNCHANGED <<coverage, adoption, changed>>
    \/ /\ phase = "verify" /\ UNCHANGED vars
Spec == Init /\ [][Next]_vars

OwnerObligations ==
    /\ Plan.scope = (IF Known THEN coverage ELSE "unresolved")
    /\ Plan.work = ExpectedWork
    /\ Plan.advisory = ExpectedAdvice /\ Plan.groups = ExpectedGroups
    /\ Plan.projects = (IF ExpectedKeys = {} THEN {} ELSE {"app"})

RefinesQualificationAtJoin ==
    phase = "verify" =>
        LET validGroups == CI!ProducerJoinValid(Plan, Envelopes)
            observations == UNION {e.receipts : e \in Envelopes}
            qualified == CI!CQ!Qualifies(Plan.scope, ExpectedWork, CI!PlanSubject(Plan), observations)
            badProducer == receipt \in {"missing-group", "duplicate-group", "extra-group", "foreign-group-plan"} \/
                           (receipt \in {"misplaced-group", "foreign-contract"} /\ Key("replay") \in ExpectedKeys)
            replayNeeded == Key("replay") \in ExpectedWork
        IN /\ Passes = (validGroups /\ qualified)
           /\ Passes = (Known /\ ~badProducer /\ (~replayNeeded \/ receipt = "passed"))
           /\ (ExpectedAdvice # {} /\ receipt \in {"passed", "failed", "skipped"} => ReplayOutcomes = {receipt})

\* Named alternatives drop a real consumer edge or a required observation.
ModelInputsAloneSuffice ==
    PlanUsing(CandidateEdges \ {<<"product", "replay">>}).work = ExpectedWork
NativeInputsAloneSuffice ==
    PlanUsing(CandidateEdges \ {<<"shared-model", "replay">>}).work = ExpectedWork
DeliveredPassesSuffice ==
    (phase = "verify" /\ receipt = "missing" /\ Key("replay") \in ExpectedWork /\
     \A e \in Envelopes : \A r \in e.receipts : r.outcome = "passed") => Passes
OnlyRequiredGroupsSuffice ==
    Known => Plan.groups = {"grp-core"} \cup {Plan.partitionMap[k] : k \in Plan.work}
=============================================================================
