# MicrosoftExtensions.Logging.MSTest

[![NuGet](https://img.shields.io/nuget/v/IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest.svg)](https://www.nuget.org/packages/IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest/)

An `ILoggerProvider` and `ILogger` implementation for `Microsoft.Extensions.Logging` that forwards log messages to an individual MSTest test's `TestContext`.

## Features

- Implements `ILoggerProvider` (`MsTestLoggerProvider`) and `ILogger` (`MsTestLogger`)
- Forwards formatted log messages and exception stack traces to the current test's output
- Multi-targeting: `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`

## Installation

```shell
dotnet add package IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest
```

## Quick Start

### With `LoggerFactory`

```csharp
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.MSTest;
using Microsoft.VisualStudio.TestTools.UnitTesting;

[TestClass]
public class SampleTests(TestContext testContext)
{
    [TestMethod]
    public void LogsToMsTestOutput()
    {
        using ILoggerFactory loggerFactory = LoggerFactory.Create(builder =>
            builder.AddMSTest(testContext));

        ILogger logger = loggerFactory.CreateLogger<SampleTests>();
        logger.LogInformation("Processing item {ItemId}", 42);
    }
}
```

### Direct Usage

Pass the current test's `TestContext` to the provider.

```csharp
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.MSTest;

using var provider = new MsTestLoggerProvider(testContext);
ILogger logger = provider.CreateLogger("MyCategory");
logger.LogWarning("Something unexpected happened");
```

## Notes

- The parameterless `MsTestLoggerProvider` constructor and `MsTestLogger(string)` use MSTest's ambient logger. Supply a `TestContext` when logs need to stay with an individual test during parallel execution.
- Requires MSTest.TestFramework 4.3.3 or later and Microsoft.Extensions.Logging 10.0.14 or later.
- Log output includes the level, category, event ID, message, and any exception. It omits scopes.

## Verification

Run the [native suite](tests/MicrosoftExtensions.Logging.MSTest.Tests/UnitTest1.cs)
with [the repository's test command](../../tests/README.md#native-net-suites).
Compare the level, category, event ID, message and exception with the
requested output. The [package test](tests/test_contract.py) builds every
target and retains the [nullable compatibility exception](src/CompatibilitySuppressions.xml)
for `BeginScope`. This is not a release step.

## Links

- [Source & Documentation](https://github.com/hcoona/three/tree/main/src/public/lib/MicrosoftExtensions.Logging.MSTest)
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/MicrosoftExtensions.Logging.MSTest/CHANGELOG.md)
- [Issue Tracker](https://github.com/hcoona/three/issues)

## License

`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See [LICENSE](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.
