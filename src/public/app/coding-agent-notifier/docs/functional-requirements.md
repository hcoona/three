# Functional Requirements — Coding Agent Notifier

## Provenance

- Kind: derived functional specification.
- Derived from:
    - [`h-001-original-requirement-brief.md`](./h-001-original-requirement-brief.md)
    - [`h-002-human-confirmation-2026-03-13.md`](./h-002-human-confirmation-2026-03-13.md)
    - [`h-003-human-confirmation-2026-03-13-addendum.md`](./h-003-human-confirmation-2026-03-13-addendum.md)
    - [`h-004-human-confirmation-2026-03-14.md`](./h-004-human-confirmation-2026-03-14.md)
    - [`h-007-human-confirmation-2026-03-14-same-host-vscode-settings-targets.md`](./h-007-human-confirmation-2026-03-14-same-host-vscode-settings-targets.md)
    - [`h-008-human-confirmation-2026-03-16-stop-blocking-summary-flow.md`](./h-008-human-confirmation-2026-03-16-stop-blocking-summary-flow.md)
    - [`h-009-human-confirmation-2026-07-25-root-lifecycle-notifications.md`](./h-009-human-confirmation-2026-07-25-root-lifecycle-notifications.md)
    - [H-010: Local retirement](h-010-human-confirmation-2026-12-15-local-retirement.md)
    - [`nonfunctional-and-constraints-research.md`](./nonfunctional-and-constraints-research.md)
    - [`vscode-hook-inputs-research.md`](./vscode-hook-inputs-research.md)
- Purpose: translate the human-authored source inputs and supporting research
  into product-facing functional requirements.

This document defines **functional requirements only** for the current Copilot
and Telegram integration of Coding Agent Notifier.

Non-functional requirements and implementation constraints are intentionally excluded from this document and are tracked separately in [`nonfunctional-and-constraints-research.md`](./nonfunctional-and-constraints-research.md).

Unless explicitly stated otherwise, this document does not standardize any
particular script structure, storage mechanism, or internal field name.

## Terms

- **Chat turn**: one user request and Copilot response cycle that ends when Copilot attempts to stop for the current turn.
- **Session**: a Copilot session in VS Code or the CLI, which may contain multiple chat turns.
- **Root session**: the user-facing agent session that coordinates the current
  task and waits for the user's next instruction.
- **Subagent session**: a nested, background, reviewer, or other tool-call agent
  session whose completion is consumed by the root session.
- **Workspace**: the working directory associated with a Copilot session.
- **Correlation context**: the data used to associate summary generation and Telegram delivery with the correct Copilot session and workspace.
- **Tracked result**: the completed turn result that the solution correlates across summary generation and Telegram delivery.
- **Summary record**: the current result's summary as passed to the delivery worker.

## Functional Scope

The solution shall provide a user-level capability for VS Code Copilot
and standalone GitHub Copilot CLI that sends Telegram notifications to one configured
Telegram destination when the root agent finishes its current work and waits
for further user instructions, or when the root agent requests user input
through `ask_user`. Subagent lifecycle events shall not notify the user.

