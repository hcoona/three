# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.0.0] - 2026-11-29

### Breaking Changes

- Enforce positive capacity (`capacity >= 1`) in `CircularList<T>(int capacity)` by throwing `ArgumentOutOfRangeException` when `capacity <= 0`.
- Reject `Insert`, `Remove`, and `RemoveAt` consistently with `NotSupportedException`.
- Raise `OnOverflow` after the ring buffer state transition completes, and invalidate active enumerators on indexer `set` as well as `Add` and `Clear`.

### Added

- `IReadOnlyList<T>` interface implementation.
- Zero-allocation `GetSegments()` returning `CircularList<T>.Segments` (`First` and `Second` `ReadOnlySpan<T>`) and `CopyTo(Span<T>)`.
- Value-type `CircularList<T>.Enumerator` with fail-fast version checks.
- Embedded Portable PDBs and SourceLink metadata, bounded package release notes, and shared license payloads.

### Fixed

- Fixed non-full `Add` throwing, `Clear` retaining managed element references, and overflowing index/slice arithmetic.

### Changed

- Aligned target frameworks to `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`.
- Fixed `<PackageDescription>` and consumer documentation to accurately describe fixed-capacity ring-buffer semantics.

## [1.1.1]

### Changed

- Re-licensed NuGet package to `LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`.

## [1.0.2]

### Added

- Initial NuGet release of `IO.Github.Hcoona.Collections.CircularList` implementing `IList<T>` over a fixed-capacity cyclic array with `OnOverflow` notifications.
- Multi-targeting for `netstandard2.0`, `netstandard2.1`, and `net462`.
