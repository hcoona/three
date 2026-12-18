---------------------------- MODULE RetryOracle ------------------------------
EXTENDS SerialCache, TLC

\* MEMO-001. Each input describes what the factory would do if called.
\* A hit ignores this choice. Keep the input prefix even for identical hits.
VARIABLE inputs
allVars == <<vars, inputs>>
LastOutcome(events) == events[Len(events)]
Start == Init /\ inputs = <<>>
Request(fail) ==
    /\ Invoke
    /\ inputs' = Append(inputs, fail)
    /\ LastOutcome(history') = IF cached THEN "hit"
                                 ELSE IF fail = 1 THEN "throw" ELSE "return"
Advance == (\E fail \in {0, 1} : Request(fail)) \/ (Done /\ UNCHANGED allVars)
Oracle == Start /\ [][Advance]_allVars /\ WF_allVars(Advance)
Refines == [][Next]_vars

\* A real fill returns its positive factory-call ordinal. Hits keep it.
\* Zero is the result placeholder on an exceptional invocation only.
Emit ==
    IF inputs = <<>> THEN TRUE
    ELSE PrintT(inputs \o <<IF LastOutcome(history) = "throw" THEN 1 ELSE 0,
                           IF cached THEN calls ELSE 0, calls, IF cached THEN 1 ELSE 0>>)
=============================================================================
