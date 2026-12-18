# Hcoona.Extensions.Logging.Xunit.V3 acceptance

## XLOG-V3-001

Refines [XLOG-V3-001](../03-requirements/package.md#xlog-v3-001) via [XunitLoggerProvider](../../../../shared/XunitLoggerProvider.cs): the shared provider is compiled against the v3 helper contract; verify the actual dependency groups of the packaged adapter.

Predicate: Check the referenced xUnit generation and dependency floors for a fixed package. This compatibility claim is about assembly selection, not event ordering.

Resolve the v3 provider from the package without the v2 interface. Check both supported assets with the minimum dependency consumer; a failure on one target cannot be covered by the other.

See the [xUnit logging agreement](../../../../docs/06-acceptance/dependencies.md#xlog-001) for the shared
source, package checks and [native suite](../../tests/).
