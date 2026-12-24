-------------------------- MODULE EditableChunk ---------------------------
EXTENDS Naturals, Sequences

\* PNG-002. Zero denotes absence, not an empty string. The caller looks
\* before reading any rows and can stop there. Draining two rows exposes
\* two more observation points, not a precondition for the first lookup.
VARIABLES mode, payload, sealed, observations
view == <<mode, payload, sealed, observations>>

\* 0: queue on clean input. 1: copy safe chunks. 2: copy nothing.
Expected == IF mode = 2 THEN 0 ELSE payload

Init == /\ mode \in 0..2 /\ payload \in 0..2
        /\ sealed = FALSE /\ observations = <<>>

Finish == /\ ~sealed /\ sealed' = TRUE
          /\ UNCHANGED observations

Lookup ==
    /\ sealed /\ Len(observations) < 3
    /\ observations' = Append(observations, Expected)
    /\ UNCHANGED sealed

Next == /\ UNCHANGED <<mode, payload>> /\ (Finish \/ Lookup)
Refines == [][Next]_view
=============================================================================
