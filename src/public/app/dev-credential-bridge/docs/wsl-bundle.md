# Dev Credential Bridge for WSL 2 x64

Use this Buddy bundle inside a trusted WSL 2 x64 distribution on Windows
11 x64. Enable Windows interop and use the default drive mounts under
`/mnt`. Install the [.NET 11 x64 runtime](https://dotnet.microsoft.com/download/dotnet/11.0)
in the Linux distribution and make it discoverable by Linux .NET apphosts.
For NuGet operations install the .NET 11 Linux x64 SDK. From WSL, run
`dotnet --list-runtimes` and look for `Microsoft.NETCore.App 11.0.x`.

Separately install the compatible Windows x64 Entra CLI on the Windows host
and configure the appropriate Windows Client Profile. Follow the source
revision and profile guidance for the paired candidate. Keep the provider,
its profiles and Bridge configuration outside the bundle. The CLI uses the
existing Windows sign-in session and WSL operations request silent acquisition.
See the [Windows CLI and Bridge configuration guidance](https://github.com/hcoona/three/blob/main/src/public/app/dev-credential-bridge/docs/windows-bundle.md#setup).

## Manual installation

Compare the archive SHA-256 and source revision with the candidate's
preparation record. Extract the complete archive to a fresh versioned
directory on the Linux filesystem. Keep the sibling files in each
adapter directory together. Licenses and notices are in `share/licenses`.

```bash
archive="$HOME/Downloads/dev-credential-bridge-<version>-linux-x64.tar.gz"
bundle="$HOME/.local/opt/dev-credential-bridge/<version>"
umask 077
mkdir -p -- "$(dirname -- "$bundle")"
mkdir -- "$bundle" && tar -xzf "$archive" -C "$bundle"
export PATH="$bundle/bin:$PATH"
command -v git-credential-devcred-bridge dev-credential-bridge
dev-credential-bridge --help
```

In the examples, replace `<version>` with the candidate version. Confirm
that both commands resolve inside the installed version. Add `libexec/keyring`
to PATH only for actions that need this keyring helper.

## Client configuration

Create the Bridge configuration in `${XDG_CONFIG_HOME:-$HOME/.config}/DevCredentialBridge/config.json`
with private directory and file permissions (700 and 600). You can also set
`DEV_CREDENTIAL_BRIDGE_CONFIG` to an absolute Linux path. Enter the provider
and profile paths as absolute Windows drive paths in the configuration.
Use the exact account, tenant and source required by each binding.

- **Git** selects the `devcred-bridge` helper using the installed `bin`
  directory on PATH. Enable `credential.useHttpPath` for the Azure Repos URL.
- **NuGet** sets `NUGET_NETCORE_PLUGIN_PATHS` to
  `$bundle/libexec/nuget/CredentialProvider.DevCredentialBridge.dll`.
  Use a fresh restore for each selected account.
- **pip and uv** use subprocess keyring with `$bundle/libexec/keyring` on
  PATH for the invocation and the configured Python index. For Twine, use a
  Python environment with keyring, put `$bundle/share/python` on PYTHONPATH,
  set `PYTHON_KEYRING_BACKEND=dev_credential_bridge_keyring.BridgeKeyring`,
  and set `DEV_CREDENTIAL_BRIDGE_KEYRING_EXE` to
  `$bundle/libexec/keyring/keyring`.
- **npm and pnpm** invoke `dev-credential-bridge run --binding NAME` with
  the absolute Linux client path and the exact registry in the binding.

See the [WSL setup and client arguments](https://github.com/hcoona/three/blob/main/src/public/app/dev-credential-bridge/docs/wsl-entra.md)
for complete examples. Those commands show source build paths. Use the
installed `bin`, plugin, keyring and Python paths listed above in their place.
To remove a version, remove its PATH entry, clear
client settings that point at it and delete the extracted version directory.
