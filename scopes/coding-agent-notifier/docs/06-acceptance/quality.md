# Operational checks

[D-002](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/nonfunctional-and-constraints-research.md#candidate-non-functional-requirements)
calls these **candidate** quality goals. The labels below locate related
checks, not new decisions. Follow the [H-series clarifications](../02-architecture/provenance.md)
and current [operator guide](../../README.md) rather than the retired Local
setup. The IC-001–009 research records host constraints, not current
Local support. IC-101–105 concern Telegram HTTPS, message limits,
formatting, errors and multiple calls.

| Target | Observation and boundary |
| --- | --- |
| NFR-001 | [Package qualification](distribution.md#package-002), not cross-compilation alone. |
| NFR-002 | [Diagnostic requests](notifier.md#fr-017) distinguish runtime overrides from the stored values. Check the generated source for synthetic values and [log sanitization](../../tests/Hcoona.CodingAgentNotifier.Tests/SessionFileLoggerProviderTests.cs). The fixture does not certify a real store. |
| NFR-003 | [Install and retry](notifier.md#fr-002) must keep unrelated hooks, settings and edits. A foreign extension is not ours to replace. |
| NFR-004 | [Worker failure](notifier.md#fr-004) leaves unconfirmed work available without a chat-side wait for HTTP. Check actual user experience separately. |
| NFR-005 | [Part handling](notifier.md#fr-019) and [composer limits](../../tests/Hcoona.CodingAgentNotifier.Tests/NotificationComposerTests.cs) cover encoded size and content, not remote rendering or unbounded headers. |
| NFR-006 | Check the two keep-existing prompts and unattended installation in [user scenarios](../../tests/Hcoona.CodingAgentNotifier.Tests/UserCommandServiceTests.cs); verify interactive consoles on target hosts. |
| NFR-007 | Check local [health and uninstall](../../tests/test_notifier_delivery.py), upgrade, diagnosis and the in-memory test notification. Direct live sends are not development checks. |
| NFR-008 | For a stale [settings plan](../../src/VsCodeSettingsManager.cs), preserve the current bytes and, when writable, offer the [timestamped candidate](../../tests/Hcoona.CodingAgentNotifier.Tests/VsCodeSettingsManagerTests.cs). A preflight refusal without a write plan does not promise a candidate. |

A detected conflict means review and retry, never automatic replacement
of a newer edit. Track field reports against the corresponding FR and
the affected model assumptions. Keep actual secret values, conversation
content, user identifiers and raw private test logs out of reports.
