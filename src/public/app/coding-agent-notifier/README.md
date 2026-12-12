# Coding Agent Notifier

Receive Telegram messages when a root Copilot session finishes its current work
or needs your attention. The tool installs a user-level integration for
standalone GitHub Copilot CLI and for VS Code's legacy Local harness.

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

Install inside WSL for sessions whose hooks run there. Each installation
registers the integrations for the current user on that host.

- **GitHub Copilot CLI:** enable extensions in the CLI and approve the installed
  notifier extension when prompted. GitHub documents CLI extensions as
  experimental. [Copilot CLI extension modes][cli-extensions]
- **VS Code:** this tool registers its hook through `chat.hookFilesLocations`.
  Select **Local** in the editor's Chat session target picker where that harness
  remains available. The default Copilot harness uses its own hook discovery.
  VS Code plans to remove Local in February 2027.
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
credentials are not migrated.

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

For GitHub Copilot CLI, the installer writes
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

Permission-request observation asks once for elevated extension access. If that
access is denied, the extension falls back to normal session access: completion
and other observable lifecycle notifications continue, but permission-request
notifications remain unavailable.

Delivery is best-effort at-least-once. A failed event remains in the spool and is
retried when a later Copilot CLI session loads the extension. On startup, an
old working file triggers a recovery attempt. A per-user claim keeps other
workers on that host from taking over while the sender is alive. Restart
sessions after upgrading so that the extension and worker use the same
recovery protocol. A process crash
after Telegram accepts a message but before local cleanup can produce a
duplicate; the implementation intentionally does not add a distributed
idempotency protocol.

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

At runtime, the VS Code hook resolves the active workspace from the hook input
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
invalid events are removed. A delivery failure restores the ready `.json` file
for startup recovery. Startup recovery and uninstall cleanup only touch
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
