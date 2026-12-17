# MicrosoftExtensions.Options.DedupChangeExtensions

[![NuGet](https://img.shields.io/nuget/v/MicrosoftExtensions.Options.DedupChangeExtensions.svg)](https://www.nuget.org/packages/MicrosoftExtensions.Options.DedupChangeExtensions/)

Extension methods (`OnChangeDedup`) for `Microsoft.Extensions.Options.IOptionsMonitor<TOptions>` that deduplicate redundant change notifications by hashing serialized option snapshots.

## Prerequisites & `.NET 8+` / `.NET 9+` / `.NET 10+` Runtime Requirements

This library currently serializes `TOptions` with `BinaryFormatter` (`IsAotCompatible=false`). On `.NET 8` and later, calling `OnChangeDedup` will throw `NotSupportedException` at runtime unless **all** of the following prerequisites are met:

1. **Mark `TOptions` `[Serializable]`**: `TOptions` and any nested object graphs must be annotated with `[Serializable]`.
2. **Enable `BinaryFormatter` in the consuming application `.csproj`**:

    ```xml
    <PropertyGroup>
      <EnableUnsafeBinaryFormatterSerialization>true</EnableUnsafeBinaryFormatterSerialization>
    </PropertyGroup>
    ```

3. **`.NET 9+` formatter package**: When targeting `net10.0` or `net11.0`, `System.Runtime.Serialization.Formatters` is supplied transitively by this package. If your application targets `net9.0` (consuming the `netstandard2.1` asset), add an explicit `PackageReference` to `System.Runtime.Serialization.Formatters`.
4. **No Native AOT / trimming**: `IsAotCompatible` is `false`; do not enable Native AOT or IL trimming on applications calling `OnChangeDedup`.
5. **Security**: Only use `OnChangeDedup` with trusted, locally controlled configuration graphs.

## Installation

```shell
dotnet add package MicrosoftExtensions.Options.DedupChangeExtensions
# Required for Host.CreateApplicationBuilder in the Quick Start below
dotnet add package Microsoft.Extensions.Hosting
```

## Quick Start

### 1. Define `[Serializable]` Options

```csharp
using System;

[Serializable]
public sealed class MyOptions
{
    public string Endpoint { get; set; } = string.Empty;
    public int TimeoutSeconds { get; set; } = 30;
}
```

### 2. Register in `Program.cs` (Minimal Hosting / `IServiceCollection`)

```csharp
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

HostApplicationBuilder builder = Host.CreateApplicationBuilder(args);
builder.Services.Configure<MyOptions>(builder.Configuration.GetSection("MyOptions"));
builder.Services.AddSingleton<MyService>();

using IHost host = builder.Build();
// Resolve MyService so it subscribes to OnChangeDedup, then keep the host running
_ = host.Services.GetRequiredService<MyService>();
await host.RunAsync();
```

### 3. Subscribe with `OnChangeDedup`

```csharp
using System;
using Microsoft.Extensions.Options;

public sealed class MyService : IDisposable
{
    private readonly IDisposable? _subscription;

    public MyService(IOptionsMonitor<MyOptions> monitor)
    {
        // Default options instance
        _subscription = monitor.OnChangeDedup(options =>
        {
            Console.WriteLine($"Endpoint updated: {options.Endpoint}");
        });
    }

    public void Dispose() => _subscription?.Dispose();
}
```

For named options, pass the option name:

```csharp
using System;
using Microsoft.Extensions.Options;

public sealed class NamedOptionsConsumer(IOptionsMonitor<MyOptions> monitor) : IDisposable
{
    private readonly IDisposable? _subscription = monitor.OnChangeDedup(
        "Secondary",
        (options, name) => Console.WriteLine($"{name}: {options.Endpoint}"));

    public void Dispose() => _subscription?.Dispose();
}
```

## Multi-target Framework Support

- `netstandard2.0`
- `netstandard2.1`
- `net462`
- `net10.0`
- `net11.0`

## Verification

See the [callback observations](docs/06-acceptance/callbacks.md) for the
difference between candidate policies and a serial comparison against this
library. Moving the package does not implement the proposed replacement
in [#1793](https://github.com/hcoona/three/issues/1793).

## Links

- [Source & Documentation](https://github.com/hcoona/three/tree/main/src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions)
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/CHANGELOG.md)
- [Issue Tracker](https://github.com/hcoona/three/issues)

## License

`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See [LICENSE](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.
