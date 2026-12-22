# Changelog

This project uses [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.1.1] - 2026-12-08

### Changed

- Prepare APT packages for the new signed repository and normalize build paths
  for repeatable NativeAOT and Debian package builds.

## [1.1.0] - 2026-12-03

### Added

- Add APT packages for Debian 13 and Ubuntu 24.04 and 26.04 LTS on amd64, with
  installation and systemd migration instructions.

### Changed

- Apply tighter systemd sandboxing to the Linux service and document CPU
  requirements for the .NET 11 NativeAOT builds.

### Fixed

- Start without loading or watching configuration files in the working directory.

## [1.0.0] - 2026-11-30

### Added

- Reconcile Cloudflare A and AAAA records with your current public addresses.
- Configure domains and API access through environment variables.
- Download NativeAOT archives for Linux x64 and Windows x64, with build-only archives for Linux ARM64 and Apple Silicon and Intel Macs.
- Use the included systemd service and timer examples to schedule updates on Linux x64.
