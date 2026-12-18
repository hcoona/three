# MicrosoftExtensions.Logging.Xunit acceptance

## XLOG-V2-001

Refines [XLOG-V2-001](../03-requirements/package.md#xlog-v2-001) via [XunitLoggerProvider](../../../../shared/XunitLoggerProvider.cs): the shared provider is compiled against the v2 helper contract; verify the actual dependency groups of the packaged adapter.

Predicate: Check the referenced xUnit generation and dependency floors for a fixed package. This compatibility claim is about assembly selection, not event ordering.

Resolve the v2 provider from the package and check its output and filtering using the v2 test helper. No v3 runtime may be required.

See the [xUnit logging agreement](../../../../docs/06-acceptance/dependencies.md#xlog-001) for the shared
source, package checks and [native suite](../../tests/).
