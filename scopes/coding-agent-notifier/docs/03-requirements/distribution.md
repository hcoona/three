# Native distribution

Basis: [Three's portable contract](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/workflow-delivery.release-unit.yml), [operator guide](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/README.md#downloads-and-compatibility) and [H-002, product boundary and support matrix](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/docs/h-002-human-confirmation-2026-03-13.md#product-boundary-and-support-matrix).

These IDs name inherited distribution checks. A development build is
neither a published version nor a qualification of the host it runs on.

## PACKAGE-001

On Linux x64 the portable tar must carry the runnable NativeAOT command,
user guide, change log and five license and notice files. The guide must
work outside the checkout. The version identifies the built source.
An invocation without a command reports usage and exits 1.

## PACKAGE-002

Keep the [support matrix](../../README.md#downloads-and-compatibility):
Windows x64 and WSL Linux x64 are supported. Linux arm64 and macOS arm64
and x64 are build only. Keep host activation, upgrade continuity and
live delivery distinct from the local package check. An operator cannot
infer runtime approval from installation success.
