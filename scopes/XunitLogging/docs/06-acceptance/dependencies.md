# Adapter dependencies

## XLOG-001

Refines [XLOG-001](../03-requirements/dependencies.md#xlog-001) via [XunitLoggerProvider](../../shared/XunitLoggerProvider.cs): shared implementation files do not merge the two package identities or dependency closures.

Predicate: Compare dependency groups per framework in both NuGet files; these declarations are static.

An application selecting one adapter must not need the other xUnit
generation. Check each target in the actual NuGet archives against
the original [v2](../../scopes/MicrosoftExtensions.Logging.Xunit/src/Directory.Packages.props)
and [v3](../../scopes/MicrosoftExtensions.Logging.Xunit.V3/src/Directory.Packages.props)
dependency floors. A v2 dependency in the v3 package, a missing target or
a higher minimum would break that agreement.

Check the [MSBuild import boundary](../../../../repo/docs/02-architecture/repository-layout.md#msbuild-imports)
as well as the archives. The ordinary v2 and v3 suites must use the shared
test setting for `Microsoft.Extensions.Logging`, not a compatibility floor
intended for consumers. Compare each effective version with an evaluation
of the same project using the [shared package defaults](../../../../repo/build/dotnet/package/Directory.Packages.props)
explicitly, not the group's forwarding file. A test-only override in
that forwarding file must fail for both ordinary suites. Moving v3's override from `src/` to its parent must fail this
comparison even if the package itself is unchanged. The minimum-dependency
suite deliberately has different settings; keep its native checks.

For [scope moves](../../../../repo/docs/06-acceptance/layout.md#layout-001),
compare the shared source files against each adapter's evaluated compile
items for every target. A zero-match glob can still build. In an isolated
Git checkout, check that a change to the shared logger advances both
version heights and an unrelated change advances neither. This checks
the filters, not the historical heights of published packages.

Run `mise exec -- uv run --locked pytest scopes/XunitLogging/tests` for
the [group check](../../tests/test_packages.py). Run the
[native test command](../../../../repo/tests/README.md#native-net-suites) for the
member scenarios. They exercise output, scopes and filtering with the
appropriate test helper. The v3 minimum-dependency suite must run on
.NET 10 (netstandard2.0 asset) and .NET 11 (net11.0 asset); a pass on one
does not establish the other.
