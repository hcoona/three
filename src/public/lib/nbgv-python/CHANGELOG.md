# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [3.0.0rc1]

See the [2.x to 3.0 migration guide](https://github.com/hcoona/three/blob/main/src/public/lib/nbgv-python/docs/migration-3.md)
for build configuration and compatibility changes.

### Changed

- **Breaking:** Move generated version files to the explicit Hatch build hook. Version queries are read-only and sdists retain the generated file for Git-free wheel builds.
- **Breaking:** Run typed version retrieval in the target directory and bind relative launchers before changing the child directory. Forwarding keeps its current directory semantics.
- **Breaking:** Use a strict SemVer2 prerelease vocabulary in Hatch and in the string helper for SemVer2-family fields. Configure replacement labels explicitly. Make bare phases opt-in and reserve zero for them when enabled.
- **Breaking:** Derive non-public versions from NBGV's reported height and emitted version commit. They sort below their public counterpart. Migrate non-public `dev.N` recipes to a numbered prerelease phase.
- **Breaking:** Validate package selectors against the original NBGV facts and their SemVer2 reference. Migrate unsupported selectors to `SemVer2`. For standalone Python strings use `field="pep440"` instead of a generic dispatch name.
- **Breaking:** Keep NBGV tuple values in their original JSON types. Convert numeric-looking strings explicitly if needed. The normalized prerelease option reads the source prerelease and rejects unsupported forms.
- Preserve the selected raw value in the `version` template field and expose the .NET version separately as `Version`.

### Added

- Opt in to `public-index` to reject non-public builds and builds carrying metadata before writing generated files.

## [2.1.0] - 2026-11-27

### Added

- Ship a PEP 561 `py.typed` marker so downstream type checkers consume inline type annotations.
- Declare Python 3.14 and `Typing :: Typed` PyPI classifiers, and include `CHANGELOG.md` in verified source distributions.

### Changed

- Point `Homepage` and `Repository` metadata URLs to `src/public/lib/nbgv-python` and focus `README.md` installation guidance on external package consumers.

### Fixed

- Preserve NBGV command diagnostics while exposing a Hatchling-compatible runtime error.

## [2.0.0] - 2025-12-18

### Changed

- **BREAKING**: The `version` template field now contains the raw NBGV version string instead of the PEP 440 normalized version. Use `normalized_version` for the PEP 440 compliant string.
- **BREAKING**: Map unrecognized prerelease labels to `.dev` suffixes to preserve version ordering (e.g., `1.0.0-ci` becomes `1.0.0.dev0+ci`, `1.0.0-ci.1` becomes `1.0.0.dev1+ci`). Complex prerelease tags that cannot be mapped will now raise an error.
- **BREAKING**: Render boolean version-tuple components as Python boolean literals (`True`/`False`) instead of quoted strings.

### Fixed

- Avoid accidental path duplication when invoking `nbgv get-version` with a relative project directory
- Fix `GitVersion` mapping protocol behavior (missing keys now raise `KeyError`; iteration/length reflect all supported keys)
- Ensure single-element version tuples are rendered with a trailing comma
- Fix documentation links in project metadata
- Use strict SemVer 2.0 regex for version parsing
- Raise `NbgvVersionNormalizationError` when version normalization fails, instead of a generic `RuntimeError`.

## [1.1.0] - 2025-12-17

### Added

- Add project URLs metadata to pyproject.toml

### Fixed

- Fix linting issues and improve code quality

## [1.1.0b1] - 2025-11-09

### Added

- Replace VersionRevision with BuildNumber in version tuple
- Add epoch support for versioning
- Enhance version tuple configuration options
- Prefer normalized version in Python templates
- Support templated version files in Hatch plugin
- Update default version field to SemVer2

### Documentation

- Clarify epoch handling in version-tuple configuration
- Update README.md for Write Version File in Hatch Integration
- Update README.md for Pypi Preview

### Changed

- Bump Version from 1.0.0b1 to 1.1.0b1

## [1.0.0b1] - 2025-11-08

### Added

- Introduce nbgv-python Package
