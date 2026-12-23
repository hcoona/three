# Finite checks

Use [the owner suite](../tests/README.md),
[regression cases](regressions.md) and
[refinement map](../docs/05-design/refinement.md). All 22 configurations
of the [original preset](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/private/app/workflow-delivery/Repository/verification-presets/ruby/latexmath-verification-v1.json)
retain their bytes. The [test matrix](../tests/test_latexmath_models.py)
gives each configuration's module and exact expectation. Three negative
checks are reachability witnesses: a hit, orphan repair and malformed
metadata repair. Two violations occur in the initial state. An evaluation
error, a different invariant or an incomplete search does not count.

Additional checks use one worker and fingerprint 0:

| Normal configuration | Distinct states | Controls that must violate Exact |
| --- | ---: | --- |
| RecoveryOracle | 144 | TrustArtifact, IgnoreCommand, CacheFailure, SkipCopy, LastWord |
| StageOracle | 104 | StageRenew, StageContinue, StageLeak, StageDiscard |
| AssetOracle | 120 | UseSourceDirectory, DiscardMissing, DebugInPlace, PublishMissing |
| LogOracle | 135 | CountError, CarryStats, RepeatTools |
| GemDelivery | 106 | FromObserved, AllowSource, AcceptCopy, GroupOnly, SuiteOnly, ExitOnly |

Trace files come from fresh TLC runs. The committed JSON tables contain
only the specified terminal tuples, not evidence of a run. Review the
domain and expected outputs before updating any table. Execute the
matching Ruby cases on the same revision; a TLC pass cannot replace them.
