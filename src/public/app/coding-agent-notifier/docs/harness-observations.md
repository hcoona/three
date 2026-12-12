# What can a notifier observe?

[H-009](h-009-human-confirmation-2026-07-25-root-lifecycle-notifications.md)
distinguishes a root agent waiting for its next instruction from a child
finishing work. It also asks for attention when the root asks a question.
This comparison examines those two decisions for
[#2185](https://github.com/hcoona/three/issues/2185) and the migration risk
in [#2186](https://github.com/hcoona/three/issues/2186). The initial comparison used public
documentation and source on 2026-12-11. The [Agent Host comparison](#agent-host-comparison)
adds isolated runtime evidence from 2026-12-12. See [current setup](../README.md#vs-code-copilot-setup).

## Event sources and their limits

| Surface                          | Completion evidence                                                                                                                                                                                                        | Attention evidence                                                                                                                                                                                                   | What remains uncertain                                                                                                                                                                          |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| VS Code Local                    | A root `Stop` is a stopping attempt. Another hook can continue the turn.                                                                                                                                                   | `PreToolUse` supplies `tool_use_id`. The project recognizes `ask_user`.                                                                                                                                              | The [Local reference][local] gives no common result key linking this attempt to a CLI event.                                                                                                    |
| Standalone Copilot CLI extension | [SDK queue processing][queue] distinguishes ending a turn from draining queued work. The notifier checks root `session.idle`, cancellation, pending requests, queued work and autopilot progress.                          | The [extension](../CopilotCliExtensionManager.cs) keys new requests by kind and request ID, using the event ID as a fallback only when adding a request. It can cancel short-lived requests.                         | [Extension support][extension] is experimental and depends on enablement and approval. These subscriptions describe this application. The editor fixture below covers a subset of these events. |
| VS Code Copilot command hook     | [GitHub][hooks] describes `agentStop` at turn end. Its input identifies the session and stopping attempt context. A prior continuation flag cannot predict another hook's decision. `sessionEnd` has a different lifetime. | Native `preToolUse` supplies `toolName` and `toolArgs`. The compatible `PreToolUse` form can report `AskUserQuestion`. Neither documented input lists a tool invocation ID. Nested calls have agent identity fields. | No documented link from a stop to final idle, or from a command hook to the extension's request ID. Verify the actual tool and question shape, including elicitation.                           |
| Codex CLI, comparison only       | [External notifications][notify] document `agent-turn-complete` with thread and turn IDs. A [`Stop` hook][codex-hooks] has a turn ID and optional last message and can request continuation.                               | Tool hooks include invocation IDs. `PermissionRequest` concerns approval.                                                                                                                                            | The notification command documents only turn completion. These sources do not establish root-only delivery, queue drain or an equivalent unresolved question lifecycle.                         |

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
   The upstream workspace test alone cannot establish user discovery or
   worker launch. The user-level comparison below exercises both.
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

Use a single event source per logical conversation and event kind. Using multiple sources would require a reliable ownership rule or a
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

## Agent Host comparison

**Decision for #2185.** The installer can serve both Copilot entry points
with the same user extension. Each host loads it for its own session.
This removes the need to correlate command hook timestamps with extension
event IDs. Keep the queue, root filter, summary, request cancellation and
worker protocol in one place. The [installation guide](../README.md#vs-code-copilot-setup)
explains what users can verify.

[VS Code reads the Copilot home][home] from the environment or user profile
and [passes it to the runtime][runtime]. The [editor setting][enable]
`chat.canvases.enabled` defaults to true in this source, subject to policy
and experiment overrides. The [Agent Host schema][schema] defaults to false
without a configured value. The [launcher][canvas] requires true and a
non-ephemeral session. The host's extension launch decision is separate
from the SDK's permission access callback. A refusal to launch can prevent
the extension from running at all.

### Reproducing the comparison

Use a temporary checkout of [VS Code 1.150.0][source] and the
[Linux x64 Server archive][server] for commit
`c1c08d4bc39acf595a956a93846b9cd257d466af`. The run used WSL Linux x64,
the archive's Node 24.22.3, SDK `2.0.10-unstable.48192117278.g64d038d`
and its native runtime. Archive SHA-256 was
`e9780da0e53187b754908502c3cba018d9b256cc24eb86df610799c659d6695a`.
The [Windows x64 desktop archive][desktop] had SHA-256
`8c9d11299e55e46248c344542a9aa0b4943297ff06665fed4c3033b1c6e30f01`.
Its platform SDK package had the same version. Its extension bootstrap,
ES module resolver and SDK extension entry were byte-identical. The resolver
accepts both SDK import names. This was a Windows package inspection only.

1. Run each case in a fresh directory with an empty inherited environment,
   a temporary home, synthetic workspace, temporary configuration and a
   network namespace containing only loopback. Use the [upstream local
   endpoint][endpoint] with its synthetic identity and response stubs.
   Do not supply real accounts, repositories, credentials or transcripts.
2. Use the [native extension suite][suite] with the Server dependencies.
   The comparison bundled its TypeScript with esbuild 0.28.2 for Node 24
   ESM, external packages and experimental decorators, with Sinon 12.0.1.
   Set the VS Code file root to the extracted Server output and use the
   shipped product metadata. First run the upstream eager/lazy tool test
   unchanged as a control. For a new case reuse its setup, `startChat`,
   `send` and teardown. Keep the workspace trusted, enable canvases and
   choose `allow-once` at the launch prompt unless testing refusal.
3. Run the notifier's Linux x64 Native AOT `user install` from this tree
   against a temporary install root and settings override with a substitute
   `gopass` reporting existing synthetic values. Use the generated user
   extension with no workspace copy. Set the host's `COPILOT_HOME` to the
   installer's resolved home. For default discovery unset the variable and
   place the same generated extension under the fixture user's `.copilot`.
4. Replace only the temporary worker executable with a recorder that counts
   invocations, copies the file named by argument four and removes that file
   to simulate consumption. Compare counts and distinct event identities
   as well as the recorded working directory. First allow the initial
   `Hello` turn to finish. Then script an `ask_user` tool call with message
   `Choose fruit` and a required string property `fruit` in the requested
   object schema. Wait 550 ms on `ChatInputRequested` before submitting
   `Apple`. Inspect the recorder while waiting and 1.5 seconds after each
   completion. The stub's final assistant reply is `Done.`.
5. In a separate negative case keep the installed worker, make the fake
   credential store return failure and inspect the local queue and logs.
   Stop on unexpected external requests or real data. Discard the temporary
   homes and logs. Retain only synthetic counts and findings.

| Variation                       | Observation                                                                                                                                                                                                                                                                                  |
| ------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Default discovery               | The host reported `user:coding-agent-notifier` running. One `session_idle` after the first turn, one `elicitation_requested` while waiting, and one more `session_idle` after answering. All three events used the workspace directory.                                                      |
| Explicit home and resume        | Release the chat with `chats.releaseChat` before the second send. The synthetic session recorded `session.resume`. The same three events had distinct IDs and one session ID.                                                                                                                |
| Child work                      | Add a third root turn calling the built-in `task` with a read-only exploration prompt. The session recorded child start and completion. Only one additional worker ran, for root completion.                                                                                                 |
| Shared home                     | First run standalone Copilot CLI 1.0.124 with a loopback OpenAI-compatible completions stub in offline prompt mode, then resume once. Use the same installation for the two editor turns. Five calls yielded five distinct event IDs across two sessions, four completions and one question. |
| Canvases off or launch declined | In separate runs configure canvases false or decline with `not-now`. Both chats still completed the question and answer. The extension status was unknown or failed respectively, with zero worker calls.                                                                                    |
| Missing credentials             | The native worker reached three credential failures and left three event files. No Telegram request was needed.                                                                                                                                                                              |

The standalone comparison used an empty trusted fixture, experimental
extensions and automatic tool approval limited to that isolated process.
The model substitute returned only plain text. Do not grant broad tool
approval to enable notifications in a real workspace.

These checks exercise the upstream provider and bundled runtime in a test
host. They do not exercise a signed-in desktop UI, enterprise policy, live
Telegram receipts or simultaneous adoption of the same running session by
two hosts. The [generated-extension tests][tests] separately simulate a
repeated question callback after a worker has consumed its file, another
question with equal text, child events and repeated idle. They do not imply
that every SDK version emits duplicate callbacks. Pending request identity
is scoped to a running extension. Receipt ambiguity after a crash remains
as described in the [delivery model](models/README.md#delivery-and-recovery).

## Local retirement plan

1. **During coexistence**, keep one shared extension and the project-owned
   Local registration. Reinstall in place. Preserve user hook entries,
   extension preferences, other products and the Telegram destination.
   A Local registration cannot establish Copilot activation.
2. **Before retirement**, confirm the release and affected builds in the
   published VS Code release notes. The February 2027 announcement is a
   schedule. Recheck the replacement on those builds, including extension
   enablement and user approval on the executing host. Track this remaining
   milestone in [#2186](https://github.com/hcoona/three/issues/2186).
3. **At retirement**, stop adding Local entries only for the affected
   compatibility scope. Plan removal of the exact owned hook path in every
   applicable or previously configured settings file. Preserve unrelated
   changes. Replan on a stale snapshot and retain referenced artifacts
   through partial failure. Keep the shared worker, extension and credentials
   on upgrade. Remove them only as requested by a full uninstall. The
   [installation model](models/README.md#installation-and-local-retirement)
   and [upgrade and uninstall tests][install-tests] cover the failure
   boundary. Automatic Local retirement is not active in this version.

[home]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/platform/environment/common/copilotHome.ts#L18-L21
[runtime]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/platform/agentHost/node/copilot/copilotAgent.ts#L5660-L5674
[enable]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/platform/agentHost/common/agentHostStarter.config.contribution.ts#L256-L274
[schema]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/platform/agentHost/common/agentHostSchema.ts#L1215-L1220
[source]: https://github.com/microsoft/vscode/tree/c1c08d4bc39acf595a956a93846b9cd257d466af
[server]: https://update.code.visualstudio.com/1.150.0/server-linux-x64/stable
[desktop]: https://update.code.visualstudio.com/1.150.0/win32-x64-archive/stable
[suite]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/platform/agentHost/test/node/providerIntegration/copilotNativeExtensions.integrationTest.ts#L51-L181
[endpoint]: https://github.com/microsoft/vscode/blob/c1c08d4bc39acf595a956a93846b9cd257d466af/src/vs/platform/agentHost/test/node/providerIntegration/copilotAgentIntegrationTestHarness.ts#L59-L145
[tests]: ../../../../../tests/public/app/coding-agent-notifier/CopilotCliExtensionManagerTests.cs
[install-tests]: ../../../../../tests/public/app/coding-agent-notifier/UserCommandServiceTests.cs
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
