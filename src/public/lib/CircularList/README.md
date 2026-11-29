# CircularList

[![NuGet](https://img.shields.io/nuget/v/IO.Github.Hcoona.Collections.CircularList.svg)](https://www.nuget.org/packages/IO.Github.Hcoona.Collections.CircularList/)

A high-performance, generic fixed-capacity circular buffer (ring buffer) library for .NET. Automatically overwrites the oldest element when full and supports `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`.

## Features

- Fixed positive capacity (`capacity >= 1`), automatically overwriting the oldest element on overflow
- Generic, implementing `IList<T>` and `IReadOnlyList<T>`
- Multi-targeting: `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, `net11.0`
- Zero-allocation dual-segment `GetSegments()` and `CopyTo(Span<T>)`, plus `AsSpan()` contiguous view (zero-allocation when contiguous, allocated snapshot when wrapped)
- Overflow event notification (`OnOverflow`) invoked after ring state transitions complete
- Value-type enumerator with modification-version (`InvalidOperationException`) checks
- Not thread-safe (add external synchronization for concurrent callers)

## Installation

Install from NuGet:

```shell
dotnet add package IO.Github.Hcoona.Collections.CircularList
```

## Quick Start

```csharp
using IO.Github.Hcoona.Collections;

var list = new CircularList<int>(capacity: 3);
list.OnOverflow += (sender, overwritten) =>
{
    Console.WriteLine($"Overwritten: {overwritten}");
};

list.Add(1);
list.Add(2);
list.Add(3);
list.Add(4); // Overwrites 1; list now contains [2, 3, 4]

foreach (var item in list)
{
    Console.WriteLine(item); // Outputs 2, 3, 4
}

var (first, second) = list.GetSegments();
```

## Main API

- `CircularList<T>(int capacity)`: Create a circular list with `capacity >= 1` (`ArgumentOutOfRangeException` if `capacity <= 0`)
- `void Add(T item)`: Append an element, or overwrite the oldest element when full and raise `OnOverflow`
- `T this[int index]`: Logical indexer (`0` is the oldest element; `set` updates in place and invalidates active enumerators)
- `int Capacity` / `int Count`: Fixed capacity and current element count (`0 <= Count <= Capacity`)
- `event EventHandler<T>? OnOverflow`: Raised after an overwrite completes with the evicted element
- `CircularList<T>.Segments GetSegments()`: Zero-allocation `(First, Second)` `ReadOnlySpan<T>` view over internal storage (invalidated on mutation)
- `ReadOnlySpan<T> AsSpan()`: Zero-allocation view when contiguous in the backing array, or an allocated contiguous snapshot when wrapped
- `void CopyTo(Span<T> destination)` / `void CopyTo(T[] array, int arrayIndex)`: Copy active elements in logical order
- `bool Contains(T item)` / `int IndexOf(T item)`: Search active elements in logical order using `EqualityComparer<T>.Default`
- `void Clear()`: Reset count and release element references in cleared slots
- `CircularList<T>.Enumerator GetEnumerator()`: Value-type enumerator that throws `InvalidOperationException` if the collection is mutated during enumeration

## Verification

Contract and invariant verification coverage is recorded in [`docs/validation.md`](https://github.com/hcoona/three/blob/main/src/public/lib/CircularList/docs/validation.md).

## Multi-target Framework Support

| Target Framework | Compatible Platforms  | Notes                |
| ---------------- | --------------------- | -------------------- |
| netstandard2.0   | .NET Framework 4.6.1+ | Uses `System.Memory` |
| netstandard2.1   | .NET Core 3.0+        | Built-in `Span<T>`   |
| net462           | .NET Framework 4.6.2+ | Uses `System.Memory` |
| net10.0          | .NET 10               | All features         |
| net11.0          | .NET 11               | All features         |

## Performance & Use Cases

- Ideal for logs, sliding windows, and any fixed-capacity, cyclic-overwrite scenario
- Backed by a single array with O(1) indexing and `Add`
- `Insert`, `Remove`, and `RemoveAt` are not supported and throw `NotSupportedException`
- `CopyTo`, `IndexOf`, and `Contains` operate in logical oldest-to-newest order

## Links

- [Source & Documentation](https://github.com/hcoona/three/tree/main/src/public/lib/CircularList)
- [Changelog](https://github.com/hcoona/three/blob/main/src/public/lib/CircularList/CHANGELOG.md)
- [Issue Tracker](https://github.com/hcoona/three/issues)

## License

`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`
