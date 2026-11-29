# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.3.0] - 2026-11-29

### Fixed

- Scope cache keys per returned memoized delegate so distinct functions sharing an `IMemoryCache` do not collide on identical arguments.
- Apply `MemoryCacheEntryOptions` directly to the cache entry inside `GetOrCreate` without disrupting `TrackLinkedCacheEntries` expiration propagation on exceptions.

### Changed

- Aligned target frameworks to `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`.
- Added embedded Portable PDBs, SourceLink metadata, bounded package release notes, and shared license payloads.
- Enabled XML documentation generation and removed the local `SA0001` suppression in `Memoization.Generators`.
- Updated `README.md` and `DefaultCache` XML documentation to lead with explicit `IMemoryCache` usage, document `DefaultCache` as process-wide mutable static state, and clarify synchronous-only scope (recommending `HybridCache` for async I/O caching).

## [1.2.1]

### Changed

- Replaced T4 templates with the `Memoization.Generators` Roslyn incremental source generator.
- Re-licensed NuGet package to `LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`.

## [1.1.1]

### Changed

- Added multi-framework targeting (`netstandard2.0`, `netstandard2.1`, `net462`, `net8.0`, and `net9.0`), nullable reference type annotations, and XML documentation generation.

## [1.1.0-beta.1]

### Changed

- Migrated project to the `OneDotNet` monorepo layout with Nerdbank.GitVersioning.

## [1.0.0]

### Added

- Initial NuGet release of `Memoization.Net` (`Memoization.Create` overloads for 1–16 parameters backed by `IMemoryCache` and `MemoryCacheEntryOptions`, targeting `netstandard2.0`).
