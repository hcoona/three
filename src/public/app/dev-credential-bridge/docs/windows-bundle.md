# Dev Credential Bridge for Windows x64

This portable prerelease bundle contains the Windows x64 Git helper for Azure
Repos HTTPS, the NuGet plugin, the Python keyring helper and the script
wrapper for Azure Artifacts. These four Native AOT executables need no
separate .NET runtime. Use the .NET 11 SDK for NuGet operations.

## Scope and prior verification

These observations cover the internal layout. On Windows 11 x64, Git for Windows 2.56.1 found the extracted helper on PATH.
.NET SDK 11.0.100 launched the managed plugin through the explicit
`NUGET_NETCORE_PLUGIN_PATHS` setting. The plugin advertised authentication and
declined an unbound loopback source as expected. On the owner's Windows host,
the read-only campaign completed a Git clone with the Bridge helper, a
private NuGet restore with SDK 10.0.404, and private pip and npm downloads.
pip was configured to use the extracted keyring helper, and npm ran through
the extracted wrapper. [Git receipt](https://github.com/hcoona/three/pull/2309),
[NuGet restore evidence](https://github.com/hcoona/three/blob/main/src/public/app/dev-credential-bridge/docs/nuget-entra-windows.md), and
[Python and npm receipts](https://github.com/hcoona/three/pull/2312).

Publishing, uv and pnpm have synthetic coverage. Packaging checks use a
synthetic provider. Check the selected CLI separately before using an account.

## Build from source

Use PowerShell 7.4 or later and the .NET SDK pinned by the checkout's
`global.json`. Install the Visual Studio Desktop development with C++ workload
for Native AOT. Run from the repository root.

```powershell
./src/public/app/dev-credential-bridge/packaging/windows/package.ps1
```

The script publishes the native adapters for `win-x64` with their dependencies locked
and writes `artifacts/dev-credential-bridge/dev-credential-bridge-<SemVer2>-win-x64.zip`.
All four projects must agree on the version and source revision.
Use `-OutputDirectory` to choose another location. Each build needs a
destination without that archive name. Extract the zip to a new directory and
keep the files within each adapter directory together.

## Manual installation

Use Windows 11 x64. Check the ZIP name, source revision and SHA-256 against
the preparation record for your candidate. Extract the complete archive into
a fresh user-controlled directory. Keep the provider, its profiles and
operator configuration outside this directory. See `share/licenses` for
licenses and notices.

In a fresh PowerShell session, change the example to your extraction directory.
Only `bin` belongs on your normal PATH.

```powershell
$bundle = 'C:\Tools\DevCredentialBridge'
$env:PATH = "$bundle\bin;$env:PATH"
Get-Command git-credential-devcred-bridge, dev-credential-bridge
```

Check that both commands resolve inside that installation. Keep
`libexec/keyring` off the permanent PATH to preserve other keyring clients.

## Setup

Use a separately installed Windows x64 Unofficial Entra CLI and an explicit
Client Profile for the selected account and tenant. Use a CLI built from
[commit 962234899eef](https://github.com/hcoona/three/commit/962234899eef6c713ebce9ac2d62d59a575a5af1)
or a descendant that retains its confirmed-delivery fix. Verify the source
revision of an existing installation. A Protocol 1 response alone is
insufficient to establish compatibility. See the CLI's
[Windows package and version guidance](https://github.com/hcoona/three/blob/main/src/public/app/unofficial-microsoft-entra-authentication-cli/docs/designs/windows-ado-authentication.md#portable-package-and-version).

Create `%LOCALAPPDATA%\DevCredentialBridge\config.json` with the absolute CLI
and profile paths, then add your bindings. Adjust the example organization,
account, tenant and feed. Either binding list can be empty.
For a session-specific configuration, set `DEV_CREDENTIAL_BRIDGE_CONFIG`
to the absolute path of the operator's file. All adapters in the bundle can
use it. A Git helper's explicit `--config` argument takes precedence.

```json
{
    "version": 1,
    "entraExecutable": "C:\\Tools\\Entra CLI\\entra-auth-unofficial.exe",
    "bindings": [
        {
            "organization": "example-team",
            "accountEmail": "developer@example.test",
            "tenantId": "11111111-2222-3333-4444-555555555555",
            "profile": "C:\\Tools\\Entra CLI\\profiles\\developer.json"
        }
    ],
    "nugetBindings": [
        {
            "source": "https://pkgs.dev.azure.com/example-team/example-project/_packaging/dev/nuget/v3/index.json",
            "accountEmail": "developer@example.test",
            "tenantId": "11111111-2222-3333-4444-555555555555",
            "profile": "C:\\Tools\\Entra CLI\\profiles\\developer.json"
        }
    ]
}
```

### Tenant selection

Set `tenantId` in each Git, NuGet, Python or npm binding. Version 1 keeps this
field mandatory, including for native WSL callers. Choose one value per binding.

| Example value                            | Eligible Client Profile               | Result constraint                                                              |
| ---------------------------------------- | ------------------------------------- | ------------------------------------------------------------------------------ |
| `"11111111-2222-3333-4444-555555555555"` | Matching single-tenant or multitenant | Exactly that resource tenant. Existing bindings need no change.                |
| `"organizations"`                        | Multitenant, work or school access    | Organizational authority, no personal passthrough. Reject the consumer tenant. |
| `"common"`                               | Multitenant                           | Work, school or personal access as permitted by the registration and resource. |

Use lowercase aliases exactly as shown. Select an Entra CLI build that accepts
the chosen `--tenant` value. Older builds reject explicit `organizations`.
A single-tenant Profile rejects both aliases. Unsupported combinations end the
request without retrying another authority, account or Profile.

With the bundled `visual-studio-legacy-wam.json`, choose `common` to allow the
legacy personal-account route. Its internal use of the organizational endpoint
with passthrough differs from explicit `organizations`, which disables passthrough.
See the [provider mapping](https://github.com/hcoona/three/blob/main/src/public/app/unofficial-microsoft-entra-authentication-cli/docs/architecture/client-application-identity.md#provider-mapping)
for registration limits. A generic multitenant registration alone cannot
guarantee personal Azure DevOps access.

Both aliases leave the resource tenant unpinned. The Bridge still requires one
matching binding for the target and full account email. A successful CLI reply
must report that email, a concrete nonzero tenant GUID and exactly
`https://login.microsoftonline.com/<returned-tenant-guid>`. The Bridge never
derives a tenant from an organization name or email. Azure DevOps checks access
to the repository or feed. For guest access or a required directory boundary,
use the exact resource tenant GUID. In the [native WSL verification](https://github.com/hcoona/three/blob/main/src/public/app/dev-credential-bridge/docs/wsl-verification.md#named-authority-results),
the selected personal Azure Repos target succeeded with its exact GUID and
denied the `common` request. Keep the exact GUID for that target.

### Git

Use Git for Windows with the `authtype` capability (available since Git 2.46).
Sign in with the selected account through the Entra CLI before using Git.
In each intended working copy, register the helper for
the bound organization and preserve the repository path in credential requests.

```powershell
git config --local credential.https://dev.azure.com/example-team.useHttpPath true
git config --local --add credential.https://dev.azure.com/example-team.helper devcred-bridge
```

Inspect effective helper settings if an earlier helper already handles the
same credential context. Git calls helpers in order. When several accounts
are bound to one organization, select the account email with the URL username
or Git's credential `username` setting. The URL username takes precedence.
An organization name in that field cannot disambiguate accounts. See the
[Git journey](https://github.com/hcoona/three/blob/main/src/public/app/dev-credential-bridge/docs/git-entra-windows.md#local-setup).

### NuGet

In a fresh PowerShell session, remove the former managed DLL setting:
`NUGET_NETCORE_PLUGIN_PATHS` takes precedence over `NUGET_PLUGIN_PATHS`.
Use the new executable name as installed. If other plugins are required,
include their trusted paths in the semicolon-separated list instead of
reusing the old Bridge path. Set the account selector
when the source has multiple account bindings. Use the exact v3 service index
from the effective NuGet source configuration, including the literal view
name if applicable.

```powershell
$bundle = 'C:\Tools\DevCredentialBridge'
Remove-Item Env:NUGET_NETCORE_PLUGIN_PATHS -ErrorAction SilentlyContinue
$env:NUGET_PLUGIN_PATHS = Join-Path $bundle 'libexec\nuget\nuget-plugin-dev-credential-bridge.exe'
dotnet restore
```

Pass `--interactive` when a sign-in dialog is acceptable. For a source with
multiple account bindings, set `$env:DEV_CREDENTIAL_BRIDGE_NUGET_ACCOUNT` to
the selected account email before restoring.

NuGet can reuse a credential across sources on the same host within one
process. Use separate fresh restores with only the intended sources when
feeds on that host require different accounts. Include restore and audit
sources when checking the effective configuration. See the
[NuGet journey](https://github.com/hcoona/three/blob/main/src/public/app/dev-credential-bridge/docs/nuget-entra-windows.md#using-several-feeds-on-the-same-host).

### Python

Use the private `libexec/keyring` directory only for a pip or uv invocation
using the subprocess provider. The `share/python` directory contains the
import backend for Twine. Select
the backend explicitly in the Python environment that runs Twine. The
[Python journey](https://github.com/hcoona/three/blob/main/src/public/app/dev-credential-bridge/docs/python-entra-windows.md)
covers feed bindings and the appropriate client configuration.

### npm and pnpm

Use `dev-credential-bridge run` from `bin` to launch a trusted script with a
named npm binding. The
[npm and pnpm journey](https://github.com/hcoona/three/blob/main/src/public/app/dev-credential-bridge/docs/npm-entra-windows.md)
describes how the launched process and its descendants obtain credentials.

## Upgrade and rollback

Stop dependent commands. Keep the old extraction and configuration until
the replacement is verified. Extract into a new directory, repeat setup in
a fresh shell using the new root, and update the NuGet, Python and Twine
paths together. Do not register the same Git helper twice. When migrating
from the internal bundle remove the old Git and Keyring PATH entries.
Check command resolution and the selected provider before removing an old
copy. To roll back, close the new session and repeat setup with the prior
root and its compatible configuration.

## Uninstall

Close the PowerShell sessions used for discovery. In each working copy where
you added the Git helper, remove that entry.

```powershell
git config --local --fixed-value --unset-all credential.https://dev.azure.com/example-team.helper devcred-bridge
```

Restore the prior repository-local `useHttpPath` value, or unset it if setup
created the setting. Undo any account selector or helper-list edits you made
separately. Delete the extracted bundle and remove the configuration file if
you created it solely for this bundle. The Entra CLI and its profiles have
their own lifecycle.
