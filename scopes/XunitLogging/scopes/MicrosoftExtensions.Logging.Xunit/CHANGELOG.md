# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Clarified that the xUnit v3 companion package is available on NuGet.

## [1.3.1]

### Changed

- Added a link to the companion package for xUnit v3.
- Shared the logging implementation with the xUnit v3 package while preserving the xUnit v2 public API and output.
- Stabilized NuGet archive timestamps to support reproducible package builds.

## [1.3.0] - 2026-11-29

### Added

- Added `XunitLoggerOptions` (`IncludeScopes`, `MinLevel`, `Filter`) and new constructor overloads on `XunitLoggerProvider` and `XunitLogger` while preserving backward-compatible defaults.
- Implemented `ISupportExternalScope` on `XunitLoggerProvider` and wired `XunitLogger.BeginScope<TState>` with optional scope rendering (`IncludeScopes = true`).
- Added `XunitLoggerExtensions.AddXunit` extension methods for `ILoggingBuilder` dependency-injection registration.

### Changed

- Added a `notnull` constraint and a nullable return annotation to `XunitLogger.BeginScope<TState>` on `net11.0`. Nullable state arguments or dereferencing the return value can produce compiler warnings when consumers rebuild.
- Aligned target frameworks to `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`.
- Added embedded Portable PDBs, SourceLink metadata, bounded package release notes, and shared license payloads.
- Clarified xUnit v2 (`Xunit.Abstractions.ITestOutputHelper`) scope in `<PackageDescription>` and `README.md`, and fixed the NuGet package ID in installation instructions.

## [1.2.1]

### Changed

- Re-licensed NuGet package to `LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`.

## [1.1.1]

### Changed

- Added multi-target support for `netstandard2.0`, `netstandard2.1`, `net462`, `net8.0`, and `net9.0` with nullable reference types on modern targets and XML documentation generation.

## [1.1.0-beta.1.g5120d81]

### Changed

- Migrated project to the `OneDotNet` monorepo layout with Nerdbank.GitVersioning.

## [1.0.0]

### Added

- Initial NuGet release of `MicrosoftExtensions.Logging.Xunit` providing `XunitLoggerProvider` and `XunitLogger` for xUnit v2 (`Xunit.Abstractions.ITestOutputHelper`).
