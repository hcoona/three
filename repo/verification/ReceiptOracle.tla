------------------------- MODULE ReceiptOracle -----------------------------
EXTENDS WorkerHandoff, TLC

VARIABLES variant, failed
Init ==
    /\ variant \in {"complete","reverse","missing","duplicate","foreign","candidate",
                    "attempt","tool","invocation","noExit","noFinish","replay","noTool"}
    /\ failed \in BOOLEAN
Next == UNCHANGED <<variant,failed>>
Order == [known |-> TRUE, check |-> "pytest", candidate |-> "merge",
          attempt |-> "current", inputs |-> <<"tool","batch">>]
Submitted == CASE variant = "attempt" -> [Order EXCEPT !.attempt = "other"]
               [] variant = "candidate" -> [Order EXCEPT !.candidate = "same tree"]
               [] variant = "tool" -> [Order EXCEPT !.inputs[1] = "changed"]
               [] variant = "invocation" -> [Order EXCEPT !.inputs[2] = "old"]
               [] OTHER -> Order
Row(w) == [slot |-> w, closed |-> w # "i" \/ variant # "noFinish",
           exited |-> w # "i" \/ variant # "noExit", bound |-> w # "i" \/ variant # "replay"]
Rows == CASE variant = "reverse" -> <<Row("m"),Row("i"),Row("r")>>
          [] variant = "missing" -> <<Row("r"),Row("m")>>
          [] variant = "duplicate" -> <<Row("r"),Row("m"),Row("i"),Row("i")>>
          [] variant = "foreign" -> <<Row("r"),Row("m"),Row("x")>>
          [] OTHER -> <<Row("r"),Row("i"),Row("m")>>
Reply == [subject |-> Submitted, rows |-> Rows]
Ready(hasTool) == hasTool
Valid == AdmitWorkers(Ready(variant # "noTool"), Order, {"r","m","i"}, Reply)
\* An independent finding for this attempt, not one borrowed from Reply.
KnownFailure == failed
ExactReceipt ==
    /\ Valid = (variant \in {"complete","reverse"})
    /\ Success(Valid, IF KnownFailure THEN {"case"} ELSE {}, {})
       = (variant \in {"complete","reverse"} /\ ~failed)
Emit == PrintT(<<variant,IF failed THEN 1 ELSE 0,IF Valid THEN 1 ELSE 0>>)

TrustDelivery(order, reply) == TRUE
SameCount(slots, rows) == Len(rows) = Cardinality(slots)
ExitOnly(row) == row.exited
RepairSelection(hasTool) == TRUE
=============================================================================
