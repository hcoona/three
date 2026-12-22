--------------------------- MODULE PartOracle ---------------------------
EXTENDS PartDelivery, TLC
Emit == code = 2 \/ PrintT(<<reject, attempts, code, file>>)
=============================================================================
