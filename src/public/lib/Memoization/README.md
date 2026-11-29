# Memoization.Net

A memoization library for .NET that caches function results in `IMemoryCache` to avoid redundant computations.

[![NuGet](https://img.shields.io/nuget/v/Memoization.Net.svg)](https://www.nuget.org/packages/Memoization.Net/)
[![License: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception](https://img.shields.io/badge/License-LGPL--3.0--or--later%20WITH%20LGPL--3.0--linking--exception-blue.svg)](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt)

## Features

- Built on `Microsoft.Extensions.Caching.Abstractions` (`IMemoryCache`)
- Supports functions with 1 to 16 parameters via source-generated `Memoization.Create` overloads
- Supports a shared `Memoization.DefaultCache` or per-call `IMemoryCache` instances
- Supports `MemoryCacheEntryOptions` (expiration, priority, size limits)
- Failed invocations throw without populating the cache
- Multi-targeting: `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`

## Installation

```bash
dotnet add package Memoization.Net
# Required for MemoryCache / MemoryCacheOptions used in the examples below
dotnet add package Microsoft.Extensions.Caching.Memory
```

## Quick Start

```csharp
using Microsoft.Extensions.Caching.Memory;
using MemoizationFactory = Memoization.Memoization;

// Set up the default cache once at application startup
MemoizationFactory.DefaultCache = new MemoryCache(new MemoryCacheOptions());

static int Fibonacci(int n) =>
    n < 2 ? 1 : Fibonacci(n - 1) + Fibonacci(n - 2);

var memoizedFib = MemoizationFactory.Create<int, int>(Fibonacci);

int first = memoizedFib(10);  // Computes and caches
int second = memoizedFib(10); // Returns cached result
```

## Overloads & Advanced Usage

### Custom Cache Instance

```csharp
using Microsoft.Extensions.Caching.Memory;
using MemoizationFactory = Memoization.Memoization;

var customCache = new MemoryCache(new MemoryCacheOptions());
var memoized = MemoizationFactory.Create<int, int>(x => x * x, customCache);
```

### Cache Entry Options

```csharp
using Microsoft.Extensions.Caching.Memory;
using MemoizationFactory = Memoization.Memoization;

var options = new MemoryCacheEntryOptions
{
    AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(30),
    SlidingExpiration = TimeSpan.FromMinutes(5),
    Priority = CacheItemPriority.High,
};

var memoized = MemoizationFactory.Create<int, int>(x => x * x, options);
```

### Multi-Parameter Functions

```csharp
using MemoizationFactory = Memoization.Memoization;

static double Compute(double x, double y, int iterations)
    => Math.Pow(x + y, iterations % 10);

var memoized = MemoizationFactory.Create<double, double, int, double>(Compute);
double result = memoized(3.14, 2.71, 1000);
```

### Cache Size Limits

When `SizeLimit` is configured on `MemoryCacheOptions`, `MemoryCache` requires every entry to declare a `Size`:

```csharp
using Microsoft.Extensions.Caching.Memory;
using MemoizationFactory = Memoization.Memoization;

var cache = new MemoryCache(new MemoryCacheOptions
{
    SizeLimit = 1000,
    CompactionPercentage = 0.20,
});

var memoized = MemoizationFactory.Create<int, string>(
    x => x.ToString(),
    cache,
    new MemoryCacheEntryOptions { Size = 1 });
```

## Cache Keys & Thread Safety

- Cache keys include the input parameters and are scoped to the delegate returned by each `Create` call, so distinct memoized delegates can share an `IMemoryCache` without key collisions.
- Parameter types should implement value-based `Equals` and `GetHashCode` and remain immutable while cached.
- Cache operations inherit the thread safety of the underlying `IMemoryCache` (for example `MemoryCache` is thread-safe), though concurrent cache misses for the same key may invoke the underlying function more than once before the entry is populated.
- If the wrapped function throws an exception, no cache entry is added and `TrackLinkedCacheEntries` expiration propagation on outer cache entries is not disrupted.

## Links

- [Source & Documentation](https://github.com/hcoona/three/tree/main/src/public/lib/Memoization)
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/Memoization/CHANGELOG.md)
- [Issue Tracker](https://github.com/hcoona/three/issues)

## License

`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See [LICENSE](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.
