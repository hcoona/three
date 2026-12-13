# Changelog

## [Unreleased]

### Added

- Azure DevOps bindings accept explicit `common` and `organizations` tenant
  selectors with an eligible multitenant Entra CLI Profile.
- Native WSL 2 x64 adapters built from source can call a Windows Entra CLI
  through interop for silent Git, NuGet, Python and npm/pnpm authentication.
- A versioned Windows x64 ZIP with one public command directory, a private
  NuGet plugin and keyring helper, and a Python import backend for Twine.
- Manual installation, upgrade, rollback and removal instructions in the ZIP.

### Changed

- Move the Git helper and npm/pnpm command from the internal bundle's separate
  directories into `bin`. Update private helper and module paths when replacing
  an internal installation. Operator configuration stays outside the bundle.
