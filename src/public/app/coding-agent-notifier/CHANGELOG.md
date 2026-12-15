# Changelog

This project uses [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Fixed

- Preserve comments and formatting on upgrade by leaving VS Code settings
  files untouched when their Local hook registration is already current.

## [1.0.0]

First release under the Coding Agent Notifier name. Use the
[downloads and compatibility guide](https://github.com/hcoona/three/blob/main/src/public/app/coding-agent-notifier/README.md#downloads-and-compatibility) to
choose an archive.

### Added

- Download self-contained archives for Windows x64 and WSL on Linux x64.
  Linux ARM64, Apple Silicon, and Intel Mac archives are available as build-only.
- Use the same user extension for VS Code Copilot and standalone Copilot
  CLI. Installation and diagnostics explain how to verify editor activation.

### Fixed

- Suppress repeated callbacks for a pending question after its queued file
  has been consumed, while preserving distinct questions with equal text.
- Prevent a new Copilot session from sending an old queued notification
  again while its original worker is still delivering it.

### Upgrade notes

- Remove the former VS Code Copilot Telegram Hook before installing
  `coding-agent-notifier`. Follow the
  [fresh installation steps](https://github.com/hcoona/three/blob/main/src/public/app/coding-agent-notifier/README.md#install)
  and configure Telegram credentials again.

## VS Code Copilot Telegram Hook 1.0.0

### Added

- Download self-contained Native AOT archives for Linux x64 and Windows x64.
- Receive Telegram notifications for standalone GitHub Copilot CLI root sessions and for VS Code sessions using the legacy Local harness.
- Install, upgrade, diagnose, and uninstall the user-level integrations with one command-line tool.

### Compatibility

- VS Code's default Copilot harness uses different hook discovery. This release integrates with the legacy Local harness while it remains available.
