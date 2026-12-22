# Notification protocol checks

Use the [owner tests](../tests/README.md) with the repository TLC adapter
and a private state directory per invocation. The [original notes](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/models/README.md)
supply historical context. They describe other revisions as well as the
current contracts. Use the [local matrix](../tests/test_notifier_models.py)
for the exact module, configuration, exit, violated property and last action.
A witness deliberately violates a false assertion to show reachability.
None of these searches qualifies a real host or network.

## Intent and observation

[NotificationIntent](../specs/NotificationIntent.tla) defines root eligibility
and successful-path deduplication. [ObservationPair](../specs/ObservationPair.tla)
compares two histories of depth two with equal visible data.
[HarnessEvidence](../specs/HarnessEvidence.tla) checks the visible decision
against intent (2,353 distinct states). There are two scopes, two IDs and
two possible channels for questions. Removing origin, completion evidence,
request or turn identity, or scope violates sufficiency. Keying by
channel violates refinement. Cross-channel replay must be reachable.
The model does not promise a particular SDK supplies those fields.

## Session and questions

[SessionLifecycle](../specs/SessionLifecycle.tla) checks two turns, one
question per turn and up to three observations (100,653 distinct states).
Reject child admission, ignoring the queue or skipping the autopilot
gate. The historical Local branch of [SummaryHandoff](../specs/SummaryHandoff.tla)
checks pending and mismatched assignments. The second result witness
prevents a vacuous single-turn interpretation.

[FallbackReplay](../specs/FallbackReplay.tla) checks five states of the
interactive path. In addition to lifecycle and intent refinement, require
`MissingCompletes` under the [driver assumption](../docs/05-design/refinement.md#admission-and-summary).
[WaitForSummary](WaitForSummary.cfg) instead stutters in the second turn
after only one decision.

[RequestOracle](RequestOracle.tla) checks [RequestWindow](../specs/RequestWindow.tla)
at every prefix of three typed answers, then idle or abort. Compare
all [32 rows](requests.json) from 48 states: decimal answer order, abort
bit, three send bits and completion bit. A kind-wide or ID-wide answer,
premature idle or ignored abort must fail. The [native comparison](../docs/05-design/refinement.md#independent-questions)
includes an additional repeated idle.

## Delivery and recovery

[SpoolDelivery](../specs/SpoolDelivery.tla) checks two one-shot workers,
one event and one startup recovery (111 distinct states). Age-only
takeover violates exclusivity. Orphan recovery and duplicate acceptance
after a lost receipt are reachable. [SpoolRows](SpoolRows.tla) binds
[SpoolReplay](../specs/SpoolReplay.tla) to each actual six-cut schedule:
before, first request, scan, contention, second release, first release.
Observe file state and number of paused senders. Both 0 and 3,600 seconds
must match the projection and pass the separate safety run (10 states
each). The recorded old age-only history matches only with the weaker
policy and then fails `OneInFlight`. A missing sample is incomplete.

[PartOracle](PartOracle.tla) checks [PartDelivery](../specs/PartDelivery.tla)
for a two-part event (14 states). Compare the [three outcomes](parts.json):
rejection index (zero for success), attempts, exit and final file.
Returning a partially acknowledged event to ready or dropping a wholly
unconfirmed one violates `Outcome`. See the [scope of progress](../docs/05-design/refinement.md#two-part-settlement).

## Installation and Local retirement

[Installation](../specs/Installation.tla) explores 523 distinct states:
fresh, upgrade and uninstall, two settings targets, any initial subset
of legacy registrations, at most one unrelated edit per target, one
retry per operation and one pending legacy event. Reject stale writes,
early deletion or replacement and queue purge on upgrade. Witness
partial and successfully retried uninstall. Ownership and individual
write atomicity are assumptions; see [installation cuts](../docs/05-design/refinement.md#installation-cuts).

[InstallRows](InstallRows.tla) binds four observations to
[InstallationReplay](../specs/InstallationReplay.tla), requiring the
original specification, completion and matching snapshots (16 states).
In an isolated copy move the binary replacement ahead of Local cleanup.
The failed Server write must expose the wrong worker. Even if both
legacy-worker assertions in that test are changed to accept replacement,
the replay must reject the failed-upgrade snapshot. Do not change the
observer or model for this control.

## Evidence boundary

The fresh, targeted [TRX fixtures](../tests/test_notifier_replay.py) are
additional consumers, not a substitute for full native discovery. A
missing, ambiguous or malformed trace fails before replay. Use only a
flat report with matching native identities and one plain output per
selected execution. Reject nested results, hidden duplicate output and
failed aliases; an explicit full-report replay can ignore unrelated cases,
not conflicting observations for the selected ones.

Require every Boolean flag, including the queued event. Dropping the
queue after upgrade or losing the edit during failure is a conflicting
observation, not a missing sample. Each must violate `Matches`. Compare the
two terminal tables to fresh TLC output and the actual xUnit theory rows.
The [tests guide](../tests/README.md) explains private report replay.
