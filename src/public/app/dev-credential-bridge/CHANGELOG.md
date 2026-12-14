# Changelog

## [Unreleased]

### Added

- Azure DevOps bindings accept explicit `common` and `organizations` tenant
  selectors with an eligible multitenant Entra CLI Profile.
- The WSL 2 x64 tarball uses the separately installed Windows Entra CLI for
  silent Git, NuGet, Python and npm/pnpm authentication. Install .NET 11 in
  WSL and use the Linux .NET 11 SDK for NuGet operations.
- A versioned Windows x64 ZIP with one public command directory, a private
  NuGet plugin and keyring helper, and a Python import backend for Twine.
- Manual installation, upgrade, rollback and removal instructions in the ZIP.

### Changed

- Move the Git helper and npm/pnpm command from the internal bundle's separate
  directories into `bin`. Update private helper and module paths when replacing
  an internal installation. Operator configuration stays outside the bundle.
