# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [3.0.0] - 2026-11-29

### Breaking Changes

- Replaced `PhiFailureDetector`, `IWithStatistics`, `LongIntervalHistoryCollection`, and
  raw tick `PhiFunc` delegates with `PhiAccrualFailureDetector`, immutable
  `PhiAccrualFailureDetectorOptions`, `PhiDistribution`, `PhiSnapshot`, and
  `HeartbeatStatistics`.
- Replaced raw timestamp-tick configuration parameters with `TimeSpan` options
  (`MinStandardDeviation`, `AcceptableHeartbeatPause`, `InitialHeartbeatEstimate`) and
  optional constructor `TimeProvider` injection.
- Replaced separate volatile state reads with atomic `PhiSnapshot Evaluate()` alongside
  verb methods `RecordHeartbeat()`, `GetPhi()`, `IsAvailable()`, and `Reset()`.

### Bug Fixes & Numerical / Concurrency Improvements

- Fixed single-heartbeat bootstrap degeneracy (`0.0 / 0.0 = NaN` in v2) via an explicit
  `Idle -> Bootstrapping -> Active` lifecycle anchored at `InitialHeartbeatEstimate`.
- Fixed 64-bit integer tick-squaring overflow (previously overflowing `long` at `~3.037 s`
  intervals on 1 GHz `TimeProvider.System`), low-jitter variance cancellation, and
  post-outlier eviction variance collapse via a two-stack Chan pairwise-variance sliding
  window in `double` seconds.
- Fixed `PhiDistribution.Exponential` scale mismatch (`(t / mean) * log10(e)` instead of
  the unscaled `t / mean` natural-log ratio, scaling $\phi$ by $\approx 0.4343\times$ relative to v2),
  aligning both `Normal` and `Exponential` modes to $-\log_{10} P(T > t)$.
- Fixed `PhiDistribution.Normal` deep-tail underflow to `+Infinity` (`y >= 25.4` where
  `Math.Exp(-z) == 0.0`) using a unified softplus evaluator and Goldberg's `log1p`
  formulation across all target frameworks.
- Fixed non-linearizable queries by acquiring `(IsMonitoring, Moments, Elapsed)` atomically
  under a single lock (`System.Threading.Lock` on .NET 9+).
- Added TLA+/TLC and Z3 formal specifications plus `CsCheck` property-based verification.

### Changed

- Aligned target frameworks to `netstandard2.0`, `netstandard2.1`, `net462`, `net10.0`, and `net11.0`.
- Added embedded Portable PDBs, SourceLink metadata, bounded package release notes, and shared license payloads.

## [2.1.1]

### Changed

- Re-licensed NuGet package to `LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`.

## [2.0.2]

### Changed

- Updated `PhiFailureDetector` to use `TimeProvider` (with `Microsoft.Bcl.TimeProvider` on `netstandard2.0`, `netstandard2.1`, and `net462`), exposing `Report()`, `Phi()`, `IWithStatistics`, `LongIntervalHistoryCollection`, and `Exponential` / `Normal` distribution delegates.
- Multi-targeted `netstandard2.0`, `netstandard2.1`, `net462`, `net8.0`, and `net9.0` with nullable reference type annotations and XML documentation.

## [1.0.0]

### Changed

- Stabilized the initial `PhiFailureDetector` public API (`Report()`, `Phi()`, `LongIntervalHistoryCollection`, and `IWithStatistics`).

## [0.1.1]

### Fixed

- Package metadata and documentation updates following the initial release.

## [0.1.0]

### Added

- Initial NuGet release of `PhiFailureDetector` implementing the $\varphi$ accrual failure detector with configurable interval history and `Exponential` / `Normal` distributions.
