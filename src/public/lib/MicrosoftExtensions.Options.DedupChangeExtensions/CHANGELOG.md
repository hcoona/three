# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.3.0] - 2026-11-29

### Changed

- Aligned target frameworks to `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`.
- Added embedded Portable PDBs, SourceLink metadata, bounded package release notes, and shared license payloads.
- Documented `[Serializable]`, `EnableUnsafeBinaryFormatterSerialization`, `System.Runtime.Serialization.Formatters`, and non-AOT prerequisites in `README.md` and XML documentation.

## [1.2.1]

### Changed

- Re-licensed NuGet package to `LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`.

## [1.1.1]

### Changed

- Added multi-target support for `netstandard2.0`, `netstandard2.1`, `net462`, `net8.0`, and `net9.0` with nullable reference types on modern targets.
- Added `System.Runtime.Serialization.Formatters` package reference and `SYSLIB0011` suppression for `.NET 9.0` builds, and switched hash comparison to `MemoryExtensions.SequenceEqual` where available.

## [1.0.2]

### Fixed

- Packaging and metadata updates.

## [1.0.1]

### Fixed

- Packaging and dependency updates.

## [1.0.0]

### Added

- Initial NuGet release of `MicrosoftExtensions.Options.DedupChangeExtensions` providing `OnChangeDedup` extension methods for `IOptionsMonitor<TOptions>`.
