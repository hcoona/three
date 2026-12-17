# xUnit logging

The [v2](MicrosoftExtensions.Logging.Xunit/README.md) and
[v3](MicrosoftExtensions.Logging.Xunit.V3/README.md) libraries compile the
same [source](shared/) for different output interfaces. Their public
package names, version lines and test runners are independent. The
[original source](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/eng/shared/xunit-logging)
was shared under `eng/`; this group now owns it.

## XLOG-001

An application selecting one adapter must not need the other xUnit
generation. Check each target in the actual NuGet archives against
the original [v2](MicrosoftExtensions.Logging.Xunit/src/Directory.Packages.props)
and [v3](MicrosoftExtensions.Logging.Xunit.V3/src/Directory.Packages.props)
dependency floors. A v2 dependency in the v3 package, a missing target or
a higher minimum would break that agreement.

Run `mise exec -- uv run --locked pytest libraries/XunitLogging/tests` for
the [group check](tests/test_packages.py). Run the
[native test command](../../tests/README.md#native-net-suites) for the
member scenarios. They exercise output, scopes and filtering with the
appropriate test helper. The v3 minimum-dependency suite must run on
.NET 10 (netstandard2.0 asset) and .NET 11 (net11.0 asset); a pass on one
does not establish the other.
