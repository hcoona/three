-------------------------- MODULE WorkerHandoff ----------------------------
EXTENDS CIEvidence, FiniteSets, Sequences

\* PLATFORM-005. An attempt and its individual process slots are fixed
\* before delivery. Count slots, not messages retransmitted within a slot.
Identity(order, reply) == Matches(order, reply)
Physical(expected, rows) ==
    /\ {rows[i].slot : i \in DOMAIN rows} = expected
    /\ Len(rows) = Cardinality(expected)
Terminal(row) == row.closed /\ row.exited /\ row.bound
AdmitWorkers(available, order, expected, reply) ==
    /\ available
    /\ Identity(order, reply)
    /\ Physical(expected, reply.rows)
    /\ \A i \in DOMAIN reply.rows : Terminal(reply.rows[i])
=============================================================================
