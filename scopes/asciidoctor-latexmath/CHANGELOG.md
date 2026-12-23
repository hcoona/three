# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- Preserve interior U+FEFF in multiline formula and preamble identity.
  Only the initial BOM is ignored. Rebuild affected documents and
  images together; the old key could select the wrong formula.
- Reject invalid effective cache or retention booleans with an
  actionable message instead of silently using the default.
- Respect positional block formats and report invalid values before
  rendering. Warn when changing a target's existing extension.
- Keep the intermediate PDF on successful debug renders, including
  cache bypass. Preserve source and log when a converter is missing and
  atomically replace retained files. The default cache stays hidden.
- Resolve relative images under the output directory, so HTML generated
  into a different folder can find them. Warn on reserved jobs and log
  replacement of an old target on a miss at DEBUG.
- Link the packaged README to the cache contract without relying on
  access to the checkout.
- Preserve the complete executable name and give a hint on missing tools.
  On nonzero exit, keep the command and distinct, escaped streams in
  the error placeholder and identify retained logs when available.

These are patch-level repairs to existing interfaces (P2–P5). The stage
order and key fields have not changed. The 3.0.1 development version
keeps ambiguous 3.0.0 entries cold without deleting them. This is not
a release or a claim of version continuity.

## [3.0.0]

### Upgrade Notes

- Legacy cache entries are left on disk and regenerated on demand. The first
  build after upgrading can take longer. The cache key now separates different
  LaTeX engines and effective commands.
- Automatic image filenames change. Regenerate HTML and its images together.
  Use an explicit block target when another document needs to link to a
  caller-chosen filename.
- Ruby callers constructing `CacheKey` directly must pass `engine_family:`
  and `engine_arguments:`. The old `FIELDS_ORDER` constant has been removed.

### Changed

- Automatic filenames include the render configuration so multiple variants of
  the same formula can coexist.

### Fixed

- Restore the selected artifact on a cache hit when its target contains stale
  bytes, is missing, or is a symbolic link.
- Select only installed converters during default detection and respect
  `%nocache` when an element also sets `cache=true`.
- Within one document, detect conflicting automatic and explicit image targets,
  including directory aliases, before a render can overwrite a different formula's image.
- Apply the expression timeout across compilation, conversion, and process
  output.
- Regenerate entries with malformed cache metadata and reject converter
  overrides that do not point to executable files.

## [2.1.0] - 2026-11-27

### Added

- YARD API documentation comments across public modules, extension processors,
  `RendererService`, and error classes for `RubyDoc.info`.
- `changelog_uri` gemspec metadata and `CHANGELOG.md` packaging in the built
  `.gem` archive.

### Changed

- Migrated the gem into the `hcoona/three` monorepo under
  `src/public/lib/asciidoctor-latexmath` with NBGV-backed version projection and
  updated repository/documentation links.
- Removed the exact Ruby interpreter pin from `Gemfile` in favor of the
  gemspec's `>= 3.2` runtime requirement, and aligned `README.md` prerequisites,
  source installation commands, and consumer-facing security/caching notes.

## [2.0.0] - 2025-10-07

### Changed

- Set the minimum supported Ruby runtime requirement to `>= 3.2` for the `2.0`
  release line.

### Added

- Cross-platform path utilities (`PathUtils`) to normalize Windows separators and
  honor `imagesoutdir`/`cachedir` precedence across platforms.
- Governance audit script (`scripts/governance_audit.rb`) with corresponding
  coverage spec to verify requirement traceability.
- Extended integration and performance coverage via large formula timing, format
  variants, spawn counting, cache enumeration guards, and memory retention spot
  checks.

## [0.1.0] - 2025-10-05

### Added

- Initial public release of the `asciidoctor-latexmath` extension.
- Offline LaTeX rendering pipeline for `latexmath` blocks and inline macros with
  deterministic caching and atomic writes.
- SVG, PDF, and PNG output stages with tool selection and timeout enforcement.
- Accessibility defaults (`role="math"` and `alt` text) and structured
  placeholders for logged errors.
- Statistics collection that reports render counts and cache hits via a single
  log line.
- Comprehensive RSpec + Aruba suite covering contracts, integration scenarios,
  performance smoke tests, and governance checks.
- Documentation set including README attribute tables, design reference,
  quickstart samples, and runnable examples in `examples/`.
