# Reproduce the checks

Use the repository's [locked TLA+ tools](../../../repo/verification/README.md)
and [test commands](../tests/README.md). The [publication cases](../tests/test_apt_models.py)
check the following inherited searches and counterexamples with TLC 2.19
(`tla2tools` 1.7.4), breadth-first search, one worker and fingerprint
polynomial 0. Each passing search requires an empty queue.
See also the [concrete history and batch checks](../docs/06-acceptance/publishing.md).

| Configuration    | Module           | Positive check                                                                           | Distinct states |
| ---------------- | ---------------- | ---------------------------------------------------------------------------------------- | --------------: |
| Repository       | AptRepositoryMC  | Abstract append-only behavior, identity and acknowledgements                             |              34 |
| Bootstrap        | AptPublicationMC | Competing initial publications in an empty suite                                         |           5,425 |
| Replace          | AptPublicationMC | Concurrent updates of an existing signed release                                         |           3,680 |
| FairReplace      | AptPublicationMC | Eventual success of both compatible writers under weak fairness without crashes or drops |             258 |
| Replay           | AptPublicationMC | Two callers requesting identical bytes and slots                                         |             327 |
| CrossSuite       | AptPublicationMC | Independent suite pointers sharing the same DEB                                          |           1,148 |
| IdentityConflict | AptPublicationMC | One identity, different bytes and distinct suites                                        |             214 |
| ByHash           | ByHashDelivery   | A pinned immutable lookup succeeds across both versions                                  |              70 |

The five origin safety runs check refinement, current and historical readability,
durable acknowledgements, justified conflicts and immutable storage with arbitrary
crashes, message loss and scheduling. FairReplace separately checks that both
compatible publishers finish when crashes and message loss are excluded and
continuously enabled caller and store operations are weakly fair.

The following controls intentionally fail. The diagnostic and trace identify
the expected counterexample.

| Configuration               | Module           | Change and expected counterexample                                                                                                                                                              |
| --------------------------- | ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RacingCreate / StaleReplace | AptPublicationMC | Ignoring the absence or existing-validator precondition lets a second writer erase a package. The final `UncheckedCreate` or `UncheckedReplace` step violates the abstract next-state relation. |
| EarlyCommit                 | AptPublicationMC | Submitting before all By-Hash objects exist violates `HistoryReadable`.                                                                                                                         |
| OverwrittenPackage          | AptPublicationMC | Replacing bytes at an occupied pool path breaks `HistoryReadable` for a previously committed digest.                                                                                            |
| PrunedIndex                 | AptPublicationMC | Deleting a historical By-Hash object after a newer commit breaks `PinnedReadable` for an old reader.                                                                                            |
| AmbiguousSuccess            | AptPublicationMC | Reporting success while the PUT is outstanding breaks `AcknowledgedPresent`.                                                                                                                    |
| CachedMiss / MutablePath    | ByHashDelivery   | A cached 404 hides a newly published object, or a mutable path yields a hash mismatch. Both violate `PinnedFetchSucceeds`.                                                                      |

Four configurations use `AptPublicationMC` with the original protocol and
deliberately negate a reachable behavior. TLC returns a counterexample for each.

| Configuration         | Behavior witnessed                                                                                          |
| --------------------- | ----------------------------------------------------------------------------------------------------------- |
| OldPinWitness         | Both callers succeed while the reader still holds an earlier release.                                       |
| DelayedCommitWitness  | A conditional PUT commits after its publisher has returned to the read phase.                               |
| RecoveryWitness       | A verified reread confirms a durable publication after an ambiguous outcome.                                |
| OrphanConflictWitness | A crashed publisher's DEB conflicts with another caller's bytes while both suite pointers are still absent. |
