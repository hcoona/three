# Sources and decisions

This is a navigation aid for this checkout. The [upstream ledger](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/README.md)
distinguishes original inputs from the specifications and research they
informed. The H-series stays at the pinned revision, including the chat
transcriptions in their recorded form. No new owner approval is claimed.

## Human sources

- [H-001](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-001-original-requirement-brief.md) starts with user-level VS Code notifications,
  not CLI, and a short summary per turn. Its script and copy preferences
  are not evidence of the current implementation.
- [H-002](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-002-human-confirmation-2026-03-13.md) sets the Windows and WSL boundary, HTML messages,
  limited retries and installation, conflict and diagnostic expectations.
- [H-003](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-003-human-confirmation-2026-03-13-addendum.md) covers secure storage, failure isolation, one
  destination across multiple workspaces and continuation of long messages.
- [H-004](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-004-human-confirmation-2026-03-14.md) clarifies best-effort Chinese summaries and
  explicit runtime overrides, not a plaintext persistence fallback.
- [H-005](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-005-human-verification-2026-03-14-hook-input-field-names.md) and [H-006](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-006-human-confirmation-2026-03-14-user-hook-location.md) record observed Local
  fields and hook discovery. [H-007](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-007-human-confirmation-2026-03-14-same-host-vscode-settings-targets.md) distinguishes same-host
  desktop and Server settings, both still relevant to cleanup.
- [H-008](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-008-human-confirmation-2026-03-16-stop-blocking-summary-flow.md) proposed blocking Stop until a handoff or bounded
  fallback. The later nonblocking path and then retirement supersede that
  flow. Do not restore the managed custom instructions.
- [H-009](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-009-human-confirmation-2026-07-25-root-lifecycle-notifications.md) limits completion to a root waiting for instructions
  and requests attention for root questions. Child stops are not completions.
- [H-010](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-010-human-confirmation-2026-12-15-local-retirement.md) chooses the shared extension and automatic cleanup,
  allowing a pause. It retires Local **in Notifier**, not necessarily in
  VS Code. [Upstream cleanup tracking](https://github.com/hcoona/three/issues/2474)
  does not authorize dropping direct upgrades from 1.0.0.

## Derived records

[D-001](../03-requirements/notifier.md) keeps the active behavior and
retirements from the ledger. The [former project's forwarding file](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/vscode-copilot-telegram-hook/docs/functional-requirements.md)
is not a second authority. The [operator guide](../../README.md) carries
D-004 forward. Its editor and standalone CLI support and the use of
NativeAOT are inherited from the product, not attributed to H-001.

Consult the pinned research for its original sources and qualifications.
It is not an instruction to reinstall a retired integration.

- [D-002: quality targets and platform constraints](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/nonfunctional-and-constraints-research.md)
  and [D-003: Local hook observations](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/vscode-hook-inputs-research.md)
  preserve the H-001 reference set, H-002 through H-009 clarifications and
  external evidence. [Quality checks](../06-acceptance/quality.md) distinguish
  candidate goals from current requirements.
- [D-005: implementation comparison](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/implementation-language-evaluation.md)
  evaluates deployment options against the early constraints.
- [D-006: what the host exposes](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/harness-observations.md)
  relates H-009, the old observations, the CLI and VS Code 1.150.0 evidence
  to D-001. The dated experiments are not verification of another runtime.
- [D-007: original model notes](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/models/README.md)
  relate D-001, D-006, H-009 and H-010. Use the [local model guide](../../verification/README.md)
  for this checkout. The [architecture](overview.md), [contract](../04-contracts/notifications.md),
  [design](../05-design/refinement.md) and [acceptance cases](../06-acceptance/notifier.md)
  refine those guarantees. The [native checks](../06-acceptance/distribution.md)
  use the [distribution basis](../03-requirements/distribution.md).
