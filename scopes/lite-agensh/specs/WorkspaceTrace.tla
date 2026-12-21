--------------------------- MODULE WorkspaceTrace ---------------------------
EXTENDS WorkspaceCas

\* A finite, externally observed execution. Each row constrains one action
\* from WorkspaceCas or a Git protocol acknowledgment that leaves it unchanged.
CONSTANT Records
VARIABLE cursor

Matches(r) ==
    /\ r.target = targetRef /\ r.peer = peerRef["worker1"]
    /\ IF Len(proposals) = 0
       THEN /\ r.status = "absent" /\ r.head = 0 /\ ~r.requested /\ ~r.contains
            /\ r.review = 0 /\ r.reviewer = "" /\ r.decision = ""
       ELSE LET p == proposals[1] IN
            /\ r.head = p.head /\ r.status = p.status /\ r.requested = p.requested
            /\ r.contains = (p.head \in ancestors[targetRef])
            /\ IF p.approved
               THEN r.review = p.head /\ r.reviewer = "worker2" /\ r.decision = "approve"
               ELSE r.review = 0 /\ r.reviewer = "" /\ r.decision = ""

ChecksPassed(r) ==
    /\ Len(r.checks) = 2
    /\ r.checks[1].stage = "candidate" /\ r.checks[2].stage = "integration"
    /\ r.checks[1].attempt = r.checks[2].attempt
    /\ \A i \in 1..2 : /\ r.checks[i].status = "Passed" /\ r.checks[i].exit = 0
                         /\ r.checks[i].oid = eval.snapHead

CheckResult(c) ==
    CASE c.status = "Running" -> c.exit = -1 /\ c.checkout = 0
      [] c.status = "Passed"  -> c.exit = 0 /\ c.checkout = c.oid /\ c.checkout # 0
      [] c.status \in {"Failed", "TimedOut", "LaunchFailed"} -> c.exit # 0 /\ c.checkout = 0
      [] OTHER -> FALSE

CheckHistory(previous, current) ==
    /\ Len(previous) <= Len(current) /\ Len(current) <= 2
    /\ \A i \in 1..Len(current) : CheckResult(current[i])
    /\ Len(current) >= 1 => current[1].stage = "candidate"
    /\ Len(current) = 2 => current[1].status = "Passed" /\ current[2].stage = "integration"
    /\ \A i \in 1..Len(previous) :
          /\ previous[i].attempt = current[i].attempt
          /\ previous[i].stage = current[i].stage /\ previous[i].oid = current[i].oid
          /\ (previous[i].status # "Running" => previous[i] = current[i])

\* These captures use fast-forward candidates. The old and new OIDs come
\* from the wire; neither is inferred from a controller message.
Wire(r) ==
    /\ r.expected = eval.snapTarget /\ r.replacement = eval.snapHead
    /\ ChecksPassed(r)

Advance(r) ==
    CASE r.event = "init"             -> cursor = 0 /\ UNCHANGED vars
      [] r.event = "peer_commit"      -> AuthorCommit("worker1")
      [] r.event = "open"             -> OpenProposal("worker1")
      [] r.event = "approve"          -> ApproveProposal("worker2", 1)
      [] r.event = "request"          -> RequestIntegration("worker2", 1)
      [] r.event = "checking"         -> /\ BeginEvaluation(1, TRUE, FALSE)
                                         /\ eval'.stage = "verifying"
                                         /\ Len(r.checks) = 1
                                         /\ r.checks[1].stage = "candidate"
                                         /\ r.checks[1].status = "Running"
                                         /\ r.checks[1].oid = eval'.snapHead
      [] r.event = "external_advance" -> OutOfBandTargetAdvance(FALSE)
      [] r.event = "replace_head"     -> UpdateProposalHead("worker1", 1)
      [] r.event = "prepared"         -> /\ eval.stage = "verifying" /\ Wire(r)
                                         /\ targetRef = r.expected /\ UNCHANGED vars
      [] r.event = "prepare_failed"   -> /\ eval.stage = "verifying" /\ Wire(r)
                                         /\ targetRef # r.expected /\ UNCHANGED vars
      [] r.event = "precommit"        -> /\ Records[cursor].event = "prepared" /\ Wire(r)
                                         /\ CompleteVerificationAndPreCommit(TRUE)
                                         /\ eval'.stage = "cas_pending"
      [] r.event = "cas"              -> /\ Records[cursor].event = "precommit" /\ Wire(r)
                                         /\ targetRef = r.expected /\ targetRef' = r.replacement
                                         /\ ExecuteArtifactCas
      [] r.event = "settle"           -> CompleteMetadataPostCas
      [] r.event = "rejected"         -> /\ Records[cursor].event \in {"prepared", "prepare_failed"}
                                         /\ CompleteVerificationAndPreCommit(TRUE)
                                         /\ eval'.stage = "idle"
      [] r.event = "crash"            -> /\ Records[cursor].event \in {"precommit", "cas"}
                                         /\ CrashController
      [] r.event = "recover"          -> /\ r.recoveryVerifies > 0 /\ r.recoveryWrites = 0
                                         /\ RecoverAndReconcileStores
      [] r.event = "end"              -> /\ Records[cursor].event \in {"settle", "recover", "rejected"}
                                         /\ TerminalQuiescent
      [] OTHER                        -> FALSE

TraceInit == Init /\ cursor = 0
TraceNext ==
    /\ cursor < Len(Records)
    /\ Advance(Records[cursor + 1])
    /\ IF cursor = 0 THEN Records[1].checks = <<>>
       ELSE CheckHistory(Records[cursor].checks, Records[cursor + 1].checks)
    /\ cursor' = cursor + 1
    /\ Matches(Records[cursor])'

\* A violation is a witness that every recorded step, including the final
\* observation, occurred in one execution. An exhausted search has no witness.
NoCompleteWitness == cursor < Len(Records)
=============================================================================
