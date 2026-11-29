# MicrosoftExtensions.Logging.MSTest

[![NuGet](https://img.shields.io/nuget/v/IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest.svg)](https://www.nuget.org/packages/IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest/)

An `ILoggerProvider` and `ILogger` implementation for `Microsoft.Extensions.Logging` that forwards log messages to MSTest's static `Microsoft.VisualStudio.TestTools.UnitTesting.Logging.Logger.LogMessage` test output.

## Features

- Implements `ILoggerProvider` (`MsTestLoggerProvider`) and `ILogger` (`MsTestLogger`)
- Forwards formatted log messages and exception stack traces to MSTest's `Logger.LogMessage`
- Multi-targeting: `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`

## Installation

```shell
dotnet add package IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest
# Required when using LoggerFactory.Create in the Quick Start below
dotnet add package Microsoft.Extensions.Logging
```

## Quick Start

### With `LoggerFactory`

```csharp
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.MSTest;
using Microsoft.VisualStudio.TestTools.UnitTesting;

[TestClass]
public class SampleTests
{
    [TestMethod]
    public void LogsToMsTestOutput()
    {
        using ILoggerFactory loggerFactory = LoggerFactory.Create(builder =>
        {
            builder.AddProvider(new MsTestLoggerProvider());
        });

        ILogger logger = loggerFactory.CreateLogger<SampleTests>();
        logger.LogInformation("Processing item {ItemId}", 42);
    }
}
```

### Direct Usage

```csharp
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.MSTest;

using var provider = new MsTestLoggerProvider();
ILogger logger = provider.CreateLogger("MyCategory");
logger.LogWarning("Something unexpected happened");
```

## Notes

- `MsTestLoggerProvider` has a parameterless constructor (`new MsTestLoggerProvider()`) and forwards output via MSTest's static `Logger.LogMessage` rather than an instance `TestContext`.
- `BeginScope<TState>` returns `NullScope.Instance` (scopes are not attached to log output).

## Links

- [Source & Documentation](https://github.com/hcoona/three/tree/main/src/public/lib/MicrosoftExtensions.Logging.MSTest)
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/MicrosoftExtensions.Logging.MSTest/CHANGELOG.md)
- [Issue Tracker](https://github.com/hcoona/three/issues)

## License

`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See [LICENSE](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.
