# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2026-11-29

### Added

- Implemented `IDisposable` on `WebHdfsFileProvider` with shared `HttpClient` reuse across `GetFileInfo`, `GetDirectoryContents`, enumerated child entries, and `Watch`.
- Added `WebHdfsFileProvider` constructor overloads accepting a caller-supplied `HttpClient` (`disposeClient = false`) or `HttpMessageHandler` (`disposeHandler = true`) with explicit ownership rules.
- Added source-generated `System.Text.Json` serialization (`WebHdfsJsonSerializerContext`) and enabled `IsAotCompatible` for `net7.0+`.

### Changed

- Aligned target frameworks to `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`.
- Added embedded Portable PDBs, SourceLink metadata, bounded package release notes, and shared license payloads.
- Updated `<PackageDescription>` and consumer `README.md` to document `HttpClient` reuse/`IDisposable` constructors, single-path `Watch` semantics, read-only scope, and Native AOT compatibility.

## [1.1.1]

### Changed

- Re-licensed NuGet package to `LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`.

## [1.0.2]

### Changed

- Stabilized multi-target support (`netstandard2.0`, `netstandard2.1`, `net462`, `net8.0`, and `net9.0`) with nullable reference type annotations and `System.Text.Json` deserialization.

## [0.4.1-beta.1.g1246c63]

### Changed

- Prerelease packaging update in the `OneDotNet` monorepo layout.

## [0.4.0]

### Changed

- Updated `WebHdfsFileProvider`, `WebHdfsFileInfo`, `WebHdfsDirectoryContents`, and `PollingFileChangeToken` error handling and WebHDFS response parsing.

## [0.3.1]

### Fixed

- Packaging and dependency metadata updates.

## [0.3.0]

### Added

- Added `PollingFileChangeToken` for single-path `Watch` polling (rejecting `*` wildcard patterns with `NotSupportedException`).

## [0.2.0]

### Added

- Added `WebHdfsDirectoryContents` directory enumeration over WebHDFS `LISTSTATUS`.

## [0.1.0]

### Added

- Initial NuGet release of `WebHdfs.Extensions.FileProviders` with `WebHdfsFileProvider` and `WebHdfsFileInfo` for reading HDFS files via WebHDFS.
