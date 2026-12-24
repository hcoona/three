------------------------- MODULE OperatorHandoff ----------------------------
\* DEP-009. A request to stop is not evidence that the process stopped.
VARIABLES phase, verified, sent, stopping
vars == <<phase, verified, sent, stopping>>
Init == phase = "input" /\ verified = FALSE /\ sent = FALSE /\ stopping = FALSE
Verify == /\ phase = "input" /\ phase' = "verified" /\ verified' = TRUE
          /\ UNCHANGED <<sent, stopping>>
Reject == /\ phase \in {"input", "verified", "running"}
          /\ phase' = "failed" /\ UNCHANGED <<verified, sent, stopping>>
Ready == phase = "verified"
Launch == /\ Ready /\ phase' = "running" /\ sent' = TRUE
          /\ UNCHANGED <<verified, stopping>>
Stop == /\ phase = "running" /\ ~stopping /\ stopping' = TRUE
        /\ UNCHANGED <<verified, phase, sent>>
Accept == ~stopping
ZeroExit == /\ phase = "running"
            /\ phase' = IF Accept THEN "confirmed" ELSE "failed"
            /\ UNCHANGED <<verified, sent, stopping>>
Next == Verify \/ Reject \/ Launch \/ Stop \/ ZeroExit
Spec == Init /\ [][Next]_vars
Authorized == sent => verified
Confirmed == phase = "confirmed" => sent /\ verified /\ ~stopping

Premature == phase \in {"input", "verified"}
IgnoreStop == TRUE
=============================================================================
