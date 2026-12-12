# What can a notifier observe?

[H-009](h-009-human-confirmation-2026-07-25-root-lifecycle-notifications.md)
distinguishes a root agent waiting for its next instruction from a child
finishing work. It also asks for attention when the root asks a question.
This comparison examines those two decisions for
[#2185](https://github.com/hcoona/three/issues/2185) and the migration risk
in [#2186](https://github.com/hcoona/three/issues/2186). It uses public
documentation and source inspected on 2026-12-11. No editor, CLI session or
Telegram delivery was exercised. [Current support](../README.md#downloads-and-compatibility)
remains unchanged.

## Event sources and their limits

| Surface                          | Completion evidence                                                                                                                                                                                                        | Attention evidence                                                                                                                                                                                                   | What remains uncertain                                                                                                                                                                         |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| VS Code Local                    | A root `Stop` is a stopping attempt. Another hook can continue the turn.                                                                                                                                                   | `PreToolUse` supplies `tool_use_id`. The project recognizes `ask_user`.                                                                                                                                              | The [Local reference][local] gives no common result key linking this attempt to a CLI event.                                                                                                   |
| Standalone Copilot CLI extension | [SDK queue processing][queue] distinguishes ending a turn from draining queued work. The notifier checks root `session.idle`, cancellation, pending requests, queued work and autopilot progress.                          | The [extension](../CopilotCliExtensionManager.cs) keys new requests by kind and request ID, using the event ID as a fallback only when adding a request. It can cancel short-lived requests.                         | [Extension support][extension] is experimental and depends on enablement and approval. These subscriptions describe this application. Visibility in an editor session needs separate evidence. |
| VS Code Copilot command hook     | [GitHub][hooks] describes `agentStop` at turn end. Its input identifies the session and stopping attempt context. A prior continuation flag cannot predict another hook's decision. `sessionEnd` has a different lifetime. | Native `preToolUse` supplies `toolName` and `toolArgs`. The compatible `PreToolUse` form can report `AskUserQuestion`. Neither documented input lists a tool invocation ID. Nested calls have agent identity fields. | No documented link from a stop to final idle, or from a command hook to the extension's request ID. Verify the actual tool and question shape, including elicitation.                          |
| Codex CLI, comparison only       | [External notifications][notify] document `agent-turn-complete` with thread and turn IDs. A [`Stop` hook][codex-hooks] has a turn ID and optional last message and can request continuation.                               | Tool hooks include invocation IDs. `PermissionRequest` concerns approval.                                                                                                                                            | The notification command documents only turn completion. These sources do not establish root-only delivery, queue drain or an equivalent unresolved question lifecycle.                        |

The CLI's cancellation window and the Local requirement to alert on a root
question are distinct policies. [FR-031](functional-requirements.md#fr-031-root-user-input-attention)
also suppresses repeated delivery after acceptance. A single event named
“attention” would lose the distinction between a request being made, still
pending, answered or cancelled.

In the [CLI implementation](../CopilotCliExtensionManager.cs),
`removePendingRequest` matches a resolution with a request ID against
the exact kind and ID. For a resolution without a usable request ID, it
attempts to cancel every pending delivery of that kind and removes those
requests from the pending set. The code alone cannot establish whether a
host emits such resolutions or allows overlapping requests of the same
kind. If both occur, answering one question could silence another.

## What the VS Code host actually configures

[VS Code 1.150](https://code.visualstudio.com/updates/v1_150/) is the release
examined here. Source links below pin its 1.150.0 tag. The [Agent Host][host]
owns session execution and can be remote. Check the home of that process in
Windows and WSL. The [migration guide][migration] lists user JSON under
`$COPILOT_HOME/hooks/` (default `~/.copilot/hooks/` or the Windows user
profile equivalent). Local's `chat.hookFilesLocations` does not configure
Copilot. The [CLI also discovers user hooks][hooks]. A file in a shared
home can therefore introduce a second producer for CLI sessions.

There are three limits to what discovery establishes.

1. **Host settings.** The [hook guide][guide] says user hooks still run with
   `chat.useHooks` off. The [1.150.0 setting][setting] and
   [launcher][launcher] instead pass the switch to `enableHostHooks`.
   The [launcher test][switch-test] expects false on create and resume when
   disabled. This discrepancy calls for checking execution on the target build.
   A file being present or a host callback running does not settle it.
2. **Native extensions.** The [launcher][launcher] ties extension enablement
   to [canvas configuration and session lifetime][canvas]. Microsoft's
   [integration fixture][fixture] loads workspace extensions from
   `.github/extensions` using `@microsoft/copilot-sdk/extension`. The
   [notifier](../CopilotCliExtensionManager.cs) uses a user extension and
   `@github/copilot-sdk/extension`, as in [GitHub's CLI guide][join].
   The fixture gives a reason to investigate reuse. It leaves user discovery,
   module resolution, approval, event visibility and worker launch unverified.
3. **Interaction and summary.** The [host requests elicitation][launcher].
   A [command hook][hooks] cannot rely on the SDK-only `modifiedPrompt`
   behavior to inject the existing per-turn assignment. The documented stop
   payload also lacks a final message. A transcript path alone establishes
   neither the selected turn nor permission to read private contents.

A command hook also participates in tool execution. GitHub documents a
nonzero exit or crash of a command `preToolUse` hook as denying the call.
A timeout falls through to normal permission handling. For a passive
notification, check the failure path as well as the successful path. An
unavailable worker must not silently turn a notification into an approval
decision. See [command hook behavior][hooks].

## Consequences for the existing installation

The [Local handler](../Commands/HookCommandService.cs) expects `ask_user`
and a nonempty `tool_use_id`. Its stop fallback key hashes the timestamp.
The [CLI extension](../CopilotCliExtensionManager.cs) builds completion keys
from session, activity generation and root activity. No inspected contract
makes these keys interchangeable. Even with identical question text, two
invocations can deserve two messages. The [paired histories](models/README.md)
isolate the evidence needed to tell replay from new work.

First investigate a single event source per logical conversation and event
kind. Using multiple sources would require a reliable ownership rule or a
common identity, including across resume. A time window cannot establish
either fact. An unsupported observation remains a gap, even if the host can
load an integration.

The [installer](../Commands/UserCommandService.cs) checks Local settings
before installing the CLI extension and removes legacy CLI hook entries.
Uninstall removes the extension before planning Local deregistration.
Those steps create partial states worth modeling independently of notification
delivery. The [Local deprecation announcement][retirement] schedules removal
for February 2027. It supplies no evidence of a completed removal. Keep the
[former product's separate installation](../README.md#install) distinct from
Local registrations owned by Coding Agent Notifier.

## Questions for a runtime comparison

These are unresolved observations for future investigation. They confer no
permission to launch sessions, modify a host or send messages.

- For each supported host, compare a new and a resumed editor session with a
  standalone CLI session. Identify the executing host, build, effective home,
  hook switch, extension approval and actual producers. Compare isolated and
  shared homes with each integration alone and both together.
- Compare a final root turn, a blocked stop followed by continuation, queued
  work, an abort and a child stop. Look for a positive finality signal and a
  stable link to the result, including when no summary is available.
- Compare the same request replayed with two independent equal-text questions,
  a child question, an immediate answer and a later answer. Check for
  simultaneous requests of one kind and whether each resolution preserves
  its request ID. Compare identifier equality across producers without
  collecting question or transcript content.
- Distinguish unavailable evidence from absence of an event. A missing
  observation, failed launch, denied extension or truncated trace cannot
  establish duplicate suppression. Include a failed notification worker
  and check that the underlying user interaction remains usable.

[local]: https://code.visualstudio.com/docs/agents/reference/hooks-reference
[queue]: https://docs.github.com/en/copilot/how-tos/copilot-sdk/features/steering-and-queueing
[extension]: https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#extension-modes
[join]: https://docs.github.com/en/copilot/tutorials/create-an-extension
[hooks]: https://docs.github.com/en/copilot/reference/hooks-reference
[notify]: https://learn.chatgpt.com/docs/config-file/config-advanced#notifications
[codex-hooks]: https://learn.chatgpt.com/docs/hooks
[host]: https://code.visualstudio.com/docs/agents/concepts/agent-host
[migration]: https://code.visualstudio.com/docs/agent-customization/migrate-customizations#_find-every-hook-source
[guide]: https://code.visualstudio.com/docs/agent-customization/hooks
[setting]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/workbench/contrib/chat/browser/chat.shared.contribution.ts#L2363-L2372
[launcher]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/platform/agentHost/node/copilot/copilotSessionLauncher.ts#L2005-L2037
[switch-test]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/platform/agentHost/test/node/copilotSessionLauncher.test.ts#L5628-L5645
[canvas]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/platform/agentHost/node/copilot/copilotSessionLauncher.ts#L1202-L1208
[fixture]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/platform/agentHost/test/node/providerIntegration/copilotNativeExtensions.integrationTest.ts#L268-L301
[retirement]: https://code.visualstudio.com/updates/v1_146/#_copilot-harness-and-deprecation-of-the-local-harness
