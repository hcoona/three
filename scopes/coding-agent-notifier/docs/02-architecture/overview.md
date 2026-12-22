# One notification source per session

The [operator](../../README.md) installs the NativeAOT command on the
executing host. The editor's Agent Host and the standalone CLI can use
one extension installation if they share a Copilot home. The host decides
whether to enable and admit it. Successful configuration is not proof of
activation. See the [decision sources](provenance.md).

- The [user commands](../../src/Commands/UserCommandService.cs) own the
  worker, generated extension, legacy configuration cleanup and diagnostic
  operations. They preserve unrelated settings, approval choices and
  pending work during upgrade. The [credential provider](../../src/TelegramCredentialProvider.cs)
  separates stored values from process overrides.
- The [generated Node module](../../src/CopilotCliExtensionManager.cs) joins
  one session. A stopping attempt cannot distinguish final idle from a
  continuation. A question's text cannot distinguish replay from a new
  request. Subscribe to the session events rather than combining command
  hooks and extension events. Treat unknown queues, host denials and
  failures as limits, not evidence that the root finished.
- The local spool is the handoff to a [detached worker](../../src/Commands/CopilotCliNotificationService.cs).
  The chat does not await a network operation. Local file operations and
  host callbacks still can fail. The worker probes the captured workspace,
  resolves the current destination, composes HTML and calls the
  [Telegram client](../../src/Notifications/TelegramBotClient.cs).
  Remote acceptance and local deletion are separate effects.
- The distribution includes both sides of this interface: the installer
  emits the extension from its own assembly. No independently deployed
  Node package, second Local runtime, private harness or publication
  service is part of this component.

See [protocol and assumptions](../04-contracts/notifications.md),
[implementation mapping](../05-design/refinement.md) and
[acceptance](../06-acceptance/notifier.md). For support and release
limits use the [distribution contract](../03-requirements/distribution.md).
