# Coding Agent Notifier

Receive Telegram messages when a root Copilot session finishes its current work
or needs your attention. The tool installs a user-level integration for
VS Code's default Copilot harness and standalone GitHub Copilot CLI.
It also registers hooks for VS Code's legacy Local harness.

## Downloads and compatibility

Choose the archive matching the host where Copilot runs. The Native AOT
executable includes its .NET runtime. Each release page lists the available
archives for that version. [GitHub Releases][releases]

The x64 archives require an `x86-64-v2` CPU. [Microsoft's .NET 11 hardware requirements](https://learn.microsoft.com/en-us/dotnet/core/compatibility/jit/11/minimum-hardware-requirements)

| Archive suffix       | Host              | Support    |
| -------------------- | ----------------- | ---------- |
| `win-x64.zip`        | Windows x64       | Supported  |
| `linux-x64.tar.gz`   | WSL on Linux x64  | Supported  |
| `linux-arm64.tar.gz` | Linux ARM64       | Build only |
| `osx-arm64.tar.gz`   | Apple Silicon Mac | Build only |
| `osx-x64.tar.gz`     | Intel Mac         | Build only |

Install on the host running the session. A WSL terminal alone does not
identify the Agent Host. For a Windows Agent Host use the Windows binary.
For a WSL Agent Host install inside that distribution. A shared Copilot home
needs only one installation for the editor and CLI.

- **VS Code Copilot:** use a regular chat with native extensions enabled
  and approve the notifier when prompted. See [editor setup](#vs-code-copilot-setup).
- **GitHub Copilot CLI:** enable experimental extensions in the CLI and
  approve the installed extension when prompted.
  [Copilot CLI extension modes][cli-extensions]
- **VS Code Local:** the legacy hook uses `chat.hookFilesLocations`.
  [VS Code hook discovery][vscode-hooks] · [VS Code 1.146 release notes][vscode-146]

## What is sent to Telegram

Messages can contain Copilot summaries and questions, workspace and transcript
paths, identifiers for the host and session, and available Git metadata.
Telegram receives this information in the configured chat. Choose a destination
appropriate for the repositories and sessions you monitor.

## Install

1. Install and initialize [gopass][gopass] on the host that runs the binary.
   Make `gopass` available on the executable search path for both the installer
   and Copilot.
2. [Create a Telegram bot with BotFather][telegram-bot] and open a chat with it.
   Send the bot a message and obtain the target chat ID from an incoming
   [Bot API update][telegram-update]. Keep the bot token private so you can
   enter it at the installer prompt.
3. Extract the release archive and run these commands from the extracted
   directory.

On Windows, use PowerShell.

```powershell
.\coding-agent-notifier.exe user install
.\coding-agent-notifier.exe user health
```

In WSL, use your shell.

```bash
./coding-agent-notifier user install
./coding-agent-notifier user health
```

The installer prompts for the bot token and chat ID and stores them in gopass.
For unattended setup, put `TG_BOT_TOKEN` and `TG_CHAT_ID` in the installer's
environment and add `--skip-secret-prompt` to `user install`. You can run
`user test-notification` to send a test message to the configured chat.

To upgrade, extract the newer archive and rerun `user install` from it. The
installer defaults to keeping stored secrets. Use `user uninstall` to remove
the managed installation, and add `--remove-secrets` to delete its stored
Telegram credentials too.

The former VS Code Copilot Telegram Hook is a separate installation. Remove it
and install Coding Agent Notifier as a fresh installation; settings and stored
credentials are not migrated. The
[former 1.0.0 release](https://github.com/hcoona/three/releases/tag/release/vscode-copilot-telegram-hook/v1.0.0)
remains available for the old installation.

### VS Code Copilot setup

**Use one Telegram destination per installation.** The CLI and Agent Host
share a delivery queue. Either can retry the other's queued questions and
summaries. The worker uses the bot token and chat ID available at the time
of the retry. Changing either value can redirect queued content to another
chat.

Before enabling the extension, check that both environments use the same
bot and chat. Each of `TG_BOT_TOKEN` and `TG_CHAT_ID` can override its stored
value independently. See [changing destinations](#changing-telegram-destinations)
before switching either value.

1. Run `user diagnose` on the Agent Host and check the reported Copilot CLI
   extension path. VS Code and the CLI use the **same user extension** when
   they resolve the same Copilot home. Check `COPILOT_HOME` in the host's
   environment if it differs from your shell. Do not copy the Local hook
   into the Copilot hooks directory or add another notifier to a workspace.
2. In VS Code 1.150.0, check that `chat.canvases.enabled` is on and your
   organization permits extensions. The Agent Host uses that setting for
   native extensions, including this one. Respect administrator restrictions.
   The installer leaves this choice and all approval decisions to you.
3. Open a new **Copilot** chat in a trusted workspace. Check the extension
   identity and approve `coding-agent-notifier` if you want notifications.
   Declining launch can leave the extension unavailable for that chat.
4. If you want a live check, use a non-sensitive workspace and ask Copilot
   to ask a question with `ask_user`. Leave it unanswered briefly, then
   answer and let the root turn finish. Expect attention while waiting and
   a separate completion. This uses your Copilot account and sends messages.

`user health` checks installed artifacts and credential availability. It
cannot confirm which extension an open chat loaded. If a chat is silent,
check the host, selected harness, setting and approval first. Look for a
new session log or queued event on that host. For delivery failures, make
sure the worker can run `gopass` in the Agent Host environment. A successful
`user test-notification` verifies the delivery path only.

The [isolated comparison](docs/harness-observations.md#agent-host-comparison)
used VS Code 1.150.0 Agent Host code and the bundled runtime on WSL.
Windows coverage here is limited to package inspection. A real
Windows editor session and live Telegram delivery remain unverified.

### Changing Telegram destinations

1. Stop starting new work. Let all active editor and CLI sessions finish
   with the original settings. A root completion can still enter the queue
   when a session goes idle. Closing a session early can lose its summary.
2. Close the sessions and let delivery workers finish. Check
   `<install-root>/copilot-cli-events/` for `.json` and `.json.working` files.
   If any remain, keep the old destination, resolve delivery failures and
   load the extension in a fresh session to retry. Repeat until the queue
   stays empty with all sessions closed.
3. Update the stored credentials as needed. Update or unset overrides in
   the environments that launch the CLI and VS Code Agent Host. Restart
   both from those environments so workers inherit the new values. Check
   the effective bot and chat in both environments before resuming work.
   Keep tokens private. Changing gopass alone leaves existing environment
   overrides in effect.

### Migrating from Local

[Coding Agent Notifier 1.0.0](https://github.com/hcoona/three/blob/9b9b6f7350849f67a234eaba420ac0c94eb70528/src/public/app/coding-agent-notifier/Commands/UserCommandService.cs#L116-L129)
already installs the shared extension. **Do not uninstall to switch harnesses.**
The former VS Code Copilot Telegram Hook is a [separate installation](#install)
with its own remove-and-install procedure.

1. Run `user diagnose` on the Agent Host. Confirm the installation root,
   Copilot home and VS Code settings targets. Reuse the original path
   overrides, including **every** `--vscode-settings-path`, for each command.
2. Rerun `user install` from the extracted archive on that host. Keep the
   existing Telegram destination.
   This refreshes the shared extension and keeps the managed Local hook
   and its `chat.hookFilesLocations` registrations for Local conversations.
   It repairs missing registrations. Do not add another command hook or
   copy the Local file into Copilot.
3. Run `user health`, then follow [editor setup](#vs-code-copilot-setup)
   to start a new **Copilot** chat and check approval. A healthy installation
   does not switch an existing conversation or prove extension activation.

**Full removal:** `user uninstall` removes the shared extension for both
Copilot and the CLI, the managed Local registrations and hook entries, and
the executable. Other settings and hook registrations stay in place. A hook
file with unrelated entries is retained, but its managed registration is
removed. Keep independently needed hooks in their own registered file.
Stored credentials stay unless you pass `--remove-secrets`.

An upgrade checks but does not rewrite a settings file with an enabled
`~/...` registration and no legacy absolute entry for the same hook.
Adding, repairing or removing an entry can reformat the file and drop
JSONC comments.

**If a settings update fails**, check all targets. A rollback can stop at a
newer edit. Fix the reported problem and rerun the same command with the
same paths; do not replace newer settings with a candidate file. An upgrade
keeps the shared extension and Local files, but may already have updated
them. A failed uninstall may already have removed the extension. Retry
`user uninstall` to finish removal or run `user install` to restore service.

VS Code [scheduled Local removal for February 2027][vscode-146]. Until
removal is confirmed, Local remains available on compatible builds.

### Managed configuration

The installer copies the executable into a user-owned data directory. It writes
`coding-agent-notifier.hooks.json` there and registers the file through
the Local harness's `chat.hookFilesLocations` setting. The registry entry
uses a `~/...` path. The default settings targets include the desktop VS Code
user settings file and, on Linux, the VS Code Server Machine settings file.

The managed Local hook handles `SessionStart`, `UserPromptSubmit`,
`PreToolUse`, and `Stop` events. A root `PreToolUse` event for `ask_user`
sends an attention notification with the question. Root completion can send
a summary. Subagent lifecycle events and tool-call session identifiers are
filtered out.

For the Copilot harness and CLI, the installer writes
`extensions/coding-agent-notifier/extension.mjs` under `$COPILOT_HOME`
when set, otherwise under `~/.copilot` on Linux or
`%USERPROFILE%\.copilot` on Windows. The extension joins the current session,
ignores events with an `agentId`, and notifies only for:

- a root `session.idle` that is not an intermediate autopilot or queued-turn
  boundary;
- an unresolved root permission, elicitation, user-input, plan-approval,
  model-switch, session-limit, or MCP authorization request.

The extension reuses the final root `session.task_complete` summary or
`assistant.message`; it does not make an additional model request. It writes the
event synchronously to `<install-root>/copilot-cli-events/` and starts the
installed native binary as a detached delivery worker. Completion delivery has a
short cancellation window for autopilot continuation, and quickly resolved
attention requests are cancelled before delivery.

During installation, the tool removes this project's legacy Copilot CLI hook
entries to prevent duplicate notifications.

Permission-request observation asks for elevated extension access. When
the SDK specifically denies that access, the extension tries to join with
ordinary access and skips permission notifications. A host that denies the
extension launch itself can prevent all notifications.

Delivery is best effort. If delivery fails before the worker confirms any
message, the worker returns the uncancelled event to the queue. A later
session that loads the extension can retry it. For a pending question, a
repeated callback can also retry the original file while it is ready.

A long notification can span several Telegram messages. If Telegram accepts
one part and a later part fails, the worker removes the event to avoid
resending the accepted part. The remaining text can be lost. A crash after
Telegram accepts a message but before local cleanup can cause a duplicate.

On startup, an old working file triggers a recovery attempt. A per-user
claim keeps other workers on that host from taking over while the sender
is alive. Restart sessions after upgrading so that the extension and
worker use the same recovery protocol.

If you need to override the default VS Code settings targets, repeat
`--vscode-settings-path` once per target file you want the installer to manage.
If you need to override the default Copilot CLI hook file location, pass
`--copilot-cli-hook-file-path` to `user install`, `user uninstall`,
`user health`, or `user diagnose`. A path whose parent directory is named
`hooks` also selects that directory's parent as the Copilot home used for the
extension path. Other arbitrary paths affect only legacy-hook migration; the
extension remains under the default Copilot home.

Run `user secret` to inspect or update the Telegram configuration, and
`user diagnose` to see which files and credential sources the tool resolves.
Use `--help` on any subcommand for its options.

## Logging and troubleshooting

At runtime, the Local hook resolves the active workspace from the hook input
payload's `cwd`, independently of the installed binary location. This keeps
`.copilot/notifications/sessions/<safe-session-id>/` protocol files scoped to
the actual workspace after a user-level installation.

The runtime now writes owner-only diagnostic logs where the operating system
supports Unix file modes:

- Hook logs for valid session-scoped events:
  `.copilot/notifications/sessions/<safe-session-id>/hook.log`
- Fallback hook log for valid payloads that provide `cwd` but lack usable
  session context: `.copilot/hook.log`; fully unparsable JSON only emits
  stderr because the workspace log scope cannot be opened.
- User command log for `user install`, `user uninstall`, `user health`,
  `user diagnose`, `user secret`, and `user test-notification`:
  `<install-root>/user-command.log`

The session-scoped hook log keeps its diagnostics next to the corresponding
session metadata. The log captures hook lifecycle activity, state-file
operations, Telegram send attempts and retries, credential-resolution outcomes,
git probing, and related operational failures. The logger intentionally records
only this application's categories, so external HTTP/resilience components do
not write their request URIs into these files. Secrets such as the Telegram bot
token are intentionally redacted from the log.

Use `user diagnose` to print the current user-command log path, workspace
session log path pattern, workspace fallback hook log path, managed hook file
path, and every targeted VS Code settings path for the directory where you run
the command.

Copilot CLI event files are stored under
`<install-root>/copilot-cli-events/`. Ready files end in `.json`, a worker-owned
claim ends in `.json.working`, and a cancelled delivery has a
`.json.cancelled` marker. Successful, cancelled, partially delivered, and
invalid events are removed. A retryable failure restores the ready `.json`
file for recovery. Startup recovery and uninstall cleanup only touch
protocol-owned hash-named event files and extension temporary files; they do not
recursively delete the spool.

During runtime, the hook maintains session-scoped notification protocol state
under `.copilot/notifications/sessions/<safe-session-id>/`, including:

- `session.json`: session metadata for the current Copilot session.
- `current.json`: a cache pointing at the latest Notification Assignment.
- `prompts/<prompt-observation-id>.json`: all observed prompt submissions,
  including observation-only prompts that are not notifiable turns.
- `turns/<notification-turn-id>/turn.json`: a hook-created notifiable turn.
- `turns/<notification-turn-id>/summary.json`: the exact per-turn summary handoff
  file authorized by the Notification Assignment.
- `turns/<notification-turn-id>/stops/<stop-id>.json`: Stop observations.
- `turns/<notification-turn-id>/claims/delivery.claim`: atomic turn delivery claim.
- `turns/<notification-turn-id>/notifications/<notification-key>.json`: durable
  duplicate-suppression records.
- `notifications/<notification-key>.json`: session-level durable records used for
  degraded fallbacks, `ask_user` delivery, and cross-path duplicate suppression.
- `claims/<notification-key>.claim`: atomic delivery claim keyed by the root
  `Stop` timestamp or `ask_user` tool-call identifier hash.
- `hook.log`: always-on diagnostic log for the current Copilot session.

These `.copilot/notifications/sessions/` files are runtime state and should
remain ignored in git.

The integrations share the gopass prefix `coding-agent-notifier/telegram`.
The runtime checks `TG_BOT_TOKEN` and `TG_CHAT_ID` in its own process
environment before consulting stored credentials.

For VS Code summary generation, the hook emits a Notification Assignment for
high-confidence main user prompts. Only that assignment authorizes writing a
summary, and the agent must write only the exact per-turn `summary.json` path.
The `session_id`, `notification_turn_id`, and `notification_nonce` fields must
match the assignment; `updated_at` must be a valid UTC timestamp; and `summary`
must be non-empty for completed delivery. Write the summary in Chinese when
practical, but a usable non-Chinese summary is allowed. The default `Stop`
behavior never blocks. Valid summaries are sent normally. Truly pending
handoffs, including missing or unreadable `summary.json`, invalid JSON, JSON
`null`, or an exact pending summary for the same Stop, may defer notification
without fallback indefinitely while unresolved. Non-pending invalid, stale, or
ambiguous handoffs produce a degraded fallback notification with durable
duplicate suppression when no pending handoff can satisfy that Stop.

## Build from source

Check out the [release tag][releases] for the archive version you want to
rebuild. Use the [.NET SDK pinned by the repository][toolchain] and the native
compiler toolchain for your target. Run from the repository root.

```bash
app=src/public/app/coding-agent-notifier
dotnet publish "$app/CodingAgentNotifier.csproj" -c Release -r linux-x64 -p:RestoreLockedMode=true
```

On Windows, select `win-x64` and use the same project path. The build writes
the executable under the project's `bin/Release/net11.0/<rid>/publish` directory.
The repository traversal build discovers the application and its tests.
Tests that exercise the generated Copilot CLI extension require Node.js.

```bash
tests=tests/public/app/coding-agent-notifier
dotnet build "$tests/Hcoona.CodingAgentNotifier.Tests.csproj" -p:RestoreLockedMode=true
dotnet vstest "$tests/bin/Debug/net11.0/Hcoona.CodingAgentNotifier.Tests.dll"
```

## Project records and license

See the [project documentation][project-docs] for functional requirements,
research, and the original requirements and clarifications.

This project uses LGPL-3.0-or-later with the LGPL-3.0 linking exception.
The license texts and third-party notices are included in the source and
release archives.

[cli-extensions]: https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#extension-modes
[gopass]: https://www.gopass.pw/
[project-docs]: https://github.com/hcoona/three/tree/main/src/public/app/coding-agent-notifier/docs
[releases]: https://github.com/hcoona/three/releases?q=coding-agent-notifier
[telegram-bot]: https://core.telegram.org/bots#how-do-i-create-a-bot
[telegram-update]: https://core.telegram.org/bots/api#getting-updates
[toolchain]: https://github.com/hcoona/three/blob/main/docs/engineering/workspaces.md
[vscode-146]: https://code.visualstudio.com/updates/v1_146/#_copilot-harness-and-deprecation-of-the-local-harness
[vscode-hooks]: https://code.visualstudio.com/docs/agent-customization/hooks#_existing-local-hooks
