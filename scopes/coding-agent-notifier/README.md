# Coding Agent Notifier

Receive Telegram messages when a root Copilot session finishes its current work
or needs your attention. The tool installs one user extension for
VS Code's default Copilot harness and standalone GitHub Copilot CLI.
Upgrading from 1.0.0? Read [Migrating from Local](#migrating-from-local)
before running the installer.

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
- **VS Code Local:** no longer supported. Local conversations will not send
  notifications after the upgrade, even on editor builds that still offer
  Local. If you depend on Local or cannot enable the Copilot extension,
  do not upgrade. [Notifier 1.0.0][notifier-v1] is a historical release,
  not a promise of continued support.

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

To upgrade, extract the newer archive and rerun `user install` from it.
The installer defaults to keeping stored secrets. **Do not uninstall first**:
`user uninstall` removes the shared extension, worker and queued notifications.
Add `--remove-secrets` only to delete the stored Telegram credentials too.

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

The [isolated comparison](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/harness-observations.md#agent-host-comparison)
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

This procedure is for **Coding Agent Notifier 1.0.0**, not the
[former VS Code Copilot Telegram Hook](#install).

1. Finish current work and close editor and CLI sessions on the host.
   Notifications may pause during migration. Keep the same Telegram
   destination and Copilot home. Back up customized settings if you need
   to preserve comments or formatting: editing a JSONC file can change both.
2. From the **new** archive, run `user install` on the same host. Reuse
   your `--install-root`, `--hook-file-path` and `--copilot-cli-hook-file-path`
   overrides, if any. Cleanup covers desktop user settings and any existing
   VS Code Server Machine settings on the same host. It creates neither
   file. If you used `--vscode-settings-path`, repeat
   it for **every** previously configured file; it replaces the default list.
3. Run `user health`, reusing any `--install-root` and
   `--copilot-cli-hook-file-path` overrides. Then start a **new Copilot chat**
   and follow [editor setup](#vs-code-copilot-setup). Health checks the
   shared installation, not Local cleanup or activation in the editor.

Before replacing the worker, the installer removes Notifier's marked
commands and their dedicated `chat.hookFilesLocations` registrations.
It keeps other settings and hooks, including the registration of a file
shared with other hooks. If you already deleted the old hook file, review
any leftover registration manually: a path alone cannot establish ownership.
The installer does not migrate Local conversations or their workspace
summary files. Pending Copilot events stay queued.

**If cleanup fails**, check the reported path, fix the settings or write
permissions and rerun the same command with the same paths. For example,
if the Server write fails after desktop cleanup, the installer leaves the
desktop registration removed and keeps the old hook and worker. Retry reads
the current files. Review any reported candidate file against the current
settings; do not overwrite newer edits or delete a still-referenced hook
file. For a failed full uninstall, the extension may already be gone;
retry `user uninstall` instead.

### Managed configuration

The installer copies the executable into a user-owned data directory and writes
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

`--hook-file-path` and `--vscode-settings-path` are cleanup options for
`user install` and `user uninstall` only.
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

The runtime writes owner-only diagnostic logs where the operating system
supports Unix file modes:

- Delivery worker log in the session workspace:
  `.copilot/notifications/sessions/<safe-session-id>/hook.log`
- User command log for `user install`, `user uninstall`, `user health`,
  `user diagnose`, `user secret`, and `user test-notification`:
  `<install-root>/user-command.log`

The logs capture Telegram send attempts and retries, credential-resolution
outcomes, Git probing and related operational failures. The logger records
only this application's categories, so external HTTP/resilience components do
not write their request URIs into these files. Secrets such as the Telegram bot
token are intentionally redacted from the log.

Use `user diagnose` to see the extension path, user-command log path and
session log path pattern for the directory where you run the command.

Copilot CLI event files are stored under
`<install-root>/copilot-cli-events/`. Ready files end in `.json`, a worker-owned
claim ends in `.json.working`, and a cancelled delivery has a
`.json.cancelled` marker. Successful, cancelled, partially delivered, and
invalid events are removed. A retryable failure restores the ready `.json`
file for recovery. Startup recovery and uninstall cleanup only touch
protocol-owned hash-named event files and extension temporary files; they do not
recursively delete the spool.

Keep `.copilot/notifications/sessions/` out of Git. Older Local session
files may still be present; the new worker does not need them.

Both Copilot hosts share the gopass prefix `coding-agent-notifier/telegram`.
The runtime checks `TG_BOT_TOKEN` and `TG_CHAT_ID` in its own process
environment before consulting stored credentials.

## Build from source

For an official archive, check out its [release tag][releases] and use
the build instructions at that revision. In this development checkout,
use the .NET SDK pinned in `global.json` and the native compiler
toolchain for your target. Run from a full standalone Git clone at the
repository root. This independent history does not preserve release
version height. Do not use its outputs to upgrade an installation.

```bash
dotnet publish scopes/coding-agent-notifier/src/CodingAgentNotifier.csproj -c Release -r linux-x64 -p:RestoreLockedMode=true
```

On Windows, select `win-x64` and use the same project path. The build writes
the executable under the project's `bin/Release/net11.0/<rid>/publish` directory.
The repository catalog registers both the app and the tests. Tests that
exercise the generated extension require Node.js. See
`scopes/coding-agent-notifier/tests/README.md` in the checkout for
the isolated test environment and commands.

## Project records and license

See the [project documentation][project-docs] for functional requirements,
research, and the original requirements and clarifications.

This project uses LGPL-3.0-or-later with the LGPL-3.0 linking exception.
The license texts and third-party notices are included in the source and
release archives.

[cli-extensions]: https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#extension-modes
[gopass]: https://www.gopass.pw/
[notifier-v1]: https://github.com/hcoona/three/releases/tag/release/coding-agent-notifier/v1.0.0
[project-docs]: https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/README.md
[releases]: https://github.com/hcoona/three/releases?q=coding-agent-notifier
[telegram-bot]: https://core.telegram.org/bots#how-do-i-create-a-bot
[telegram-update]: https://core.telegram.org/bots/api#getting-updates
