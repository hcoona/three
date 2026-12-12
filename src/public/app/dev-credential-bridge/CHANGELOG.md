# Changelog

## [Unreleased]

### Added

- A versioned Windows x64 ZIP with one public command directory, a private
  NuGet plugin and keyring helper, and a Python import backend for Twine.
- Manual installation, upgrade, rollback and removal instructions in the ZIP.

### Changed

- Move the Git helper and npm/pnpm command from the internal bundle's separate
  directories into `bin`. Update private helper and module paths when replacing
  an internal installation. Operator configuration stays outside the bundle.
