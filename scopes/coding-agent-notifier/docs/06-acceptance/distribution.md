# Native command and host qualification

## PACKAGE-001

Refines [PACKAGE-001](../03-requirements/distribution.md#package-001) via [PublishAot](../../src/CodingAgentNotifier.csproj): require the [version inputs](../../version.json), [local profile](../../Directory.Build.props), [dependency versions](../../Directory.Packages.props), [lock](../../src/packages.lock.json) and [entry point](../../src/Program.cs) to yield a runnable command and the complete payload.
Predicate: for the selected Linux x64 build, compare the fixed member set, modes, source bytes, README links, binary version, help and empty-command exit. These are properties of one immutable payload, independent of installation order.

Use the [package test](../../tests/test_notifier_delivery.py).
Reject missing files, duplicates, unexpected member types or modes before
extraction. Require the extracted binary and all seven documents to match
their inputs. Only the separate debug companion is outside the payload.
Check Git identity against the actual checkout. An old relative
[Agent Host comparison link](https://github.com/hcoona/three/issues/2616)
must fail even when startup works.

The development tar exercises what consumers receive. It is not the
[official archive writer](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/private/app/workflow-delivery/Release/PortableArchivePreparation.cs).
For behavior after unpacking see [FR-001](notifier.md#fr-001) and
[FR-002](notifier.md#fr-002).

## PACKAGE-002

Refines [PACKAGE-002](../03-requirements/distribution.md#package-002) via [InstallAsync](../../src/Commands/UserCommandService.cs): real installation and activation require the [qualified executable](../../src/CodingAgentNotifier.csproj), host, existing user choices and external delivery path.
TLA+: [UpdateBinary](../../specs/Installation.tla) → [UsableReferences](../../verification/Installation.cfg)

**Manual, with separate authorization.** Before any release, reconcile the
independent history with the intended release versions. Verify each actual
archive, target, notices, executable mode, version and usage against the
[release declaration](https://github.com/hcoona/three/blob/7fda213f529d7d3c03f37ade9c0e2496b962481d/src/public/app/coding-agent-notifier/workflow-delivery.release-unit.yml).
Do not infer supported use on a build-only target.

On supported Windows and WSL hosts, follow the [operator procedure](../../README.md#install)
with disposable, approved accounts and configurations. Check fresh and
unattended installation, the 1.0.0 upgrade and retry, user choices,
secret retention, diagnosis, test notification, and cleanup. Confirm
activation in fresh editor and standalone sessions, not merely health.
With delivery authorized, check an unresolved question, root response,
subagent silence and a later turn at the selected destination. Record
host, artifact, client version, approval and observed result without
private data. Denied activation is not evidence of a successful chat.
The local model checks legacy references, not these external effects.
