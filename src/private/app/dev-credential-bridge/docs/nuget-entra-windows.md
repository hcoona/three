# Windows NuGet source authentication

A developer can use the standard `dotnet restore` command with a private Azure
Artifacts feed. The Windows x64 NuGet plugin obtains an Entra access token from
the configured Unofficial Entra CLI. The local operator binds the **exact v3
service index** to an account, tenant and Client Profile. The NuGet protocol
identifies a source but has no field for the command, package or account. A
binding therefore permits the plugin to provide credentials to that source
whenever NuGet requests them. The issued token targets the Azure DevOps resource.
The plugin checks the source when NuGet calls it. NuGet can subsequently reuse
the returned credential for other feeds on the same host.
Azure Artifacts enforces the account's read or publish permissions at the service.
This journey covers local restore. The same binding applies during another
NuGet command against that feed.

## One feed per restore process

NuGet 8 caches a successful credential by scheme and server. A challenge from
another feed on `https://pkgs.dev.azure.com` can use that credential before
the plugin sees the second feed. This also applies across organizations on
that host. Azure Artifacts may accept the first account or reject it. Binding
the second feed, omitting its binding, or selecting an account in the
environment cannot control an HTTP request that bypasses the plugin.
[NuGet credential cache](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Credentials/CredentialService.cs#L160-L188)
and [HTTP authentication](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Protocol/HttpSource/HttpSourceAuthenticationHandler.cs#L215-L228).

For per-feed authorization with the native client, use a fresh restore process
whose effective sources include only the intended feed on this authority.
The operator must trust the project's restore settings and the selected feed's
service index. Run other Azure feeds in separate processes. Projects that
require two such feeds in one restore fall outside this operating condition.
The plugin protocol has no field for the full effective source set and cannot
check that condition for the operator.

The controlled restore uses Windows 11 x64 and .NET SDK 11.0.100. The plugin
uses NuGet.Protocol 8.0.0. The SDK restores a synthetic package through a
loopback feed. A test relay translates that feed's URI to the configured Azure
URI in the NuGet authentication request. The production handlers then load a
scratch configuration and call a synthetic Entra process. A separate hosted
Windows scenario covers the executable's normal user configuration path.
Live Azure Artifacts authorization and WAM sign-in require separate validation.

Two fresh, noninteractive Windows restores used the same pair of bindings and
no account override. Each enabled one of the two same-host feeds and restored
the synthetic package. The first child received Alice's account, tenant and
profile. The second received Bob's. The fixture returned the same synthetic
token both times, so the observed child arguments establish account selection.
Another isolated restore used a `feed-a@Release` source. The native client
preserved the literal view name on its index and package requests, and the
synthetic package restored with the matching view binding.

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
credential. A request-specific decline uses `NotFound`, which lets NuGet
consult the plugin for a later request. In noninteractive mode NuGet can
log its own suggestion to enable interaction for that response. Git
organization bindings confer no NuGet source access.
[NuGet request fields](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Protocol/Plugins/Messages/GetAuthenticationCredentialsRequest.cs),
[response codes](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Credentials/SecurePluginCredentialProvider.cs#L254-L272)
and [host cache insertion](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Credentials/CredentialService.cs#L106-L128).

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

A feed view has its own source URL, for example
`https://pkgs.dev.azure.com/example-team/_packaging/dev@Release/nuget/v3/index.json`.
Use the literal `@` between the feed and view names. Bind the complete view URL
in both configurations. The base feed and each named view are distinct sources
for account selection and for the one-source-per-process condition above.
[Microsoft's NuGet source examples](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/nuget-authenticate-v1?view=azure-pipelines#nugetconfig).

For a local restore, select the published managed plugin DLL in a fresh
PowerShell session. Include any other required plugins when using explicit
discovery. The environment applies to scripts launched by that shell. Global
plugin discovery also makes it available to unrelated projects in future runs.
[NuGet plugin discovery](https://learn.microsoft.com/en-us/nuget/reference/extensibility/nuget-cross-platform-plugins#plugin-installation-and-discovery).

```powershell
$env:NUGET_NETCORE_PLUGIN_PATHS = 'C:\Tools\DevCredentialBridge\NuGet\CredentialProvider.DevCredentialBridge.dll'
$env:DEV_CREDENTIAL_BRIDGE_NUGET_ACCOUNT = 'developer@example.com'
$feed = 'https://pkgs.dev.azure.com/example-team/sample-project/_packaging/dev/nuget/v3/index.json'
dotnet restore --source $feed
```

Plain `dotnet restore` works when the project's effective configuration already
selects the intended feed alone on this host. The example's `--source` sets the
package source for the trusted fixture. Review any additional restore or audit
sources supplied by your project when applying the same condition.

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

Each of the six counterexample configurations uses `With` to allow one faulty
alternative alongside `Next`. The two witness configurations keep `Spec` and
ask TLC to check that each chosen behavior is unreachable. TLC finds a permitted
second-account retry in one case and a permitted interactive result in the other.
The three host-session configurations below vary only `SourceSets`.

### What NuGet can use after the plugin returns

[NuGetHostSession](models/NuGetHostSession.tla) composes the successful plugin
reply with the native client's in-process credential cache. It projects a reply
to its selected identity. A fresh lookup can obtain that identity only for an
authorized source. A cache hit can use it for any active source on the same
scheme and server. The model tracks only material returned by this plugin and
starts with an empty host cache. It abstracts away unrelated providers, token
expiry, HTTP failures and the internal resources of the trusted service index.

Run these configurations against the host module with the same TLC command.

```sh
models=src/private/app/dev-credential-bridge/docs/models
mise run tla:tlc -- -workers 1 -config "$models/NuGetHostSession.cfg" "$models/NuGetHostSession.tla"
```

| Configuration              | Expected result for `AuthorizedUse`                            |
| -------------------------- | -------------------------------------------------------------- |
| NuGetHostSession           | Holds when a process uses one source on this host.             |
| NuGetHostDifferentAccounts | Fails when two active feeds bind different identities.         |
| NuGetHostUnboundSibling    | Fails when a bound feed and an unbound sibling share the host. |

The two failures use the same state transitions as the passing configuration.
Only the set of effective sources changes. This is a condition on the restore
process and its trusted configuration. It is invisible to the plugin.
