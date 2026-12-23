------------------------- MODULE RecoveryOracle ---------------------------
EXTENDS ToolRecovery, TLC

\* Outcome, cause, spawn attempts, target replacements and cache publications.
\* The table depends on the input, not the cache implementation operators.
First == CASE scenario = "warm" -> <<"hit", "-", 0, 0, 0>>
           [] scenario \in {"absent", "stale"} -> <<"hit", "-", 0, 1, 0>>
           [] OTHER -> <<policy, fault, 1, 0, 0>>
Second == CASE scenario \in {"warm", "absent", "stale"} -> <<"hit", "-", 0, 0, 0>>
            [] scenario = "bypass" -> <<"render", "-", 1, 1, 0>>
            [] OTHER -> <<"render", "-", 1, 1, 1>>
Expected == <<First, Second, <<"hit", "-", 0, 1, 0>>>>
Exact == history = SubSeq(Expected, 1, Len(history))
Recovers == <>Done
Emit == IF Done THEN PrintT(<<scenario, fault, policy, history>>) ELSE TRUE

TrustArtifact(entry) == entry # "cold"
IgnoreCommand(s) == Base
CacheFailure(cached, success) == cached
SkipCopy(hit, same) == hit
LastWord(reason) == IF reason = "missing" THEN "last word" ELSE reason
=============================================================================
