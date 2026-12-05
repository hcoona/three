# Windows NuGet source authentication

A developer can use the standard `dotnet restore` command with a private Azure
Artifacts feed. The Windows x64 NuGet plugin obtains an Entra access token from
the configured Unofficial Entra CLI. The local operator binds the **exact v3
service index** to an account, tenant and Client Profile. The NuGet protocol
identifies a source but has no field for the command, package or account. A
binding therefore permits the plugin to provide credentials to that source
whenever NuGet requests them. The issued token targets the Azure DevOps resource.
The plugin's feed selection limits where it supplies credentials to NuGet.
Azure Artifacts enforces the account's read or publish permissions at the service.
This journey covers local restore. The same binding applies during another
NuGet command against that feed.

The controlled restore uses Windows 11 x64 and .NET SDK 11.0.100. The plugin
uses NuGet.Protocol 8.0.0. The SDK restores a synthetic package through a
loopback feed. A test relay translates that feed's URI to the configured Azure
URI in the NuGet authentication request. The production handlers then load a
scratch configuration and call a synthetic Entra process. A separate hosted
Windows scenario covers the executable's normal user configuration path.
Live Azure Artifacts authorization and WAM sign-in require separate validation.

The SDK requests authentication for its configured package-source URI, including
when an individual resource challenges the client. At startup the plugin
advertises the NuGet authentication operation. Each authentication request
requires its own successful exact-source selection. The plugin returns a
short-lived Entra access token in NuGet's username/password response, with
username `EntraToken` and the authentication types restricted to Basic. TLS
protects the transport. The Bridge makes no token exchange and retains no
credential for another request. Microsoft's Azure Artifacts provider uses the
same representation when direct Entra tokens are enabled.
[NuGet HTTP handler](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Protocol/HttpSource/HttpSourceAuthenticationHandler.cs#L259-L281)
and [Azure Artifacts credential response](https://github.com/microsoft/artifacts-credprovider/blob/fd03bdfa0d44facee74b938ed74512f468b048b0/CredentialProvider.Microsoft/CredentialProviders/Vsts/VstsCredentialProvider.cs#L158-L182).

## Account and interaction

NuGet passes the requested source, `IsNonInteractive`, `CanShowDialog` and
`IsRetry`. The operator may also set the process environment variable
`DEV_CREDENTIAL_BRIDGE_NUGET_ACCOUNT` to the account email to select. Without
a selector, the plugin calls the provider only when the source has exactly one
binding. With a selector, the source and email must identify one binding.
Unrecognized sources, ambiguous matches and unmatched selectors yield no
credential. Git organization bindings confer no NuGet source access.
[NuGet request fields](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Protocol/Plugins/Messages/GetAuthenticationCredentialsRequest.cs).

| NuGet noninteractive | Can show a dialog | Entra CLI interaction                                  |
| -------------------- | ----------------- | ------------------------------------------------------ |
| Yes                  | Either            | Silent only                                            |
| No                   | No                | Silent only                                            |
| No                   | Yes               | Silent first, interactive login permitted if necessary |

A retry is a new request with the same authorization and UI checks. The current
Entra CLI has no caller-visible silent renewal option. On a retry this adapter
returns no credential and starts no child. NuGet decides whether to use another
provider or credentials already available to its host. Each initial
invocation names the configured account, tenant and Client Profile and requests
the Azure DevOps resource's `.default` scope. Before issuing a password the
plugin requires a complete successful Protocol 1 response and process exit zero.
It checks the WAM mechanism, permitted interaction mode, account, tenant,
authority, expiry and token format. NuGet can subsequently consult its own
providers and caches. Credentials accepted by the plugin can still be rejected
by the service. The selected CLI and Client Profile are the authority for
resource acquisition. The Bridge treats the token as opaque.
[NuGet response handling](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Credentials/SecurePluginCredentialProvider.cs#L254-L272).

## Configure a local restore

Build the Windows x64 plugin and keep its publish directory together. Use a
separately prepared Windows x64 Unofficial Entra CLI and Client Profile for
the intended tenant, client registration and WAM redirect URI. The CLI must
include the result-confirmation behavior from
[the Windows delivery fix](https://github.com/hcoona/three/pull/2301).

```powershell
$project = 'src/private/app/dev-credential-bridge/CredentialProvider.DevCredentialBridge'
dotnet publish "$project/CredentialProvider.DevCredentialBridge.csproj" -c Release -r win-x64 --self-contained -p:RestoreLockedMode=true
```

In `%LOCALAPPDATA%\DevCredentialBridge\config.json`, add the exact feed URL
shown by Azure Artifacts and the associated account. This example uses an empty
Git binding list. Existing Git bindings can coexist with `nugetBindings`.

```json
{
    "version": 1,
    "entraExecutable": "C:\\Tools\\Entra\\azureauth-unofficial.exe",
    "bindings": [],
    "nugetBindings": [
        {
            "source": "https://pkgs.dev.azure.com/example-team/sample-project/_packaging/dev/nuget/v3/index.json",
            "accountEmail": "developer@example.com",
            "tenantId": "11111111-1111-1111-1111-111111111111",
            "profile": "C:\\Tools\\Entra\\profiles\\developer.json"
        }
    ]
}
```

Use the same URL as a package source in the project's `NuGet.Config`. Both
organization-scoped and project-scoped v3 feed indexes are accepted. Preserve
the spelling of the organization, optional project and feed across both files.
The plugin requires the public HTTPS host, the standard path and a complete
service-index URI. An adjacent feed needs its own binding.

For a normal `dotnet` session, place the published plugin files under
`%USERPROFILE%\.nuget\plugins\netcore\CredentialProvider.DevCredentialBridge\`.
For a process-scoped setup with a custom publish location, select the managed
plugin DLL explicitly in PowerShell. This setting also applies to scripts
launched by that shell. Include any other required plugins in the path list
when using explicit discovery.
[NuGet plugin discovery](https://learn.microsoft.com/en-us/nuget/reference/extensibility/nuget-cross-platform-plugins#plugin-installation-and-discovery).

```powershell
$env:NUGET_NETCORE_PLUGIN_PATHS = 'C:\Tools\DevCredentialBridge\NuGet\CredentialProvider.DevCredentialBridge.dll'
$env:DEV_CREDENTIAL_BRIDGE_NUGET_ACCOUNT = 'developer@example.com'
dotnet restore
```

Use `dotnet restore --interactive` when a local sign-in dialog is acceptable.
The Entra request has the CLI's normal 120-second budget when dialogs are
permitted. Silent-only requests have a 30-second budget.

## Checking the source boundary

[NuGetEntraRequest](models/NuGetEntraRequest.tla) models one authentication
request from receipt to response. The exact feed after parsing is the target,
the process environment is a separate account-selection input, and NuGet source
authentication is the authorized operation. A received frame remains private
while its exit, metadata and selected identity are checked. A response delivered
to NuGet contains only the validated material. Cancellation or timeout clears
the pending frame. The downstream may start an interactive path within the
permission it received. The plugin can validate the classification reported on
the wire. Actual UI behavior belongs to the downstream provider.

The concrete call, pending material and result project to the shared
[provider model](models/BridgeProvider.tla) and independently to the
[public Bridge contract](models/BridgeContract.tla). The finite fixtures
represent two bound feeds and an unbound sibling on the same host and
organization, two configured accounts, an unmatched selector and both values
of each NuGet flag. A fixed model constant identifies whether the downstream
invocation supports requesting renewal. The current adapter uses the profile
with renewal disabled. The second configuration checks what would be required
from an adapter that can explicitly request it. Raw URI
parsing, repeated requests in one plugin process, provider operation,
Azure service acceptance and network transport need separate evidence.

From the repository root, use the same module with each configuration.

```sh
models=src/private/app/dev-credential-bridge/docs/models
mise run tla:tlc -- -workers 1 -config "$models/NuGetEntraRequest.cfg" "$models/NuGetEntraChecks.tla"
```

| Configuration                       | Expected observation                                                                                 |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------- |
| NuGetRenewalSupported               | Conditional model for a provider with an explicit renewal request.                                   |
| NuGetUnsupportedRetryCounterexample | Launching a child on retry without renewal capability violates the call policy.                      |
| NuGetEntraRequest                   | Both refinements and safe delivery hold with renewal unavailable.                                    |
| NuGetSourceCounterexample           | Host-wide routing can call a provider without a unique source binding.                               |
| NuGetInteractionCounterexample      | Honoring only the dialog flag can grant UI to a noninteractive request.                              |
| NuGetRetryCounterexample            | Dropping the renewal request changes a retry invocation.                                             |
| NuGetExitCounterexample             | A complete success-shaped frame can arrive with an unsuccessful process exit.                        |
| NuGetBasicCounterexample            | A valid password can mistakenly be advertised for unrestricted authentication types.                 |
| NuGetSecondAccountRetryWitness      | With renewal capability, an operator selecting the second account can receive a silent retry result. |
| NuGetInteractionWitness             | A permitted interactive path can deliver an interactive result.                                      |

The counterexample configurations replace one transition. The witness
configurations check a deliberately negated reachable behavior of the original
specification. Neither asserts that a real provider issued a particular token.
