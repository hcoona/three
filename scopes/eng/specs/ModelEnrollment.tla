--------------------------- MODULE ModelEnrollment ------------------------
EXTENDS WorkerBatch

\* ENG-014. One immutable discovery plus a proposal for the existing
\* independent slot. The checkout, never discovery, grants extra families.
CONSTANT Profile(_)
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
