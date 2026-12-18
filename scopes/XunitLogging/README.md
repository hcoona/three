# xUnit logging

The [v2](scopes/MicrosoftExtensions.Logging.Xunit/README.md) and
[v3](scopes/MicrosoftExtensions.Logging.Xunit.V3/README.md) libraries compile the
same [source](shared/) for different output interfaces. Their public
package names, version lines and test runners are independent. The
[original source](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/eng/shared/xunit-logging)
was shared under `eng/`; this group now owns it.

See the [group checks](docs/README.md) for the shared dependency guarantee.
