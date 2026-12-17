# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.4.0] - 2026-11-29

### Added

- Complete XML documentation across public `Hjg.Pngcs` and `Hjg.Pngcs.Chunks` types and members (removed `CS1591` suppression).
- Embedded Portable PDBs, SourceLink metadata, bounded package release notes, and shared license payloads.

### Changed

- Aligned target frameworks to `netstandard2.0`, `netstandard2.1`, `net10.0`, and `net11.0`.
- Rewrote consumer `README.md` with progressive read/write/metadata examples and accurate interlaced PNG reading support notes.
- Enriched `<Description>` and normalized `<PackageTags>` in `Hjg.Pngcs.csproj`.
- Stopped packing internal `CompatibilitySuppressions.xml` into the `.nupkg` archive.

## [1.3.1]

### Changed

- Re-licensed NuGet package to `LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`. See [LGPL-3.0-linking-exception.txt](https://github.com/hcoona/three/blob/main/LICENSES/LGPL-3.0-linking-exception.txt) for details.

## [1.2.1] - 2025-07-27

### Added

- Multi-targeting for `netstandard2.0`, `netstandard2.1`, `net8.0`, and `net9.0`, with Native AOT compatibility (`IsAotCompatible`).
- Native `System.IO.Compression.ZLibStream` support on modern .NET targets under a unified compression stream architecture.

### Changed

- Renamed assembly from `pngcs` to `Hjg.Pngcs` and published under NuGet package ID `IO.Github.Hcoona.Pngcs` (following `1.2.0-beta.2`, `1.2.0-beta.11`, and `1.2.0-beta.14` prereleases).
- Consolidated ZLib stream implementations (removed separate `ZlibInputStreamMs` and `ZlibOutputStreamMs` classes).
- Improved string comparisons, dictionary lookups (`TryGetValue`), and allocation paths.
- Updated repository license to `GPL-3.0-or-later`.

### Fixed

- Fixed `PngChunkTIME.GetAsString()` format string issues, stream disposal, and `ThreadStatic` field initialization.

## [1.1.4] - 2012-12-15

### Changed

- Added dual targeting for .NET 4.5 CLR `DeflateStream` and SharpZipLib for older targets under the `Zlib` namespace, with built-in CRC32 and Adler-32 implementations.

### Fixed

- Fixed namespace on internal `PngInterlacer` and replaced CRC test in `PngReader` with Adler-32.

## [1.1.3] - 2012-12-08

### Added

- Support for reading interlaced PNG images (`PngDeinterlacer`).
- Dual `INT` and `BYTE` scanline buffers (`ReadRowInt`/`ReadRowByte`, `WriteRowInt`/`WriteRowByte`, `ReadRowsInt`/`ReadRowsByte`, `ReadSkippingAllRows`).
- On-the-fly unpacking for 1/2/4-bit packed formats (`PngReader.SetUnpackedMode()`).
- `PngMetadata.GetPalette()` and `PngMetadata.CreateNewPalette()`.

## [1.0.96] - 2012-10-21

### Changed

- `SetMax*` limit methods accept `0` for unlimited operation.

### Fixed

- Fixed `PngChunkTIME` output formatting and `PngWriter` initialization when row number is omitted.

## [1.0.95] - 2012-08-14

### Added

- Defensive reader limits (`MaxTotalBytesRead`, `MaxBytesMetadata`, `SkipChunkMaxSize`, `SkipChunkIds`) and `PngChunkSkipped` support.

## [1.0.93] - 2012-06-23

### Added

- Non-sequential row reading (`PngReader.GetRow()`) and `PngWriter.ComputeCompressionRatio()`.

### Fixed

- Fixed `ImageLine.Pack()` / `ImageLine.Unpack()` buffer length checks.

## [1.0.92] - 2012-06-15

### Changed

- Adopted Apache License 2.0, embedded SharpZipLib, and refactored public APIs to C# naming conventions.

## [1.0.91] - 2012-06-10

### Added

- Synchronized port with Java PngJ v0.91 with full PNG chunk implementation.

---

Source repository: [hcoona/three](https://github.com/hcoona/three/tree/main/src/public/lib/Hjg.Pngcs). Original PngCs/PngJ author: Hernán J. González.
