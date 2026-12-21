---------------------------- MODULE GuardedTrace ----------------------------
EXTENDS WorkspaceTrace

\* Extra observations refine a single RecoverAndReconcileStores step.
\* These fixtures have one proposal and no final commands. A failed read or
\* busy target must stutter. A later verdict guard is not a recovery guard.
Note(r, status, outcome) ==
    [proposalId |-> 1, headOid |-> r.head, status |-> status, outcome |-> outcome]

Unpublished == [final_verdict |-> "Unverified"]

Pending(r) ==
    [head |-> r.head, status |-> "committing", requested |-> TRUE,
     outcome |-> "committing", events |-> <<Note(r, "committing", "committing")>>,
     publication |-> Unpublished]

Settled(r) ==
    LET result == IF r.contains THEN "integrated" ELSE "cas_not_applied"
    IN [head |-> r.head, status |-> r.status, requested |-> FALSE,
        outcome |-> result, events |-> Append(Pending(r).events, Note(r, r.status, result)),
        publication |-> Unpublished]

Final(r, reply) ==
    [Settled(r) EXCEPT !.publication =
        [final_verdict |-> reply.verdict, final_attempt |-> reply.attemptId,
         final_oid |-> reply.targetOid]]

Held(r, start, finish) ==
    /\ start.kind = "prepared" /\ finish.kind = "release"
    /\ start.target = r.target /\ finish.target = r.target
    /\ start.tx > 0 /\ finish.tx = start.tx
    /\ start.lock # "" /\ finish.lock = start.lock

ReadUnderGuard(r, log, ok) ==
    /\ Held(r, log[1], log[4])
    /\ log[2].kind = "reading" /\ log[3].kind = "result"
    /\ \A i \in 2..3 :
          /\ log[i].head = r.head /\ log[i].target = r.target
          /\ log[i].lock = log[1].lock
    /\ \A i \in 1..3 : log[i].row = Pending(r)
    /\ IF ok THEN /\ log[3].code = (IF r.contains THEN 0 ELSE 1)
                  /\ log[4].row = Settled(r)
       ELSE log[3].code > 1 /\ log[4].row = Pending(r)

Transient(r, busy, unreadable) ==
    /\ busy.code = "git" /\ busy.row = Pending(r)
    /\ Len(busy.log) = 1 /\ busy.log[1].kind = "blocked"
    /\ busy.log[1].target = r.target /\ busy.log[1].row = Pending(r)
    /\ busy.lockBefore # "" /\ busy.lockAfter = busy.lockBefore
    /\ busy.log[1].lock = busy.lockBefore
    /\ unreadable.code = "git" /\ unreadable.row = Pending(r)
    /\ Len(unreadable.log) = 4 /\ ReadUnderGuard(r, unreadable.log, FALSE)

Published(r, first, again) ==
    /\ first.code = "ok" /\ first.row = Final(r, first.reply)
    /\ Len(first.log) = 6 /\ ReadUnderGuard(r, first.log, TRUE)
    /\ Held(r, first.log[5], first.log[6])
    /\ first.log[5].row = Settled(r) /\ first.log[6].row = first.row
    /\ first.reply.verdict = "Failed" /\ first.reply.targetOid = r.target
    /\ first.reply.attemptId # ""
    /\ again.code = "ok" /\ again.log = <<>> /\ again.row = first.row
    /\ again.reply = first.reply

Guarded(r) ==
    LET n == Len(r.recovery) IN
    /\ n \in {2, 4}
    /\ n = 4 => Transient(r, r.recovery[1], r.recovery[2])
    /\ Published(r, r.recovery[n-1], r.recovery[n])

\* The pause occurs between durable precommit and forwarding Git commit.
\* Inspect both sides of that stop, the Git acknowledgment and settlement.
SettlingCut(r) ==
    LET s == r.pause IN
    /\ r.event = "precommit" /\ Len(s) = 4
    /\ s[1].phase = "Open" /\ s[1].active /\ ~s[1].fenced /\ ~s[1].cancelled
    /\ \A i \in 2..4 :
          /\ s[i].phase = "Settling" /\ s[i].reason = "Paused"
          /\ s[i].fenced /\ ~s[i].active /\ s[i].cancelled
    /\ \A i \in 1..4 :
          /\ s[i].target = (IF i < 3 THEN r.target ELSE r.head)
          /\ s[i].status = (IF i < 4 THEN "committing" ELSE "integrated")
          /\ s[i].requested = (i < 4)

GuardedNext ==
    /\ TraceNext
    /\ LET r == Records[cursor + 1] IN
       /\ r.event = "recover" => Guarded(r)
       /\ r.pause # <<>> => SettlingCut(r)
=============================================================================
