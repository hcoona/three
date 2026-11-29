# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Aligned target frameworks to `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`.
- Added embedded Portable PDBs, SourceLink metadata, bounded package release notes, and shared license payloads.
- Rewrote `<PackageDescription>` and consumer `README.md` to accurately document `MsTestLoggerProvider()` and `Logger.LogMessage` forwarding.

## [1.1.1]

### Changed

- Re-licensed NuGet package to `LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`.

## [1.0.1]

### Added

- Initial NuGet release of `IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest` providing `MsTestLoggerProvider` and `MsTestLogger` forwarding `ILogger` messages to MSTest's `Logger.LogMessage`.
- Multi-targeting for `netstandard2.0`, `netstandard2.1`, `net462`, `net8.0`, and `net9.0`.
