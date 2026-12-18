-------------------------- MODULE ReloadEdges ------------------------------
EXTENDS ConfigReload, TLC

\* A finite prefix can still be behind. Only the temporal model can
\* establish convergence beyond the last observed event.
Position ==
    IF Owed THEN "callback owed"
    ELSE IF ~Behind THEN "caught up"
    ELSE IF Seen = Live THEN "behind, same value"
    ELSE "behind, wrong value"

\* Observe allowed edges without using the watcher or subscriber models.
Record == [][PrintT(<<vars, vars', Position'>>)]_vars
=============================================================================
