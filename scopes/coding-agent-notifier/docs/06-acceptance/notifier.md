# Copilot and Telegram acceptance

Run the [owner suite](../../tests/README.md) and review the [contract
assumptions](../04-contracts/notifications.md). The routes select representative
checks; the [model controls](../../verification/README.md), native cases and
[operational checks](quality.md) remain in scope. No live chat or Telegram
service is needed for the automated cases.

## FR-001

Refines [FR-001](../03-requirements/notifier.md#fr-001) via [InstallAsync](../../src/Commands/UserCommandService.cs): load the installed [extension](../../src/CopilotCliExtensionManager.cs) with the [SDK peer](../../tests/fixtures/sdk.mjs.in). Its idle must launch the installed executable with the real queue path. Check health separately from live activation.
TLA+: [Finish](../../specs/Installation.tla) → [Completed](../../verification/Installation.cfg)

## FR-002

Refines [FR-002](../03-requirements/notifier.md#fr-002) via [InstallAsync](../../src/Commands/UserCommandService.cs): compare the [four file cuts](../05-design/refinement.md#installation-cuts) with the [trace reader](../../tests/notifier_traces.py) through [settings](../../src/VsCodeSettingsManager.cs), [hook cleanup](../../src/UserHookConfigurationManager.cs), [paths](../../src/AppPaths.cs), [atomic writes](../../src/AtomicTextFileWriter.cs), [extension](../../src/CopilotCliExtensionManager.cs), [stored values](../../src/TelegramCredentialProvider.cs) and [uninstall](../../src/Commands/UserCommandService.cs).
TLA+: [ReplayNext](../../specs/InstallationReplay.tla) → [Complete](../../verification/InstallationReplay.cfg)

Require the old worker at the failed Server write, no restored desktop
registration, and the edit and queue through retry and repeat install.
After uninstall only the unrelated data and default credentials survive.
Require the [replay](../../tests/test_notifier_replay.py) to match the
observations as well as reach its last cut. Exercise malformed input,
mixed commands, path collisions, both settings aliases, an intervening
edit and fresh-install cleanup in the [native suite](../../tests/Hcoona.CodingAgentNotifier.Tests/UserCommandServiceTests.cs).
Check the [command surface](../../src/Commands/CliFactory.cs) rejects Local
verbs and confines cleanup switches to install and uninstall.

## FR-003

Refines [FR-003](../03-requirements/notifier.md#fr-003) via [publishEvent](../../src/CopilotCliExtensionManager.cs): capture [wire fields](../../src/Models/AppModels.cs) before the session exits. Require both workspaces and both IDs in their respective HTTP bodies, even with the later event delivered first.
Predicate: for fixed event and context, serialized session, workspace and event ID must equal the source values. This is a value comparison; retry is checked under FR-004.

## FR-004

Refines [FR-004](../03-requirements/notifier.md#fr-004) via [RestoreReadyFile](../../src/Commands/CopilotCliNotificationService.cs): on rejection before any success restore the exact bytes. A fresh worker selected by [extension](../../src/CopilotCliExtensionManager.cs) recovery must deliver the original earlier result. The model distinguishes file disposition; the native check compares bytes and headers.
TLA+: [Settle](../../specs/PartDelivery.tla) → [Outcome](../../verification/PartOracle.cfg)

## FR-005

Refines [FR-005](../03-requirements/notifier.md#fr-005) via [SendAsync](../../src/Commands/CopilotCliNotificationService.cs): bind the timestamp and event ID to the correct workspace from the [two-turn fixture](../../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs). Check the same session on both messages; fixture times differ by one minute.
Predicate: given two captured results, context includes distinct workspace, session context, result IDs and event timestamps. Inspect the values, not network arrival order.

## FR-006

Refines [FR-006](../03-requirements/notifier.md#fr-006) via [chooseSummary](../../src/CopilotCliExtensionManager.cs): a current task summary survives handoff to the [worker](../../src/Commands/CopilotCliNotificationService.cs). No stale main response or child content may stand in for a missing second reply.
TLA+: [Resolution](../../specs/SessionLifecycle.tla) → [Assigned](../../verification/SessionLifecycle.cfg)

## FR-007

Refines [FR-007](../03-requirements/notifier.md#fr-007) via [TruncateSummary](../../src/Commands/CopilotCliNotificationService.cs): compare the reassembled summary and the absence notice after the [two-turn fixture](../../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs) exits. The case does not require lossless forwarding of arbitrary transcripts.
Predicate: for a fixed event, a usable summary yields a readable preview and an empty one yields an explicit notice. This is a content mapping, not a scheduling guarantee.

## FR-008

Refines [FR-008](../03-requirements/notifier.md#fr-008) via [startRootActivity](../../src/CopilotCliExtensionManager.cs): the new generation must forget the first reply and task summary. The first event still carries its own final task summary rather than the interim message. Test the [generation boundary](../05-design/refinement.md#admission-and-summary), not the retired Local handoff.
TLA+: [Resolution](../../specs/SessionLifecycle.tla) → [Assigned](../../verification/SessionLifecycle.cfg)

## FR-009

Refines [FR-009](../03-requirements/notifier.md#fr-009) via [handleSessionIdle](../../src/CopilotCliExtensionManager.cs): a second eligible idle without content must still enqueue and reach the [worker](../../src/Commands/CopilotCliNotificationService.cs). No re-prompt or handoff wait. The old pending Local branch is a model contrast, not a current host path.
TLA+: [Drive](../../specs/FallbackReplay.tla) → [MissingCompletes](../../verification/FallbackReplay.cfg)

Exercise [the waiting control](../../verification/WaitForSummary.cfg)
and the [two-turn consumer](../05-design/refinement.md#two-part-settlement).
Dropping the second completion when no root reply is available must
fail even though the earlier, content-bearing event was published.

## FR-012

Refines [FR-012](../03-requirements/notifier.md#fr-012) via [TruncateSummary](../../src/Commands/CopilotCliNotificationService.cs): accept the non-Chinese payload ending in “End” and a Chinese heading. Check the preference in review, not by claiming an automatic translation capability.
Predicate: for a given usable summary its language is not an eligibility filter. Inspect the body independently of delivery order.

## FR-013

Refines [FR-013](../03-requirements/notifier.md#fr-013) via [handleSessionIdle](../../src/CopilotCliExtensionManager.cs): suppress idle before the root answer, child idle and a repeated idle. Only the final eligible root result may remain active. Check actual sends in FR-032.
TLA+: [Stop](../../specs/SessionLifecycle.tla) → [RefinesIntent](../../verification/SessionLifecycle.cfg)

## FR-014

Refines [FR-014](../03-requirements/notifier.md#fr-014) via [handleSessionIdle](../../src/CopilotCliExtensionManager.cs): hold completion across queued activity and the autopilot gate. Check queued commands pending and cancelled, continuation and a failed task boundary. A stopping attempt alone is insufficient.
TLA+: [Stop](../../specs/SessionLifecycle.tla) → [RefinesIntent](../../verification/SessionLifecycle.cfg)

## FR-015

Refines [FR-015](../03-requirements/notifier.md#fr-015) via [TruncateSummary](../../src/Commands/CopilotCliNotificationService.cs): look for “未捕获到最终回复。” in the later idle's HTML. The generic composer fallback alone does not exercise the Copilot worker.
Predicate: a fixed missing response yields the explicit missing-reply text, regardless of earlier delivery attempts.

## FR-016

Refines [FR-016](../03-requirements/notifier.md#fr-016) via [SendMessageAsync](../../src/Notifications/TelegramBotClient.cs): check the actual URI and JSON through a recording handler, including both overrides and the no-override case. Require the same destination on each part in FR-019.
Predicate: one fixed pair maps to one bot endpoint and one chat ID per submitted part. No dependence on response order.

## FR-017

Refines [FR-017](../03-requirements/notifier.md#fr-017) via [ResolveCoreAsync](../../src/TelegramCredentialProvider.cs): check all four combinations in [test notification](../../src/Commands/UserCommandService.cs) without rewriting stored values. In the [native package test](../../tests/test_notifier_delivery.py), remove the store peer and require worker failure with the original event ready.
Predicate: for fixed store and environment values, select each explicit nonblank field or its stored fallback. The selected pair is independent of field lookup order.

## FR-018

Refines [FR-018](../03-requirements/notifier.md#fr-018) via [SendMessageAsync](../../src/Notifications/TelegramBotClient.cs): inspect the [request type](../../src/Models/AppModels.cs) on both attempts of a controlled 429 and retry, including the explicit parse mode rather than its deserialization default. Require escaped question text in FR-031 and escaped structured entries in FR-021.
Predicate: for each fixed request the media type and parse mode must be JSON and HTML. Verify these fields independently of transport retry.

## FR-019

Refines [FR-019](../03-requirements/notifier.md#fr-019) via [DeliverClaimedEventAsync](../../src/Commands/CopilotCliNotificationService.cs): compare [all three outcomes](../../verification/parts.json) with the [two-turn fixture](../../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs), [composer](../../src/Notifications/NotificationComposer.cs) and [partial receipts](../../src/Notifications/TelegramBotClient.cs).
TLA+: [Send](../../specs/PartDelivery.tla) → [Outcome](../../verification/PartOracle.cfg)

Check heading, event identity, session and workspace on both parts.
Require the labeled send time to match the injected clock, not the
[event time](https://github.com/hcoona/three/issues/2621). Decode and reassemble the concise summary. A first-part rejection
allows retry. A second-part rejection returns 1 but leaves no event;
[requeuing it](https://github.com/hcoona/three/issues/2620) risks a duplicate.
See the [two-part bound](../05-design/refinement.md#two-part-settlement).

## FR-020

Refines [FR-020](../03-requirements/notifier.md#fr-020) via [SendAsync](../../src/Commands/CopilotCliNotificationService.cs): check workspace, repository, branch and short commit for the earlier workspace and no inherited branch in the later one. Inspect host and environment labels in the [composer](../../src/Notifications/NotificationComposer.cs); the extension schema supplies no transcript path.
Predicate: for a fixed event and probe result include available context, not invented metadata. Compare fields independent of delivery order.

## FR-021

Refines [FR-021](../03-requirements/notifier.md#fr-021) via [BuildBodyText](../../src/Notifications/NotificationComposer.cs): pass a trace label containing angle brackets, a filename containing an ampersand and a next step. This tests the optional preview, not that the extension produces structured fields.
Predicate: a fixed optional structured input maps to escaped details, changes and next steps. No session transition is involved.

## FR-022

Refines [FR-022](../03-requirements/notifier.md#fr-022) via [HandleSessionEventFileAsync](../../src/Commands/CopilotCliNotificationService.cs): require the [trace reader](../../tests/notifier_traces.py) to identify [both six-sample schedules](../../tests/test_notifier_replay.py). Require both to refine the worker and reject concurrent sends. The [separate-process contender](../../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliNotificationServiceTests.cs) must not remove a live claim or its marker.
TLA+: [Step](../../specs/SpoolReplay.tla) → [OneInFlight](../../verification/SpoolSafety.cfg)

Check [repeated pending questions](../../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs)
after consumption, while claimed and after restoration. Require two
separate decisions for different IDs with equal text. The lost-receipt
witness rules out an exactly-once interpretation.

## FR-023

Refines [FR-023](../03-requirements/notifier.md#fr-023) via [startRootActivity](../../src/CopilotCliExtensionManager.cs): require both root turns to launch with different files after the cancellation window. A child message cannot become the second summary.
TLA+: [Next](../../specs/SessionLifecycle.tla) → [RefinesIntent](../../verification/SessionLifecycle.cfg)

## FR-024

Refines [FR-024](../03-requirements/notifier.md#fr-024) via [publishEvent](../../src/CopilotCliExtensionManager.cs): the [two-turn fixture](../../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs) changes workspace in one session; the worker must use the captured directory for each event. The unscoped control concerns independent sessions. Session IDs must distinguish independent conversations; this test does not establish host uniqueness.
TLA+: [Observe](../../specs/HarnessEvidence.tla) → [Sufficient](../../verification/HarnessEvidence.cfg)

## FR-025

Refines [FR-025](../03-requirements/notifier.md#fr-025) via [TryProbeAsync](../../src/GitRepositoryProbe.cs): supply metadata only for the first directory through the process substitute. Require the repository basename, branch and 12-character commit in each part.
Predicate: for a stable workspace the root, branch and revision queries must address that directory. Their returned tuple is independent of query order.

## FR-026

Refines [FR-026](../03-requirements/notifier.md#fr-026) via [TryProbeAsync](../../src/GitRepositoryProbe.cs): make the later directory a non-repository. A missing Git result must not block the fallback notification. Inspect partial data handling separately from the no-repository case.
Predicate: with no repository metadata the fixed result still has workspace and session context. Check the serialized request, not a mutation of Git state.

## FR-027

Refines [FR-027](../03-requirements/notifier.md#fr-027) via [handleSessionIdle](../../src/CopilotCliExtensionManager.cs): consume two different root idle events from one session, in reverse order. Check the [second-result witness](../../verification/TwoTurnsWitness.cfg) and the repeated idle case in FR-013.
TLA+: [Stop](../../specs/SessionLifecycle.tla) → [RefinesIntent](../../verification/SessionLifecycle.cfg)

## FR-028

Refines [FR-028](../03-requirements/notifier.md#fr-028) via [chooseSummary](../../src/CopilotCliExtensionManager.cs): match the latest task summary rather than the interim reply. The fresh turn must not inherit the first turn's status or text. The fixture exercises the task tie-break, not arbitrary out-of-order callbacks.
TLA+: [Resolution](../../specs/SessionLifecycle.tla) → [Assigned](../../verification/SessionLifecycle.cfg)

## FR-029

Refines [FR-029](../03-requirements/notifier.md#fr-029) via [DeliverClaimedEventAsync](../../src/Commands/CopilotCliNotificationService.cs): a startup scan finds an abandoned working file. Require a single successful request and no remaining claim. Also consume the [wire fields](../../src/Models/AppModels.cs) from a terminated extension in FR-004.
TLA+: [Recover](../../specs/SpoolDelivery.tla) → [OneOwner](../../verification/SpoolDelivery.cfg)

## FR-030

Refines [FR-030](../03-requirements/notifier.md#fr-030) via [publishAttention](../../src/CopilotCliExtensionManager.cs): ignore identified child questions, resolutions and idle events. Check the child-only path and the mixed [Node scenarios](../../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs); see the [origin control](../../verification/NoOriginCounterexample.cfg).
TLA+: [Ask](../../specs/SessionLifecycle.tla) → [RefinesIntent](../../verification/SessionLifecycle.cfg)

## FR-031

Refines [FR-031](../03-requirements/notifier.md#fr-031) via [removePendingRequest](../../src/CopilotCliExtensionManager.cs): use the [request table](../../verification/requests.json) to compare file cancellation and each [worker](../../src/Commands/CopilotCliNotificationService.cs) request, including the question, heading and escaped text. A different kind with the same ID must survive an unrelated answer.
TLA+: [Answer](../../specs/RequestWindow.tla) → [ExactPending](../../verification/RequestOracle.cfg)

## FR-032

Refines [FR-032](../03-requirements/notifier.md#fr-032) via [handleSessionIdle](../../src/CopilotCliExtensionManager.cs): check [all resolution prefixes](../05-design/refinement.md#independent-questions) for the three equal-text questions. Include abort and repeated idle. Verify the installed extension through FR-001 and legacy cleanup through FR-002.
TLA+: [Idle](../../specs/RequestWindow.tla) → [RootReady](../../verification/RequestOracle.cfg)

Answering requests 1 and 3 must still deliver question 2 and not
completion. [Clearing the kind](https://github.com/hcoona/three/issues/2619)
must fail. Check that replay of a pending ID cannot recreate a consumed
file. Test the permission-denied join fallback and the [queued and
autopilot cases](../../tests/Hcoona.CodingAgentNotifier.Tests/CopilotCliExtensionManagerTests.cs).
The [host and delivery checks](distribution.md#package-002) require separate
authority.
