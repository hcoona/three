------------------------- MODULE AssetOracle ------------------------------
EXTENDS AssetDelivery, TLC

Physical == CASE layout = "site" -> "site" [] layout = "base" -> "base" [] OTHER -> "other"
Expected ==
    IF missing THEN << <<1, "stale", IF keep THEN "text" ELSE "none", "old">> >>
    ELSE << <<2, Physical, IF keep THEN "all" ELSE "none", "old">>,
            <<0, Physical, "none", "old">> >>
Exact ==
    /\ reader = "old"
    /\ history = SubSeq(Expected, 1, Len(history))
    /\ Done => history = Expected
Returns == <>Done
Bit(b) == IF b THEN 1 ELSE 0
Emit == IF Done THEN PrintT(<<layout, format, Bit(keep), Bit(missing), history>>) ELSE TRUE

Source(where) == IF where = "site" THEN "base" ELSE IF where = "redirect" THEN "other" ELSE where
Ignore(enabled, failed) == IF failed \/ ~enabled THEN "none" ELSE "all"
InPlace(old, enabled) == IF enabled THEN "new" ELSE old
Leak(failed) == TRUE
=============================================================================
