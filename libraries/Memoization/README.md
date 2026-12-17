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

Pass an explicit `IMemoryCache` instance (for example, a `MemoryCache` you manage or an `IMemoryCache` injected via dependency injection) to `Memoization.Create`:

```csharp
using Microsoft.Extensions.Caching.Memory;
using MemoizationFactory = Memoization.Memoization;

using var cache = new MemoryCache(new MemoryCacheOptions());

static int Fibonacci(int n) =>
    n < 2 ? 1 : Fibonacci(n - 1) + Fibonacci(n - 2);

var memoizedFib = MemoizationFactory.Create<int, int>(Fibonacci, cache);

int first = memoizedFib(10);  // Computes and caches
int second = memoizedFib(10); // Returns cached result
```

In dependency-injected applications, inject `IMemoryCache` from the DI container and pass it to `Memoization.Create(func, cache)`.

## Overloads & Advanced Usage

### Cache Entry Options

```csharp
using Microsoft.Extensions.Caching.Memory;
using MemoizationFactory = Memoization.Memoization;

using var cache = new MemoryCache(new MemoryCacheOptions());

var options = new MemoryCacheEntryOptions
{
    AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(30),
    SlidingExpiration = TimeSpan.FromMinutes(5),
    Priority = CacheItemPriority.High,
};

var memoized = MemoizationFactory.Create<int, int>(x => x * x, cache, options);
```

### Multi-Parameter Functions

```csharp
using Microsoft.Extensions.Caching.Memory;
using MemoizationFactory = Memoization.Memoization;

using var cache = new MemoryCache(new MemoryCacheOptions());

static double Compute(double x, double y, int iterations)
    => Math.Pow(x + y, iterations % 10);

var memoized = MemoizationFactory.Create<double, double, int, double>(Compute, cache);
double result = memoized(3.14, 2.71, 1000);
```

### Cache Size Limits

When `SizeLimit` is configured on `MemoryCacheOptions`, `MemoryCache` requires every entry to declare a `Size`:

```csharp
using Microsoft.Extensions.Caching.Memory;
using MemoizationFactory = Memoization.Memoization;

using var cache = new MemoryCache(new MemoryCacheOptions
{
    SizeLimit = 1000,
    CompactionPercentage = 0.20,
});

var memoized = MemoizationFactory.Create<int, string>(
    x => x.ToString(),
    cache,
    new MemoryCacheEntryOptions { Size = 1 });
```

### Shared Default Cache (Convenience)

For small scripts or single-instance applications, you can configure `Memoization.DefaultCache` once at startup and omit the `cache` argument:

```csharp
using Microsoft.Extensions.Caching.Memory;
using MemoizationFactory = Memoization.Memoization;

// Process-wide mutable static state — prefer explicit IMemoryCache in DI apps and parallel tests.
MemoizationFactory.DefaultCache = new MemoryCache(new MemoryCacheOptions());

var memoized = MemoizationFactory.Create<int, int>(x => x * x);
```

> **Note:** `Memoization.DefaultCache` is process-wide mutable static state. Prefer passing an explicit `IMemoryCache` instance in dependency-injected applications and parallel test suites to avoid cross-component or cross-test interference.

## Scope & Async Guidance

`Memoization.Net` is designed for **synchronous** functions (`Func<..., TResult>`). **Do not** pass `Task<TResult>` or `ValueTask<TResult>` delegates to `Memoization.Create`:

- **Faulted-task cache poisoning:** A delegate returning `Task<TResult>` returns a `Task` object synchronously, so a faulted or canceled `Task` is cached as a successful value and re-served to subsequent callers until evicted.
- **Single-consumption `ValueTask` hazards:** `ValueTask<TResult>` must not be awaited more than once; caching and returning the same `ValueTask<TResult>` across calls violates its contract and causes undefined behavior.

For caching asynchronous I/O operations with stampede protection, use [`Microsoft.Extensions.Caching.Hybrid`](https://www.nuget.org/packages/Microsoft.Extensions.Caching.Hybrid/) (`HybridCache`).

## Cache Keys & Thread Safety

- Cache keys include the input parameters and are scoped to the delegate returned by each `Create` call, so distinct memoized delegates can share an `IMemoryCache` without key collisions.
- Parameter types should implement value-based `Equals` and `GetHashCode` and remain immutable while cached.
- Cache operations inherit the thread safety of the underlying `IMemoryCache` (for example `MemoryCache` is thread-safe), though concurrent cache misses for the same key may invoke the underlying function more than once before the entry is populated.
- If the wrapped function throws an exception, no cache entry is added and `TrackLinkedCacheEntries` expiration propagation on outer cache entries is not disrupted.

## Verification

[Memoization.Generators](generators/Memoization.Generators.csproj) generates
the overloads during the library build. It is not a separate package.
Use [the native test command](../../tests/README.md#native-net-suites) for
the [contract](tests/Memoization.Tests/MemoizationContractTests.cs) and
[property tests](tests/Memoization.Tests/MemoizationPropertyTests.cs).
Check generated overloads, independent caches and retries after exceptions.
The [package check](tests/test_contract.py) verifies that the generator
assembly stays out of the consumer package.

## Links

- [Source & Documentation](https://github.com/hcoona/three/tree/main/src/public/lib/Memoization)
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/Memoization/CHANGELOG.md)
- [Issue Tracker](https://github.com/hcoona/three/issues)

## License

`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See [LICENSE](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.
