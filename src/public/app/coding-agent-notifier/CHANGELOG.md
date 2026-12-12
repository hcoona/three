# Changelog

This project uses [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Prepare build-only Native AOT archives for Linux ARM64, Apple Silicon, and
  Intel Macs.

### Fixed

- Prevent a new Copilot session from sending an old queued notification
  again while its original worker is still delivering it.

## [1.0.0]

### Added

- Download self-contained Native AOT archives for Linux x64 and Windows x64.
- Receive Telegram notifications for standalone GitHub Copilot CLI root sessions and for VS Code sessions using the legacy Local harness.
- Install, upgrade, diagnose, and uninstall the user-level integrations with one command-line tool.

### Compatibility

- VS Code's default Copilot harness uses different hook discovery. This release integrates with the legacy Local harness while it remains available.
