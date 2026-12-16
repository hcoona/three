# Run npm and pnpm scripts with Entra credentials on Windows

The Windows x64 Bridge wrapper selects a named Azure Artifacts npm binding
and obtains an Entra access token. It launches one trusted command whose
process and inheriting descendants can use the credential. The package
manager uses a Bearer credential in HTTP requests. Azure Artifacts determines
whether the selected account can read or publish.

Use the existing npm or pnpm settings to select the registry. The wrapper
adds URL-scoped `:_authToken` variables to the launched process environment
for both clients. It supplies the bound feed's `/npm/` path for package file
requests and its exact `/npm/registry/` path for publishing. The package
manager reads its usual registry, proxy, TLS and user configuration settings.
Use npm 11.20.0 or pnpm 12.22.0 on Windows as tested here, or a version
that supports these path-scoped variables. The command and its inheriting
descendants can read the token, so use a trusted script, project, registry
and lockfile.
[npm configuration](https://docs.npmjs.com/cli/v11/configuring-npm/npmrc/)
and [pnpm authentication settings](https://pnpm.io/npmrc).

## Select a binding and start a script

Add an `npmBindings` array to the operator's Bridge configuration. To use
a separate configuration for this shell, set `DEV_CREDENTIAL_BRIDGE_CONFIG`
to its absolute file path. Each binding name is unique. The registry is the
full Azure Artifacts npm registry URL with its trailing slash. Use the same
host and path spelling in the binding and the project registry. Supported
hosts include `pkgs.dev.azure.com` and
`<organization>.pkgs.visualstudio.com`. The auth keys retain the selected
host, including when another address serves the same feed. Use `%20` for a space
and literal characters for unreserved characters such as `t` in `tools`.
The wrapper rejects paths that require normalization before it requests a token.

```json
{
    "version": 1,
    "entraExecutable": "C:\\Tools\\Entra CLI\\entra-auth-unofficial.exe",
    "bindings": [],
    "npmBindings": [
        {
            "name": "team-packages",
            "registry": "https://pkgs.dev.azure.com/example-team/_packaging/dev/npm/registry/",
            "accountEmail": "developer@example.test",
            "tenantId": "11111111-2222-3333-4444-555555555555",
            "profile": "C:\\Tools\\Entra CLI\\profiles\\developer.json"
        }
    ]
}
```

Run the wrapper from the script's working directory. It takes the absolute
path to the executable after `--` and passes the following arguments
individually. The PowerShell process in this example can invoke npm or pnpm
using the project's existing settings.

```powershell
$bundle = 'C:\Tools\DevCredentialBridge'
$pwsh = (Get-Command pwsh.exe -CommandType Application).Source
& "$bundle\bin\dev-credential-bridge.exe" run --binding team-packages -- $pwsh -NoProfile -File .\build.ps1
```

Use `--interactive` before `--` if the wrapper may ask the Entra CLI to sign
in. The default acquisition is silent. The child exit status is the wrapper's
exit status after a successful start.

The operator chooses the one binding for all commands in the process tree.
Settings or flags supplied by the script can override client configuration.
npm can also apply registry authentication to requests on the same host.
Use trusted HTTPS sources. For distinct identities on that host, use fresh
invocations that select only the sources intended for the same identity.
[npm registry-fetch authorization](https://github.com/npm/npm-registry-fetch/blob/main/lib/auth.js).

## Model and evidence

[NpmEntraRun](models/NpmEntraRun.tla) maps a selected route and the child's
credential environment to the Bridge contract. The environment key's
registry determines the delivered route in the refinement mapping. The
wrapper releases its pending material when it hands the credential to the
child. TLC exhausts 284 distinct states. Assigning the token to the same
feed on another authority violates the delivery refinement. The witness
configurations reach a second-account launch and a launch for the
organization-specific authority. The model treats the caller's script and
its use of the environment as external behavior.

Windows wrapper tests use a synthetic child to check the four credential
keys, argument handling, preservation of caller settings, exit propagation
and cancellation. Windows npm 11.20.0 and pnpm 12.22.0 also completed an
install and a publish through the wrapper. The trusted test child verified
the four Azure keys and translated them to equivalent loopback keys. The
registry came from ordinary user configuration, and the loopback receiver
observed the expected Bearer credential on registry requests and same-feed
tarball requests.

In a real Windows 11 x64 read, npm 11.20.0 downloaded one locked tarball from
the selected organization-specific Azure Artifacts registry through the
wrapper. The command completed silently and matched the lockfile's SHA-512
integrity value. This evidence covers the selected registry and npm read.
The pnpm and publish observations above use the synthetic receiver.
[Read-only acceptance receipt](https://github.com/hcoona/three/pull/2312)
