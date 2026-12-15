# Notification protocol models

Can a notifier decide whether to raise a new notification using only the
events it receives? Consider the same question appearing twice. If the first
delivery was acknowledged, a replay should be suppressed. Two separate
requests with identical text deserve separate decisions. This model checks
which distinctions have to survive observation.

## Intent and observation

1. [NotificationIntent](NotificationIntent.tla) describes the decision at
   the user boundary. It follows [H-009](../h-009-human-confirmation-2026-07-25-root-lifecycle-notifications.md)
   and [FR-022 through FR-024](../functional-requirements.md#fr-022-best-effort-duplicate-suppression),
   [FR-030](../functional-requirements.md#fr-030-subagent-notification-suppression)
   and [FR-031](../functional-requirements.md#fr-031-root-user-input-attention).
   Only a root question or a root result with all current work finished is
   eligible. The key identifies a conversation in its own environment, the
   event kind and the logical invocation or result. Two producers can report
   one fact. Each positive decision assumes successful, durably recorded
   delivery before the next observation.
2. [ObservationPair](ObservationPair.tla) runs two independent copies of
   that specification. A step picks two facts with identical visible data.
   `SameView` checks equality of the visible histories. `Sufficient` asks
   if their required decisions always agree. A violation gives two histories
   that no deterministic observer of that prefix alone could distinguish.
   A later observation could resolve the ambiguity.
3. [HarnessEvidence](HarnessEvidence.tla) supplies finite facts and
   observation profiles. `Decision` uses visible inputs only. The
   [refinement mapping](https://lamport.azurewebsites.net/tla/proving-safety.pdf#page=38)
   keeps the underlying history and replaces its decisions with the
   observer's answers. `RefinesIntent` checks that projected behavior against
   the first specification. This also catches a defective observer even
   when the view contains enough information.

The profiles are hypotheses about information, independent of wire spelling.
For example, `finished` means that the root has actually finished current
work and is waiting. A hook called `Stop` does not establish this by name.
The [source comparison](../harness-observations.md) identifies what still
needs checking for each host. A scope can distinguish independent harness
sessions even if both issue the same numeric ID. A channel identifies how an
observation arrived and need not distinguish conversations.

## Reproduction and interpretation

Use the [locked TLC wrapper](../../../../../../docs/engineering/workspaces.md#tla)
from the repository root. Change the configuration basename to check another
row against the same module.

```sh
model=src/public/app/coding-agent-notifier/docs/models
mise run tla:tlc -- -workers 1 -config "$model/HarnessEvidence.cfg" "$model/HarnessEvidence.tla"
```

| Configuration                                              | Expected TLC result                                                                                                          |
| ---------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| [HarnessEvidence](HarnessEvidence.cfg)                     | `SameView`, `Sufficient` and `RefinesIntent` hold with all decision evidence visible and the transport channel hidden.       |
| [NoOriginCounterexample](NoOriginCounterexample.cfg)       | `Sufficient` fails for a root and child reporting the same question.                                                         |
| [StopOnlyCounterexample](StopOnlyCounterexample.cfg)       | `Sufficient` fails when continuation and final completion look alike.                                                        |
| [NoRequestIdCounterexample](NoRequestIdCounterexample.cfg) | `Sufficient` fails for replay versus two questions.                                                                          |
| [NoTurnIdCounterexample](NoTurnIdCounterexample.cfg)       | `Sufficient` fails for replay versus two results in one session.                                                             |
| [UnscopedCounterexample](UnscopedCounterexample.cfg)       | `Sufficient` fails for replay versus an independent session reusing an ID.                                                   |
| [PerChannelCounterexample](PerChannelCounterexample.cfg)   | `RefinesIntent` fails when the observer includes the channel in the key and admits a second copy.                            |
| [CrossChannelWitness](CrossChannelWitness.cfg)             | The deliberately negated `NoCrossChannelReplay` fails. A question repeated on the other channel is reachable and suppressed. |

Check the named failure and trace for each negative row. An arbitrary
nonzero exit provides no evidence. The fixture explores prefixes of up to
two observations, two scopes, two IDs per kind, two channels for questions
and one for stops. A missing distinction is modeled by collapsing both
values to one, even if the runtime has additional fields. The examples
assume all other visible context can coincide. They do not establish a
collision in a specific build or require one literal identifier field.

The checks below add separate finite views. A witness uses an intentionally
false invariant to show a reachable path. Safety checks need no fairness.
Replay can require progress through a chosen schedule; none of these checks
establishes eventual delivery.

## From intent to session events

The lifecycle comparison retains the historical Local path to distinguish
an assigned handoff from a Copilot reply. Only the extension path applies to
the [current product](../functional-requirements.md#fr-032-shared-copilot-extension).

[SessionLifecycle](SessionLifecycle.tla) projects a root conversation onto
[NotificationIntent](NotificationIntent.tla). The projection keeps the
history of questions and completion candidates and their admission decisions.
Internal steps such as answering a request, changing the queue or preparing
a summary stutter at the intent boundary. A candidate can be recorded and
rejected. A pending Local handoff can defer the decision entirely. Neither
case blocks the agent. This checks admission under the earlier acknowledged
path assumption. A CLI admission represents a candidate before cancellation.

[SummaryHandoff](SummaryHandoff.tla) distinguishes a pending handoff,
a usable assigned result and a degraded fallback. The caller supplies
session and workspace isolation, a turn attribution and whether a handoff
can still satisfy this stop. The fixture uses one partition, distinct nonces
per turn, and one validity bit for timestamp and content. CLI activity
generations stand in for assignments on the CLI path. The model does not
assume CLI writes Local summary files.

The bound is two turns, one question per turn and three observations in
total. It includes child observations, abort, an outstanding question,
queued work, an autopilot task boundary and a stale earlier result. An idle
candidate with a cleared queue is assumed to have a trustworthy queue
snapshot. These are hypotheses for the notifier. Establishing them from
raw callbacks, matching abandoned turns and ordering late events require
separate evidence.

| Configuration for SessionLifecycle                                                                           | Check                                                                                                     |
| ------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------- |
| [SessionLifecycle](SessionLifecycle.cfg)                                                                     | Refinement, exact assignment and deferral hold.                                                           |
| [Child](ChildCounterexample.cfg), [Queue](QueueCounterexample.cfg), [Autopilot](AutopilotCounterexample.cfg) | Each relaxed guard breaks the projected intent action.                                                    |
| [Nonce](NonceCounterexample.cfg), [Pending](PendingCounterexample.cfg)                                       | A mismatched nonce violates `Assigned`. Falling back on a pending handoff violates `NoPrematureFallback`. |
| [Two turns](TwoTurnsWitness.cfg)                                                                             | `NoSecondResult` fails for two admitted root completions.                                                 |

## Delivery and recovery

[SpoolDelivery](SpoolDelivery.tla) starts at one durable CLI event, after
admission. Two workers can each try to claim the file once. The model
separates the last cancellation check, an in-flight send, remote acceptance
and local cleanup. An unsuccessful send can return the event to ready.
A cancellation after dispatch cannot recall a request. There is one
opportunity for startup recovery after the file age threshold. The
`Exclusive` assumption allows recovery only when no worker owns the event.

This is an independent analysis of the worker boundary. It does not prove
that all admissions reach the spool. It abstracts one message, ordinary
filesystem success and a crash after remote acceptance as distinct from a
known failure. Multipart delivery, simultaneous publication and uninstall
during a send are outside the bound.

| Configuration for SpoolDelivery        | Check                                                                                                                                                                                 |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [SpoolDelivery](SpoolDelivery.cfg)     | Under exclusive recovery there is at most one live owner and one in-flight request. Cancellation before dispatch suppresses a send. Duplicate acceptance requires an ambiguous crash. |
| [Age only](AgeOnlyCounterexample.cfg)  | The original recovery rule violates `OneInFlight`.                                                                                                                                    |
| [Lost receipt](LostReceiptWitness.cfg) | `NeverDuplicate` fails even with exclusivity when a worker crashes after acceptance.                                                                                                  |
| [Recovery](RecoveryWitness.cfg)        | `NoRetrySuccess` fails. A crashed worker's event can be recovered and delivered.                                                                                                      |

## Installation and Local retirement

[FR-002](../functional-requirements.md#fr-002-user-level-artifact-and-delivery-configuration-installation)
allows downtime. It does not allow a registration to outlive its file, or
a Local command to point at a worker that no longer implements `hook`.
The [1.0.0 model](https://github.com/hcoona/three/blob/9b9b6f7350849f67a234eaba420ac0c94eb70528/src/public/app/coding-agent-notifier/docs/models/Installation.tla)
represented a binary by presence alone and required a successful install
to register Local. It could not detect replacing the worker too soon or
discarding a queued event during upgrade.

[Installation](Installation.tla) distinguishes a fresh install, an upgrade
from 1.0.0 with a dedicated Local hook and a full uninstall, including
uninstall from the actual upgraded state. It separates desktop and Server
deregistration, hook removal, worker replacement and extension installation.
The second write can fail after the first succeeds. Unlike the earlier
coexistence model, cleanup does not restore Local registrations: downtime
is allowed and rewriting an already-clean file risks losing a newer edit.
Retry takes a new snapshot. Uninstall can remove the extension before
either settings file changes; only uninstall may purge the queue.

Bounds: two known settings targets, any initial subset of registrations
for the old hook, at most one unrelated edit per target, one retry per
operation and one pending event on a legacy installation. The model assumes
known ownership and atomic freshness check plus write per target.
[VsCodeSettingsManager](../../VsCodeSettingsManager.cs) checks a snapshot
before replacement; this does not exclude a writer racing between those
steps. File contents, mixed hooks, path aliases, credentials and failures
inside an individual filesystem operation are outside the model. See the
[installer tests][install-tests] for the concrete settings and hook cases.

| Configuration for Installation                                                                    | Check                                                                                                                     |
| ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| [Installation](Installation.cfg)                                                                  | Preserve unrelated edits, keep referenced artifacts and reach the requested state whenever the operation reports success. |
| [Lost edit](LostEditCounterexample.cfg), [Early delete](EarlyDeleteCounterexample.cfg)            | Skipping freshness violates `Preserved`. Premature binary removal violates `UsableReferences`.                            |
| [Early replacement](EarlyReplaceCounterexample.cfg), [Queue purge](PurgedQueueCounterexample.cfg) | Replacing the old worker before cleanup violates `UsableReferences`. Purging the queue on upgrade violates `KeepQueue`.   |
| [Partial uninstall](PartialUninstallWitness.cfg), [Retry](RetryUninstallWitness.cfg)              | `NoPartialUninstall` and `NoRecoveredUninstall` fail on reachable intermediate and retried paths.                         |

### Replaying the upgrade

```sh
dotnet run --project src/private/app/engineering-harness -- verify notifier
```

The [harness](../../../../../private/app/engineering-harness/README.md)
checks `Installation.cfg`, runs only `UpgradeCleansLocalAndRetriesAfterSettingsFailure`
with a disposable directory and a fake secret store, then reads that passing
test's TRX. After desktop deregistration, the scenario edits an unrelated
desktop setting and fails the Server write. The retry must remove only the
remaining registration and keep the edit. A repeat install checks idempotence
before full uninstall.

[InstallationReplay](InstallationReplay.tla) compares four file snapshots
(before upgrade, after failure, after retry and after uninstall) with that
schedule. Each includes worker presence and old identity, hook and extension
presence, both registrations, the edit and the queued event. `Spec` checks
the schedule against the installation model. Weak fairness of `ReplayNext`
lets `Complete` require the final checkpoint. `Matches` rejects a conflicting
observation. Missing or malformed observations are **incomplete**, not
counterexamples. The [adapter](../../../../../private/app/engineering-harness/NotifierTrace.cs)
and test observer are trusted; the replay does not observe every intermediate
write or establish general implementation equivalence, editor activation or
Telegram delivery.

To check that replay adds an independent comparison, use a disposable
source copy. Move `CopyBinary` in `InstallAsync` ahead of hook cleanup.
The scenario should reject the new worker at the failed Server write.
Then change only its two expectations of `Legacy` during that failure to
`false`. Leave the file observer, harness and model unchanged. Now the test
should pass but `verify notifier` must reject the actual `UpgradeFailed`
snapshot with a `Matches` violation. Discard the copy after the check.

## Replaying the worker race

On 2026-12-12, the [earlier model set](https://github.com/hcoona/three/tree/9b9b6f7350849f67a234eaba420ac0c94eb70528/src/public/app/coding-agent-notifier/docs/models)
explored 2,353, 100,653, 111 and 411 distinct states respectively for
HarnessEvidence, SessionLifecycle, SpoolDelivery and the **old** Installation
model, with fourteen counterexamples and six witnesses. Use the command
under [reproduction](#reproduction-and-interpretation) with the corresponding
module and configuration, one worker and `-fp 0`. Use the reported property
to distinguish the expected violations from a tool failure.

The [worker test][test] pauses the first request in a controlled HTTP
handler. It runs the [generated extension][extension] in a separate Node
process with a substitute SDK session and an isolated spool. The original
fixture used a missing notifier executable. The updated fixture captures
the arguments to `spawn` and invokes the second real .NET worker service
itself to control timing. It also probes the ready path for a fresh file
where no recovery was scheduled. Both workers run in one test process. Filesystem
observations and requests to the handler are external to the worker.
A separate test checks delivery of a genuinely abandoned working file.

Run from the repository root with a new local results directory. Keep raw
TRX files private. They can contain machine information.

```sh
project=tests/public/app/coding-agent-notifier
results=$(mktemp -d)
dotnet build "$project/Hcoona.CodingAgentNotifier.Tests.csproj" -p:RestoreLockedMode=true
dotnet vstest "$project/bin/Debug/net11.0/Hcoona.CodingAgentNotifier.Tests.dll" \
  --ResultsDirectory:"$results" --logger:"trx;LogFileName=run.trx"
python src/public/app/coding-agent-notifier/docs/models/replay_spool.py "$results/run.trx"
```

[SpoolReplay](SpoolReplay.tla) takes six snapshots in order. The suffix is
the number of HTTP handlers paused before returning success. The checkpoints
are before delivery, at the first request, after startup recovery, at the
second attempt, after releasing the second attempt and after releasing the
first. The model fills in the unobserved worker steps for this schedule.
It checks the projection against the worker specification, then checks
`OneInFlight` separately. The [reader][reader] classifies missing or
truncated observations as incomplete (exit 2). A differing snapshot or
safety violation returns exit 1. Require an explicit result for both ages.

Observed on WSL Linux x64 with .NET SDK 11.0.101 and TLC 2.19 from the
locked 1.7.4 distribution, using production sources at `8564a464`:

```text
fresh   ready-0 working-1 working-1 working-1 working-1 absent-0
1h old  ready-0 working-1 ready-1   working-2 absent-1  absent-0
```

Both traces match the age-only worker schedule. **The second trace violates
exclusivity**, so playback with `--age-only` on the pre-fix TRX returns 1.
The original [worker][worker] renames the ready file without resetting its age.
The extension can put a live claim back in the queue after comparing the
old modification time to two minutes. Both schedules end with no file.
A terminal state assertion alone misses the overlap. The test uses synthetic
events and no real Telegram endpoint. It establishes concurrent request
attempts in this fixture, without establishing production recipient counts
or frequency on any host.

As a control, a separate build raised the extension threshold from 120,000
to 7,200,000 milliseconds. The old schedule diverged and the abandoned-file
test failed. Removing a checkpoint produced incomplete evidence and
changing the initial snapshot produced a mismatch. Raising the timeout
alone leaves the same ambiguity for older files. A correction needs to
exclude live owners during recovery and still allow orphan takeover.

### Exclusive recovery

The extension now passes the working path to a candidate worker after the
age threshold. Ready and working paths identify the same per-user named
mutex across OS sessions on one host. Only the process that creates the
object may act, and it keeps the handle open through settlement. No thread
owns the mutex. The algorithm relies on atomic creation and lifetime of
named handles, including release on process exit. It assumes a common
path, OS object namespace and worker version. See [.NET named handle
options](https://learn.microsoft.com/en-us/dotnet/api/system.threading.namedwaithandleoptions).
A rejected attempt leaves the files untouched. Orphan takeover processes
the working file in place, collapsing the model's recovery and immediate
claim into one step with no visible ready interval.

On the same WSL environment, the updated worker produced the following
trace for **both** ages. The default replay checked both schedules with
`Exclusive = TRUE` and returned 0. The original TRX still reproduced the
failure with `--age-only`.

```text
ready-0 working-1 working-1 working-1 working-1 absent-0
```

A separate test launches the CLI against a live working file with a
cancellation marker. The contender must exit successfully without removing
either file. The abandoned-file test takes the worker path from the
generated extension and checks exactly one request. Neither test exercises
a real remote receipt or a mixed-version upgrade. Restart old sessions
during upgrades. A crash after acceptance remains ambiguous.

The [extension tests][ext-tests] exercise queued and continuing turns.
The [1.0.0 Local tests][local-tests] covered pending handoffs. Neither is
part of the two worker replays above. The [upgrade replay](#replaying-the-upgrade)
checks installation separately. No live editor or Copilot runtime was used.

[test]: ../../../../../../tests/public/app/coding-agent-notifier/CopilotCliNotificationServiceTests.cs
[extension]: ../../CopilotCliExtensionManager.cs
[worker]: ../../Commands/CopilotCliNotificationService.cs
[reader]: replay_spool.py
[ext-tests]: ../../../../../../tests/public/app/coding-agent-notifier/CopilotCliExtensionManagerTests.cs
[local-tests]: https://github.com/hcoona/three/blob/9b9b6f7350849f67a234eaba420ac0c94eb70528/tests/public/app/coding-agent-notifier/HookCommandServiceTests.cs
[install-tests]: ../../../../../../tests/public/app/coding-agent-notifier/UserCommandServiceTests.cs
