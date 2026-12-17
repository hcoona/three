# Changelog

## [1.0.0]

### Added

- Windows 11 x64 portable Native AOT package, with separate debug symbols and
  SHA-256 sidecars for both archives.
- Protocol 1 authentication with explicit account and Profile selection through
  Windows Web Account Manager. The bundled Visual Studio Profile is opt-in and
  uses a Microsoft-owned registration; this project is not a Microsoft product
  and does not control the registration's availability.

### Installation

- Keep `msalruntime.dll` next to `entra-auth-unofficial.exe`. The executable is
  unsigned; a SHA-256 checksum does not bypass Windows trust policy.
- See the [package guide](https://github.com/hcoona/three/blob/main/src/public/app/unofficial-microsoft-entra-authentication-cli/packaging/windows/README.md) and
  [privacy notice](https://github.com/hcoona/three/blob/main/src/public/app/unofficial-microsoft-entra-authentication-cli/docs/privacy.md).
  The ZIP does not replace or uninstall AzureAuth.
