# Changelog

## [Unreleased]

Development previews at this revision contain the 2.0.0 changes below.

## [2.0.0] - 2026-11-30

### Changed

- Rebuilt the Windows x64 editor as a self-contained WinUI 3 NativeAOT app.
- Bundled SVG-Edit 7.4.2 for editing SuperMemo image occlusions.
- Included the user guide, changelog, license texts, and third-party notices in
  both the installer and the portable ZIP.

### Fixed

- Preserved quotes, backslashes, and line breaks when reopening saved overlays.
- Excluded build inputs from installed and portable packages.

### Security

- Isolated the bundled editor page and limited its local background access to the
  selected PNG.
