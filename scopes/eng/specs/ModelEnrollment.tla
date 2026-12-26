--------------------------- MODULE ModelEnrollment ------------------------
EXTENDS WorkerBatch

\* ENG-014/017. The checkout, never discovery, grants extra families.
\* In the two-pair instance permissions and requests are (slot,family)
\* pairs. The implicit original family is never a companion.
CONSTANT Profile(_)
WaveGrants(approved, late) ==
    ({"independent"} \X (approved \ late)) \cup ({"companion"} \X late)
Current(p) == p.current
Listed(p) == p.extra \subseteq p.approved
Agrees(p) == p.agrees
MaySeal(p) == Agrees(p) /\ Current(p) /\ Listed(p)

Refusal == <<"invalid order">>
Gate ==
    /\ ~bound /\ ~Done
    /\ IF MaySeal(Profile(scenario)) THEN Seal
       ELSE /\ answer' = Refusal
            /\ UNCHANGED <<scenario,bound,running,finished,steps>>

\* Once sealed, keep the original worker protocol, even on later
\* collection drift. Refused orders can't start even one slot.
Run == Gate \/ (bound /\ Next) \/ (Done /\ UNCHANGED vars)
Enrolled == Start /\ [][Run]_vars /\ WF_vars(Run)
===========================================================================
