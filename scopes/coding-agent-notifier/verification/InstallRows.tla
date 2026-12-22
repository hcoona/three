--------------------------- MODULE InstallRows ---------------------------
EXTENDS InstallationReplay
CONSTANT Rows
Present(i) == {key \in DOMAIN Rows[i] : Rows[i][key]}
LegacyFiles == Present(1)
InterruptedFiles == Present(2)
CurrentFiles == Present(3)
RemainingFiles == Present(4)
=============================================================================
