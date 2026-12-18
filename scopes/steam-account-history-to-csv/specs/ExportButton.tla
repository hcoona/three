---------------------------- MODULE ExportButton ----------------------------
EXTENDS Naturals
\* CSV-001: an unchanged page and valid table. The caller can revisit the
\* same page before or after clicking the already installed control.
CONSTANT Duplicate
VARIABLES starts, controls, clicks, downloads
vars == <<starts, controls, clicks, downloads>>
Init == starts = 0 /\ controls = 0 /\ clicks = 0 /\ downloads = 0
Install ==
    /\ starts < 2 /\ starts' = starts + 1
    /\ controls' = IF controls = 0 \/ Duplicate THEN controls + 1 ELSE controls
    /\ UNCHANGED <<clicks, downloads>>
Click ==
    /\ controls > 0 /\ clicks < 2
    /\ clicks' = clicks + 1 /\ downloads' = downloads + 1
    /\ UNCHANGED <<starts, controls>>
Done == starts = 2 /\ clicks = 2
Next == Install \/ Click \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

OneControl ==
    /\ controls = IF starts = 0 THEN 0 ELSE 1
    /\ downloads = clicks
Completion == <>Done
=============================================================================
