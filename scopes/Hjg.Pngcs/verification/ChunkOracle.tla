--------------------------- MODULE ChunkOracle ----------------------------
EXTENDS EditableChunk, TLC

\* Queue the supplied chunk or apply a copy policy on a fresh writer.
\* Model only the payloads of interest on the two sides of the IDAT run.
CONSTANT Fault
VARIABLES queue, wire
all == <<view, queue, wire>>

Start == Init /\ queue = <<>> /\ wire = <<>>

Prepare ==
    /\ queue = <<>>
    /\ LET keep == mode = 0 \/ mode = 1 \/ Fault = "overcopy"
       IN queue' = <<IF keep THEN payload ELSE 0>>
    /\ UNCHANGED <<view, wire>>

Encode ==
    /\ queue # <<>> /\ wire = <<>>
    /\ wire' = IF Fault = "late" THEN <<0, queue[1]>> ELSE <<queue[1], 0>>
    /\ UNCHANGED <<view, queue>>

Close == /\ wire # <<>> /\ Finish
         /\ UNCHANGED <<queue, wire>>

\* A trailing value becomes available only after the last row.
Inspect ==
    /\ sealed /\ Len(observations) < 3
    /\ LET value == IF Len(observations) = 2 /\ wire[2] # 0 THEN wire[2] ELSE wire[1]
           typed == IF value # 0 /\ Fault = "opaque" THEN 3 ELSE value
       IN observations' = Append(observations, typed)
    /\ UNCHANGED <<queue, wire, sealed>>

Step == /\ UNCHANGED <<mode, payload>>
        /\ (Prepare \/ Encode \/ Close \/ Inspect)
Run == Start /\ [][Step]_all /\ WF_all(Step)
Complete == <>(Len(observations) = 3)
Emit == IF Len(observations) = 3
        THEN PrintT(<<mode, payload>> \o wire \o observations)
        ELSE TRUE
=============================================================================
