# MicrosoftExtensions.Logging.Xunit

[![NuGet](https://img.shields.io/nuget/v/MicrosoftExtensions.Logging.Xunit.svg)](https://www.nuget.org/packages/MicrosoftExtensions.Logging.Xunit/)

An xUnit v2 (`xunit.abstractions`) integration library for `Microsoft.Extensions.Logging` that forwards log messages to `Xunit.Abstractions.ITestOutputHelper`.

For xUnit v3, use the [Hcoona.Extensions.Logging.Xunit.V3 companion package](https://www.nuget.org/packages/Hcoona.Extensions.Logging.Xunit.V3/), which accepts `Xunit.ITestOutputHelper`. Its [source and documentation](https://github.com/hcoona/three/tree/main/src/public/lib/MicrosoftExtensions.Logging.Xunit.V3) are also available.

## Scope

- Targets **xUnit v2** (`Xunit.Abstractions.ITestOutputHelper` from `xunit.abstractions`).
- Implements `ILoggerProvider`, `ISupportExternalScope` (`XunitLoggerProvider`), and `ILogger` (`XunitLogger`) with formatted log levels, category names, event IDs, optional scopes, filtering, and exception stack traces.
- Supports `ILoggingBuilder` registration via `AddXunit(...)` extensions and configuration via `XunitLoggerOptions` (`IncludeScopes`, `MinLevel`, `Filter`).
- Multi-targeting: `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`.

## Installation

```shell
dotnet add package MicrosoftExtensions.Logging.Xunit
# Required when using LoggerFactory.Create or AddLogging in the examples below
dotnet add package Microsoft.Extensions.Logging
```

## Quick Start

```csharp
using System;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Xunit;
using Xunit;
using Xunit.Abstractions;

public class SampleTests
{
    private readonly ILoggerFactory _loggerFactory;

    public SampleTests(ITestOutputHelper testOutputHelper)
    {
        _loggerFactory = LoggerFactory.Create(builder =>
        {
            builder.AddXunit(testOutputHelper, options =>
            {
                options.IncludeScopes = true;
                options.MinLevel = LogLevel.Debug;
            });
        });
    }

    [Fact]
    public void LogsToXunitOutput()
    {
        ILogger logger = _loggerFactory.CreateLogger<SampleTests>();
        logger.LogInformation("Hello from xUnit v2!");
        logger.LogWarning("Processing {ItemCount} items", 42);
    }
}
```

### With Dependency Injection

```csharp
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Xunit;
using Xunit;
using Xunit.Abstractions;

public class ServiceTests
{
    private readonly ServiceProvider _serviceProvider;

    public ServiceTests(ITestOutputHelper testOutputHelper)
    {
        var services = new ServiceCollection();
        services.AddLogging(builder =>
        {
            builder.AddXunit(testOutputHelper);
        });
        services.AddTransient<MyService>();

        _serviceProvider = services.BuildServiceProvider();
    }

    [Fact]
    public void TestService()
    {
        var service = _serviceProvider.GetRequiredService<MyService>();
        service.DoWork();
    }

    public sealed class MyService(ILogger<MyService> logger)
    {
        public void DoWork() => logger.LogInformation("Working...");
    }
}
```

## Verification

See the [xUnit logging agreement](../README.md#xlog-001) for the shared
source, package checks and [native suite](tests/).

## Links

- [Source & Documentation](https://github.com/hcoona/three/tree/main/src/public/lib/MicrosoftExtensions.Logging.Xunit)
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/MicrosoftExtensions.Logging.Xunit/CHANGELOG.md)
- [Issue Tracker](https://github.com/hcoona/three/issues)

## License

`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See [LICENSE](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.
