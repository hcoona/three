# Unofficial Microsoft Entra Authentication CLI

> [!IMPORTANT]
> **Unofficial Microsoft Entra Authentication CLI** is an independent, unofficial authentication
> engine inspired by [AzureAuth](https://aka.ms/azureauth), originally created as a clean-room `main-v2` line in a fork of
> [Microsoft Authentication CLI](https://github.com/AzureAD/microsoft-authentication-cli).
> It is not a Microsoft release and receives no Microsoft support or sponsorship. See
> [Project Identity and Posture](docs/project.md) for the canonical identity, support,
> and release posture.

## Documentation

Start with:

- [Product purpose and boundary](docs/product/vision.md)
- [User goals and primary journey](docs/product/user-stories.md)
- [Current authorized work](../../../../docs/delivery-wave.md)
- [Project record index](docs/README.md)
- [Human contribution workflow](../../../../CONTRIBUTING.md)
- [Security reporting](docs/project.md#security-reporting)
- [Privacy notice](docs/privacy.md)

## Windows Portable Package

The Windows x64 command is `entra-auth-unofficial`, built as an unsigned portable zip
that you extract into a directory of your choice. Historical `0.1.0-alpha` prereleases
through `0.1.0-alpha.37` were published on
[`hcoona/microsoft-authentication-cli` Releases](https://github.com/hcoona/microsoft-authentication-cli/releases);
the monorepo also published Buddy prereleases. Download the
[1.0.0 Windows x64 ZIP and checksums](https://github.com/hcoona/three/releases/tag/release/entra-auth-unofficial/v1.0.0).
The [package README](packaging/windows/README.md) covers installation, use from Windows and
WSL, the bundled Visual Studio compatibility Profile and its limits, and removal.

### WinGet uninstall limitation

The proposed WinGet package adds the installation directory to the user PATH so
that `msalruntime.dll` stays beside the executable. In a local manifest test,
WinGet v1.30.320 removed the command, package registration and files but left
the now-missing directory in the user PATH. This matches
[WinGet issue #6160](https://github.com/microsoft/winget-cli/issues/6160);
the [versioned installer source](https://github.com/microsoft/winget-cli/blob/e83fda9e19f52f1fc302935f7338bb6f0444d4d1/src/AppInstallerCLICore/PortableInstaller.cpp#L242-L267)
preserves unverified portable PATH entries. If this occurs, verify that the
package is uninstalled and the exact directory no longer exists before removing
only that stale entry in your user environment settings. Do not remove the
shared WinGet Links directory or other packages' entries. Manual ZIP extraction
does not change PATH.

## Upstream and License

See [`UPSTREAM.md`](UPSTREAM.md) for the canonical upstream relationship and import
policy. The project is licensed under
`LGPL-3.0-or-later WITH LGPL-3.0-linking-exception`
([`COPYING`](../../../../COPYING), [`COPYING.LESSER`](../../../../COPYING.LESSER), and
[`LGPL-3.0-linking-exception.txt`](../../../../LICENSES/LGPL-3.0-linking-exception.txt)).
