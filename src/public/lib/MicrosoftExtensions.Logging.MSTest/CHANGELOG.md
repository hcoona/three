# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2026-11-29

### Added

- Added per-test `TestContext` constructors and `ILoggingBuilder.AddMSTest(TestContext)`.

### Changed

- Added a `notnull` constraint to `MsTestLogger.BeginScope<TState>` on `netstandard2.1`, `net10.0`, and `net11.0`. Nullable state arguments can produce compiler warnings when consumers rebuild.
- Aligned target frameworks to `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`.
- Added embedded Portable PDBs, SourceLink metadata, bounded package release notes, and shared license payloads.
- Replaced reflective ambient logging with a direct MSTest call for the existing constructors.
- Raised the minimum dependencies to MSTest.TestFramework 4.3.3 and Microsoft.Extensions.Logging 10.0.14.

## [1.1.1]

### Changed

- Re-licensed NuGet package to `LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`.

## [1.0.1]

### Added

- Initial NuGet release of `IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest` providing `MsTestLoggerProvider` and `MsTestLogger` forwarding `ILogger` messages to MSTest's `Logger.LogMessage`.
- Multi-targeting for `netstandard2.0`, `netstandard2.1`, `net462`, `net8.0`, and `net9.0`.
