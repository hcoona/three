--------------------------- MODULE PopupOracle -----------------------------
EXTENDS PopupWatch, TLC
\* One row per interrupted input, including the empty one.
Emit == IF stopped THEN PrintT(history \o emitted) ELSE TRUE
=============================================================================
