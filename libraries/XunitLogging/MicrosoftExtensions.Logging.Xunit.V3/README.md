# Hcoona.Extensions.Logging.Xunit.V3

[![NuGet](https://img.shields.io/nuget/v/Hcoona.Extensions.Logging.Xunit.V3.svg)](https://www.nuget.org/packages/Hcoona.Extensions.Logging.Xunit.V3/)

Forward `Microsoft.Extensions.Logging` messages to the `Xunit.ITestOutputHelper`
injected into xUnit v3 tests. The package includes `netstandard2.0` and `net11.0`
assets. It requires `xunit.v3.extensibility.core` 1.0.0 or later. The
`netstandard2.0` asset requires `Microsoft.Extensions.Logging` 2.1.0 or later,
and the `net11.0` asset requires version 8.0.0 or later.

For xUnit v2, use the companion package [MicrosoftExtensions.Logging.Xunit](https://www.nuget.org/packages/MicrosoftExtensions.Logging.Xunit/), which accepts `Xunit.Abstractions.ITestOutputHelper`.

## Installation

In an existing xUnit v3 test project, run the following command.

```shell
dotnet add package Hcoona.Extensions.Logging.Xunit.V3
```

## Usage

```csharp
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Xunit.V3;
using Xunit;

public class SampleTests(ITestOutputHelper output)
{
    [Fact]
    public void LogsToXunitOutput()
    {
        using var provider = new XunitLoggerProvider(output);
        ILogger logger = provider.CreateLogger(nameof(SampleTests));
        logger.LogInformation("Processed {ItemCount} items", 42);
    }
}
```

When configuring an `ILoggingBuilder`, call `builder.AddXunit(output)`. Use
`XunitLoggerOptions` to include scopes, set a minimum level, or filter by
category and level.

## Verification

See the [xUnit logging agreement](../README.md#xlog-001) for the shared
source, package checks and [native suite](tests/).

## Links

- [Source](https://github.com/hcoona/three/tree/main/src/public/lib/MicrosoftExtensions.Logging.Xunit.V3)
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/MicrosoftExtensions.Logging.Xunit.V3/CHANGELOG.md)
- [Issue tracker](https://github.com/hcoona/three/issues)

## License

`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See the [license exception](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.
