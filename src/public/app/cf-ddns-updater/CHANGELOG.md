# Changelog

This project uses [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Fixed

- Start without loading or watching configuration files in the working directory.

## [1.0.0] - 2026-11-30

### Added

- Reconcile Cloudflare A and AAAA records with your current public addresses.
- Configure domains and API access through environment variables.
- Download NativeAOT archives for Linux x64 and Windows x64, with build-only archives for Linux ARM64 and Apple Silicon and Intel Macs.
- Use the included systemd service and timer examples to schedule updates on Linux x64.