Both use the [same user extension](harness-observations.md#agent-host-comparison).
VS Code Local is a migration source only. The `hook` commands, Notification
Assignment and workspace `summary.json` protocol are no longer supported.

## Functional Requirements

### FR-001 User-level availability

The user-level installation shall serve Copilot sessions on the executing
host across workspaces, subject to the extension being enabled and approved.

### FR-002 User-level artifact and delivery configuration installation

Install the worker and shared extension and configure the Telegram destination.
Neither a fresh install nor a repeat install shall add Local hooks or
registrations. Health and diagnostics shall not require Local configuration.

On upgrade from 1.0.0, remove Notifier's Local commands and their dedicated
registrations on the same host, including home-relative and legacy absolute
paths in the selected desktop and Server settings. Keep other settings and
hooks, including the registration of a file still serving other hooks. Do
not require full uninstall or continuous service. Retain stored credentials
unless the user chooses to replace them. Keep queued Copilot events.

If cleanup cannot finish, report failure and allow retry from the remaining
files. Do not overwrite a detected intervening edit, delete a referenced
hook file or replace the worker while a managed Local command still needs it.
Full uninstall removes the managed extension, worker and queued events;
only an explicit request removes credentials. See the
[operator procedure](../README.md#migrating-from-local) and
[installation model](models/README.md#installation-and-local-retirement).

### FR-003 Correlation capability

The solution shall maintain enough correlation context to associate each summary record and Telegram notification with the correct Copilot session and workspace.

### FR-004 Correlation context persistence

The correlation context shall remain available from event capture through
worker delivery, including a retry of a queued event.

### FR-005 Correlation data contents

The correlation context shall provide, at minimum, enough information to distinguish:

- the current workspace,
- the current Copilot session,
- the tracked result represented by the summary record, and
- which result is the newer one when multiple turn results exist.

### FR-006 Summary availability

The solution shall make summary content available for the current tracked result before final notification delivery is attempted, or otherwise surface that the summary is missing.

### FR-007 Summary handoff minimum capability

The summary handoff for a tracked result shall support, at minimum:

- a human-readable summary message when available,
- an explicit missing-summary indication when no summary is available, and
- any implementation-defined correlation or recency data needed internally for delivery coordination.

### FR-008 Summary handoff behavior

Use the latest applicable root reply or task summary before completion,
not an earlier turn's response.

### FR-009 Default non-blocking summary fallback

Missing or unusable summary content shall neither block Copilot nor
prevent an otherwise eligible completion notification. See FR-015.

### FR-010: Retired - current authority: FR-009

### FR-011: Retired - current authority: FR-032

### FR-012 Summary language preference

The solution shall treat Chinese as the preferred notification-summary language on a best-effort basis. Notification delivery shall not depend on the available summary being Chinese text, and any additional structure beyond the human-readable summary text is implementation-defined.

### FR-013 Root completion detection

When the root session finishes its current work and waits for the user,
the solution shall attempt Telegram completion delivery as defined in FR-032.

### FR-014 Stop-event interpretation

A stopping attempt alone does not establish completion. Use root idle, not
a subagent stop or an intermediate boundary with work still pending.

### FR-015 Missing-summary fallback

If no usable summary is available at completion, explicitly indicate that
the final reply was not captured.

### FR-016 Telegram delivery target

The solution shall send notifications to a single Telegram destination per
user-level installation, identified by a bot token and a target chat
identifier.

### FR-017 Credential resolution for delivery

Before sending a notification, the solution shall resolve the credentials required to call the Telegram Bot API.

### FR-018 Notification format

The solution shall format the outgoing notification using a Telegram HTML-compatible text representation.

### FR-019 Required notification contents

Each notification shall include, at minimum:

- a human-readable completion or attention heading,
- either the concise completion summary, the `ask_user` question, or an explicit
  missing-content notice,
- a delivery timestamp, and
- enough identifying context to distinguish the delivered result from other notifications for the same workspace or session.

If the notification content for a tracked result cannot fit into a single
Telegram message while remaining valid under Telegram formatting rules, the
solution shall preserve the heading and identifying context and continue the
summary across additional Telegram messages.

### FR-020 Context enrichment

When available, each notification shall also include relevant execution context such as:

- Copilot session identifier,
- host name,
- execution environment,
- workspace path,
- repository display name,
- branch name,
- commit identifier, and
- transcript path.

### FR-021 Optional structured summary preview

When the implementation makes additional structured summary content available, the notification may include preview entries from that content.

### FR-022 Best-effort duplicate suppression

The solution shall prioritize notification delivery and limited retry over
perfect duplicate suppression. Duplicate suppression for the same root
completion or `ask_user` tool call shall be durable and best-effort.

### FR-023 Delivery opportunity for later turns

Each distinct root completion shall create a new delivery opportunity,
including later turns in the same session. Subagent events shall not.

### FR-024 Workspace isolation

The solution shall keep session correlation data and notification coordination state isolated per workspace.

### FR-025 Repository context probing

The solution shall inspect the current workspace to determine repository metadata when such metadata is available.

### FR-026 Operation without full repository metadata

The solution shall still be able to produce a notification when repository metadata is partially unavailable or missing.

### FR-027 Multi-turn session behavior

A single root Copilot session may produce multiple completion notifications over
time, provided that each notification corresponds to a distinct completed root
turn result.

### FR-028 Latest-result clarity

The summary handoff mechanism shall make the latest known summary unambiguous when multiple turn results exist for the same tracked context.

### FR-029 Persistent coordination state

Queued events shall contain enough context for a worker to attempt delivery
without the originating session remaining in memory.

### FR-030 Subagent notification suppression

The solution shall suppress session-start, prompt, tool-attention, and
completion notification processing for identified subagent or tool-call
sessions. Suppressed sessions shall not create notification protocol state or
send Telegram messages.

### FR-031 Root user-input attention

For an unresolved root `ask_user` request, send an attention notification
containing the user-facing question. Apply the cancellation and request
identity rules in FR-032.

### FR-032 Shared Copilot extension

For a regular Copilot chat whose Agent Host enables and admits the user
extension, the installation shall use one event source per session for
both root completion and attention. A shared Copilot home shall require
one extension installation across editor and CLI. The installer shall
preserve the user's extension settings and approval choices.

The extension shall wait for a non-aborted root idle after the current
work, including queued activity and pending questions. It shall use the
current root response or an explicit missing-summary indication. An
unresolved root elicitation shall carry the question. A resolution before
dispatch may cancel it. Repeating a pending request with the same identity
shall not create a second notification. Distinct requests may have the
same text. Recovery after an ambiguous send remains best effort.
