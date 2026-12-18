------------------------- MODULE ReloadProtocol ----------------------------
EXTENDS Naturals, Sequences

\* RELOAD-001. Both components keep their own state and transition rules.
CONSTANT Strategies
VARIABLES fs, nextId, mutations, fault, providerDisposed, watchReq,
          hasFileId, activeCallbacks, tok
Watch == INSTANCE PollingChangeToken WITH MaxMutations <- 2
VARIABLES target, policy, history, last, pending, calls
Options == INSTANCE SerialOracle

VARIABLES strategy, phase, edits, lookup, opened, failures
watchState == <<fs, nextId, mutations, fault, providerDisposed, watchReq,
                hasFileId, activeCallbacks, tok>>
optionState == <<target, policy, history, last, pending, calls>>
vars == <<watchState, optionState, strategy, phase, edits, lookup, opened, failures>>

\* Forget watch internals, metadata and the monitor's scheduling.
Snapshots == [i \in DOMAIN history |-> <<opened[i], history[i].value>>]
Entries == [i \in DOMAIN calls |-> history[calls[i]].value]
Service == INSTANCE ConfigReload
    WITH writes <- edits, reads <- Snapshots, notices <- Entries

Init ==
    /\ Watch!Init /\ watchReq = Watch!WatchExactA
    /\ fs[Watch!PathAppA].kind = "FILE" /\ fault = "none"
    /\ hasFileId /\ activeCallbacks
    /\ Options!SerialInit /\ target = "default"
    /\ strategy \in Strategies /\ phase = "bind"
    /\ edits = <<>> /\ lookup = 0 /\ opened = <<>> /\ failures = {}

\* The live sample starts at A (bytes 7,8). Appending 5 means A; swapping
\* in an equal-length file of nines means B. A swap only changes the inode.
Write(v) ==
    /\ phase # "bind"
    /\ IF v = "A" THEN Watch!ModifyChildInPlace ELSE Watch!SameMtimeSameSizeFileSwap
    /\ edits' = Append(edits, v)
    /\ UNCHANGED <<strategy, phase, lookup, opened, failures, optionState>>
Writer == \E v \in {"A", "B"} : Write(v)
Current == IF tok[2].created THEN 2 ELSE 1

\* At most one transient polling error and one failed successor baseline.
\* Only fail the latter after both writes: two firings then suffice.
Interrupt ==
    /\ fault = "none" /\ phase \notin failures
    /\ \/ phase = "watch" /\ mutations > 0
       \/ phase = "arm" /\ mutations = 2 /\ ~tok[2].created
    /\ Watch!SetFault("transport")
    /\ failures' = failures \cup {phase}
    /\ UNCHANGED <<strategy, phase, edits, lookup, opened, optionState>>

AfterArm == IF strategy = "late" THEN "notify" ELSE "lookup"
Bind ==
    /\ phase = "bind" /\ Watch!RegisterCallback(1, "cb1")
    /\ phase' = "watch"
Poll ==
    /\ phase = "watch" /\ Watch!Poll(Current)
    /\ phase' = IF fault # "none" THEN "retry"
                ELSE IF tok'[Current].hasChanged THEN "deliver" ELSE "watch"
Deliver ==
    /\ phase = "deliver" /\ Watch!DeliverCallback(Current, "cb1")
    /\ phase' = IF strategy = "late" THEN "lookup" ELSE "arm"
Arm ==
    /\ phase = "arm"
    \* A third token is outside the two-write horizon. Its baseline can
    \* no longer differ from a future poll, and this capture cannot fail.
    /\ IF tok[2].created THEN UNCHANGED watchState ELSE Watch!OnChangeCreateSuccessor
    /\ phase' = IF fault # "none" THEN "recover" ELSE AfterArm
Recover ==
    /\ phase \in {"retry", "recover"} /\ Watch!SetFault("none")
    /\ phase' = IF phase = "retry" THEN "watch" ELSE AfterArm
Resume ==
    /\ phase = "resume"
    /\ IF Len(history) = 1
       THEN /\ Watch!RegisterCallback(2, "cb1") /\ phase' = "watch"
       ELSE /\ UNCHANGED watchState /\ phase' = "quiet"
TokenStep ==
    /\ Bind \/ Poll \/ Deliver \/ Arm \/ Recover \/ Resume
    /\ UNCHANGED <<lookup, opened, optionState>>

Lookup ==
    /\ phase = "lookup" /\ lookup' = mutations /\ phase' = "open"
    /\ UNCHANGED <<watchState, opened, optionState>>
Read ==
    /\ phase = "open"
    /\ LET bytes == fs[Watch!PathAppA].bytes
           value == IF bytes[Len(bytes)] = 9 THEN "B" ELSE "A"
           old == strategy = "stale"
       IN  /\ opened' = Append(opened, IF old THEN lookup ELSE mutations)
           /\ Options!Admit(Options!Sample(target, IF old THEN edits[lookup] ELSE value, 2))
    /\ phase' = IF strategy = "late" THEN "arm" ELSE "notify"
    /\ UNCHANGED <<watchState, lookup>>
Dispatch ==
    /\ phase = "notify"
    /\ IF pending = {} THEN UNCHANGED optionState
       ELSE \E i \in pending : Options!Enter(i)
    /\ phase' = "resume"
    /\ UNCHANGED <<watchState, lookup, opened>>

Step ==
    /\ TokenStep \/ Lookup \/ Read \/ Dispatch
    /\ UNCHANGED <<strategy, edits, failures>>
Next == Writer \/ Interrupt \/ Step \/ (phase = "quiet" /\ UNCHANGED vars)
Protocol == Init /\ [][Next]_vars /\ WF_vars(Step)

LocalSafety ==
    /\ Watch!TokenContractSafety /\ Watch!FalsePositiveIsolation
    /\ Options!Exact /\ Options!Ordered
WatchSteps == [][Watch!Next]_watchState
OptionSteps == [][Options!SerialNext]_optionState
WatchProgress == Watch!QuiescentEventualNotification
OptionProgress == [](pending # {} => <>(pending = {}))

StartsEmpty == phase = "bind" => Service!Init
Refines == [][Service!Next]_Service!vars
ExactPrefix == Service!ExactPrefix
Settles == Service!Settles
Converges == Service!Converges
=============================================================================
