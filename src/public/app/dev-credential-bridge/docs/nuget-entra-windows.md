# Windows NuGet source authentication

The Windows x64 NuGet plugin supplies an Entra access token for a bound Azure
Artifacts v3 source. Windows SDK loopback tests exercised `dotnet restore`
and `dotnet nuget push` with synthetic credentials.

A native Windows .NET SDK 10.0.404 restore passed for the selected private
feed and locked package. The session was unlocked at the observations before
and after the restore. The Bridge returned success for a noninteractive
credential request. The receipt confirmed restore exit zero, the expected
package, the matching source and lockfile content hash, and temporary-data
cleanup. The outer PowerShell wrapper exited 1 after the receipt was written
because the wrapper read an unset exit code. A separate offline Windows
fixture verified the exit-code fix.
[Observed restore protocol](https://github.com/hcoona/three/pull/2318).

Two earlier isolated restores exited 1. The first retained the exit code and
cleanup observations. The second captured `NU1301` and HTTP 401 without
resolving the credential acquisition or delivery stage. The successful
run establishes acceptance for the observed Windows account, SDK and feed.
The receipts leave the cause of the earlier failures unresolved.
[Earlier restore evidence](https://github.com/hcoona/three/pull/2317).

The operator binds the **exact v3 service index** to an account, tenant and
Client Profile. Azure Artifacts sources can use `pkgs.dev.azure.com` or
`<organization>.pkgs.visualstudio.com`. The hostname is part of the binding
even when the same feed has both addresses. Copy the source URL used by NuGet
into the binding. [Azure Artifacts source examples](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/nuget-authenticate-v1#restore-and-push-nuget-packages-within-your-organization)

In the tested SDK, restore and push used the same
source-authentication request. A binding lets the plugin provide credentials
whenever NuGet requests them for that source.
The plugin checks the source when NuGet calls it. NuGet can subsequently reuse
the returned credential for other feeds on the same host.
Azure Artifacts enforces the account's read or publish permissions at the service.

## Using several feeds on the same host

NuGet 8 caches a successful credential by scheme and server. A challenge from
another feed on `https://pkgs.dev.azure.com` can use that credential before
the plugin sees the second feed. This also applies across organizations on
that host. Azure Artifacts may accept the first account or reject it. Binding
the second feed, omitting its binding, or selecting an account in the
environment cannot control an HTTP request that bypasses the plugin.
[NuGet credential cache](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Credentials/CredentialService.cs#L160-L188)
and [HTTP authentication](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Protocol/HttpSource/HttpSourceAuthenticationHandler.cs#L215-L228).

For example, `example-team/_packaging/tools` and
`example-team/_packaging/libraries` are two distinct feeds on that host.
If both exact source bindings select Alice with the same tenant and Client
Profile, a credential issued for Alice matches both bindings. The feeds can
participate in the same restore. If `libraries` selects Bob, NuGet can still
present Alice's credential there. The same applies if `libraries` has no
binding. When these feeds need different credentials, use separate fresh
restore processes, each configured with only the feeds intended for its
identity. A project that must consult both accounts in one restore cannot
rely on a native plugin to enforce that separation.

This condition applies to the sources NuGet actually contacts. Check the
project's restore and audit settings and trust each feed's service index.
NuGet sends the plugin one URI at a time. The operator controls the full set.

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

A separate in-memory check on Linux used NuGet 8.0.0's `CredentialService`
and two explicitly bound feeds selecting the same account, tenant and Client
Profile. Both requests returned the expected synthetic Basic credential. The
Bridge loaded its configuration and invoked its synthetic provider once. NuGet
served the second request from its cache. This check exercised credential
selection without restoring a package.

One Windows SDK restore exercised the same case with two private loopback
feeds. Package source mapping assigned `Sample.Alpha` to `feed-a` and
`Sample.Beta` to `feed-b`. The client downloaded both packages from their
respective feed paths on the same host. The relay observed one plugin request,
for `feed-a`, and the synthetic Entra process ran once. Both exact bindings
selected the same identity. NuGet served `feed-b` with the cached credential.

The SDK requests authentication for its configured package-source URI, including
when an individual resource challenges the client. At startup the plugin
advertises the NuGet authentication operation. Each authentication request
requires its own successful exact-source selection. The plugin returns a
short-lived Entra access token in NuGet's username/password response, with
username `EntraToken` and the authentication types restricted to Basic. TLS
protects the transport. The Bridge makes no token exchange and retains no
credential for another request. Microsoft's Azure Artifacts Credential Provider
2.0.6 uses the same representation in its direct Entra token mode. Its default
mode exchanges the Entra token for an Azure DevOps session token. NuGet makes
the same host-cache decision with either plugin. The credential's scope and
lifetime depend on which token is issued.
[NuGet HTTP handler](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Protocol/HttpSource/HttpSourceAuthenticationHandler.cs#L259-L281)
and [Azure Artifacts credential response](https://github.com/microsoft/artifacts-credprovider/blob/a5592441404d2749076cebcbc101e34760f11049/CredentialProvider.Microsoft/CredentialProviders/Vsts/VstsCredentialProvider.cs#L158-L182).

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

A retry is a new NuGet request. The plugin checks the exact feed binding and
interaction flags again. An eligible request makes one ordinary Entra CLI call
for the configured account, tenant, Client Profile and Azure DevOps
`.default` scope. WAM manages token reuse and renewal and can return the same
token. NuGet controls further attempts if the service still rejects it.
Microsoft's direct Entra mode also performs ordinary MSAL acquisition on
retry. Its default session-token mode removes the cached session token and
attempts another exchange.
[Microsoft's retry handling](https://github.com/microsoft/artifacts-credprovider/blob/a5592441404d2749076cebcbc101e34760f11049/CredentialProvider.Microsoft/RequestHandlers/GetAuthenticationCredentialsRequestHandler.cs#L126-L161)
and [MSAL silent acquisition](https://github.com/microsoft/artifacts-credprovider/blob/a5592441404d2749076cebcbc101e34760f11049/src/Authentication/MsalSilentTokenProvider.cs#L60-L70).

In the Windows SDK 11.0.100 loopback fixture, the feed rejected the first
synthetic credential and accepted the second. NuGet sent one initial request
and one retry. The Bridge made two silent acquisitions for the same binding
and the package restored. In a separate run the feed rejected every credential.
NuGet ended the restore with NU1301 after one initial request and three
retries.

A replay on Windows SDK 10.0.404 used the same portable Bridge plugin as the
private follow-up. A loopback relay translated the synthetic request URI to
a synthetic legacy Azure Artifacts binding. With a synthetic Entra process,
NuGet sent the expected Basic credential and restored the fixture package.
When the loopback feed rejected every credential, NuGet reported `NU1301`
and HTTP 401 after one initial plugin request and three retries. The
receiver observed the expected Basic header. A direct plugin run against an
unbound loopback source produced the same error and status without invoking
the synthetic Entra process. These outcomes leave both a declined credential
request and rejection after credential delivery consistent with the private
receipt.

Before issuing a password the plugin requires a complete successful Protocol 1
response and process exit zero.
It checks the WAM mechanism, permitted interaction mode, account, tenant,
authority, expiry and token format. NuGet can subsequently consult its own
providers and caches. Credentials accepted by the plugin can still be rejected
by the service. The selected CLI and Client Profile are the authority for
resource acquisition. The Bridge treats the token as opaque.
[NuGet response handling](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Credentials/SecurePluginCredentialProvider.cs#L254-L272).

## Configure a local restore

Build with the .NET 11 SDK and the Visual Studio C++ desktop workload.
Keep the native plugin's `nuget-plugin-` prefix for direct discovery. Use a
separately prepared Windows x64 Unofficial Entra CLI and Client Profile for
the intended tenant, client registration and WAM redirect URI. The CLI must
include the result-confirmation behavior from
[the Windows delivery fix](https://github.com/hcoona/three/pull/2301).

```powershell
$project = 'src/public/app/dev-credential-bridge/CredentialProvider.DevCredentialBridge'
$out = Join-Path $env:LOCALAPPDATA 'DevCredentialBridge\libexec\nuget'
dotnet publish "$project/CredentialProvider.DevCredentialBridge.csproj" -c Release -r win-x64 `
    --self-contained -p:RestoreLockedMode=true -o $out
if ($LASTEXITCODE) { throw 'Publish failed' }
$plugin = Join-Path $out 'nuget-plugin-dev-credential-bridge.exe'
Move-Item -LiteralPath "$out\CredentialProvider.DevCredentialBridge.exe" -Destination $plugin -Force -ErrorAction Stop
```

In `%LOCALAPPDATA%\DevCredentialBridge\config.json`, add the exact feed URL
shown by Azure Artifacts and the associated account. This example uses an empty
Git binding list. Existing Git bindings can coexist with `nugetBindings`.

```json
{
    "version": 1,
    "entraExecutable": "C:\\Tools\\Entra\\entra-auth-unofficial.exe",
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
for account selection. Include each active view when checking which identities
can share a restore process.
[Microsoft's NuGet source examples](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/nuget-authenticate-v1?view=azure-pipelines#nugetconfig).

For a local restore, select the published executable in a fresh
PowerShell session. Include any other required plugins when using explicit
discovery. The environment applies to scripts launched by that shell. Global
plugin discovery also makes it available to unrelated projects in future runs.
[NuGet plugin discovery](https://learn.microsoft.com/en-us/nuget/reference/extensibility/nuget-cross-platform-plugins#plugin-installation-and-discovery).

```powershell
# The old DLL setting takes precedence; remove it in this shell.
Remove-Item Env:NUGET_NETCORE_PLUGIN_PATHS -ErrorAction SilentlyContinue
$plugin = Join-Path $env:LOCALAPPDATA 'DevCredentialBridge\libexec\nuget\nuget-plugin-dev-credential-bridge.exe'
$env:NUGET_PLUGIN_PATHS = (Resolve-Path -LiteralPath $plugin -ErrorAction Stop).Path
$env:DEV_CREDENTIAL_BRIDGE_NUGET_ACCOUNT = 'developer@example.com'
$feed = 'https://pkgs.dev.azure.com/example-team/sample-project/_packaging/dev/nuget/v3/index.json'
dotnet restore --source $feed
```

Use plain `dotnet restore` when the project's effective configuration already
selects the intended sources. The example's `--source` selects a single package
source. Include any additional restore or audit sources supplied by the project
when checking the same-host account bindings.

Use `dotnet restore --interactive` when a local sign-in dialog is acceptable.
The Entra request has the CLI's normal 120-second budget when dialogs are
permitted. Silent-only requests have a 30-second budget.

## Validate local publish to a feed in the same organization

Microsoft's same-organization workflow uses the exact v3 service index and
requires a placeholder such as `AZ` for `--api-key`. A Feed Reader can
restore packages. The account used for upload needs Feed Publisher
(Contributor) or Feed Owner permissions on the target feed.
[Microsoft's dotnet publish instructions](https://learn.microsoft.com/en-us/azure/devops/artifacts/nuget/dotnet-exe?view=azure-devops#publish-packages-to-a-feed-in-the-same-organization)
and [feed roles](https://learn.microsoft.com/en-us/azure/devops/artifacts/feeds/feed-permissions?view=azure-devops#feed-roles-and-permissions).

Use this command for the loopback fixture or a designated publishing test feed
when validating Bridge service compatibility.

```powershell
dotnet nuget push .\bin\Sample.Package.1.0.0.nupkg --source $feed --api-key AZ
```

Append `--interactive` when a local sign-in dialog is acceptable. The tested
SDK read the v3 service index and uploaded the package to its advertised
`PackagePublish` resource. The authentication request identified the v3
index. The Bridge applied the same account and interaction rules as for a
restore.
[NuGet v3 resource selection](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Protocol/Providers/PackageUpdateResourceV3Provider.cs#L21-L43)
and [credential source URI](https://github.com/NuGet/NuGet.Client/blob/7719b2079546f52df28ecb639ce114ca8ca82440/src/NuGet.Core/NuGet.Protocol/HttpSource/HttpSourceAuthenticationHandler.cs#L259-L281).

The Windows x64 SDK 11.0.100 loopback fixture exercised three fresh push
processes. The relay observed one initial plugin request per process for the
configured v3 index, with `CanShowDialog=true`. The SDK sent
`IsNonInteractive=true` by default and `false` with `--interactive`. The
production handlers called the synthetic Entra process with the corresponding
`non-interactive-only` or `interactive-if-needed` mode. The synthetic Entra
process reported a silent result in both modes. The fixture accepted the
publisher's Basic-authenticated PUT in both modes after verifying the
placeholder API-key header and the exact package bytes. Both commands exited
zero. The reader's credential retrieved the service index, and the fixture
returned HTTP 403 for its authenticated PUT. That command exited one.
Live Azure Artifacts publication and WAM interaction require separate validation.

## Checking the source boundary

[NuGetEntraRequest](models/NuGetEntraRequest.tla) models one authentication
request from receipt to response. The exact feed after parsing is the target,
the process environment is a separate account-selection input, and NuGet source
authentication is the authorized operation. Restore and same-organization push
project to this same request. The command, the publish resource and the account's
feed role are outside the plugin protocol. A received frame remains private
while its exit, metadata and selected identity are checked. A response delivered
to NuGet contains only the validated material. Cancellation or timeout clears
the pending frame. The downstream may start an interactive path within the
permission it received. The plugin can validate the classification reported on
the wire. Actual UI behavior belongs to the downstream provider.

The concrete call, pending material and result project to the shared
[provider model](models/BridgeProvider.tla) and independently to the
[public Bridge contract](models/BridgeContract.tla). The finite fixtures
represent two bound feeds and an unbound sibling on the same host, with a
second address for one feed on the organization-specific host. They include
two configured accounts, an unmatched selector and both values of each
NuGet flag. The normal model exhausts 6,212 distinct states and checks that a
uniquely bound initial request or retry can start an acquisition. A local
failure or cancellation can still end the request before the provider starts.
URI parsing, repeated requests in one plugin process, provider operation,
Azure service acceptance and network transport need separate evidence.

From the repository root, use the same module with each configuration.

```sh
models=src/public/app/dev-credential-bridge/docs/models
mise run tla:tlc -- -workers 1 -config "$models/NuGetEntraRequest.cfg" "$models/NuGetEntraChecks.tla"
```

| Configuration                  | Expected observation                                                                                 |
| ------------------------------ | ---------------------------------------------------------------------------------------------------- |
| NuGetEntraRequest              | Both refinements and safe delivery hold. A uniquely bound initial request or retry can start a call. |
| NuGetSourceCounterexample      | Host-wide routing can call a provider without a unique source binding.                               |
| NuGetAuthorityCounterexample   | Erasing the authority can select a binding for the same feed's other address.                        |
| NuGetInteractionCounterexample | Honoring only the dialog flag can grant UI to a noninteractive request.                              |
| NuGetExitCounterexample        | A complete success-shaped frame can arrive with an unsuccessful process exit.                        |
| NuGetBasicCounterexample       | A valid password can mistakenly be advertised for unrestricted authentication types.                 |
| NuGetSecondAccountRetryWitness | An operator selecting the second account can receive a silent retry result.                          |
| NuGetInteractionWitness        | A permitted interactive path can deliver an interactive result.                                      |

Each of the five counterexample configurations uses `With` to allow one faulty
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
models=src/public/app/dev-credential-bridge/docs/models
mise run tla:tlc -- -workers 1 -config "$models/NuGetHostSession.cfg" "$models/NuGetHostSession.tla"
```

| Configuration              | Expected result for `AuthorizedUse`                            |
| -------------------------- | -------------------------------------------------------------- |
| NuGetHostSession           | Holds for one source or two feeds bound to the same identity.  |
| NuGetHostDifferentAccounts | Fails when two active feeds bind different identities.         |
| NuGetHostUnboundSibling    | Fails when a bound feed and an unbound sibling share the host. |

The two failures use the same state transitions as the passing configuration.
Only the set of effective sources changes. This is a condition on the restore
process and its trusted configuration. It is invisible to the plugin.
