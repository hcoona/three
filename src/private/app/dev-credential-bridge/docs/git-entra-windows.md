# Windows Git and Entra integration

This selected journey connects Git for Windows to Azure Repos HTTPS on
`dev.azure.com` through a separately installed Unofficial Entra CLI. It uses
an explicit Windows Client Profile and a unique organization and account binding.
The helper launches the Entra CLI as a child process. The Entra CLI's
[Protocol 1 design](../../../../public/app/unofficial-microsoft-entra-authentication-cli/docs/designs/windows-ado-authentication.md#result-diagnostics-and-compatibility)
defines the authentication request and result.

Git supplies `protocol`, `host`, `path`, and an optional `username`. DCB requires
the HTTPS public service and the organization, project, `_git`, and repository
path segments. Git must retain the path through `useHttpPath`. Git requests
credentials with `get` for both fetch and push; this grants delivery for the
bound destination and Azure Repos enforces repository permissions. A username
can select a configured email. The common Azure Repos URL username equal to
the organization does not disambiguate multiple account bindings.

The helper calls the Entra CLI once, with the selected account, tenant, Profile,
and the Azure DevOps default scope. Git supplies no permission for the helper to
start login UI, so the child request is silent-only. The bridge keeps the
child's cancellation pipe open while waiting for its output and exit. The bridge
bounds that wait and applies a separate deadline to cleanup. It admits only a
complete, unexpired, silent Protocol 1 success matching the configured account
and tenant. The result must name the Bearer type and contain an opaque token
whose bytes conform to Bearer syntax and whose complete Git field fits the
protocol length limit. Protocol 1 validates the provider's request/result
association for the Azure DevOps default scope.
[RFC 6750, Bearer syntax](https://www.rfc-editor.org/rfc/rfc6750#section-2.1)

Git must advertise `authtype` before the helper will launch the provider. A
success supplies a `Bearer` credential with `ephemeral=1`, including Git's
capability declaration and record terminator. `store` and `erase` have no
credential effects. A failed request leaves the Git credential output empty.
Git configuration controls any other helper or prompt behavior.
[Git credential protocol](https://git-scm.com/docs/git-credential#_inputoutput_format) · [Azure Repos authentication](https://learn.microsoft.com/en-us/azure/devops/repos/git/auth-overview)

## Local setup

Publish the Windows x64 helper from the repository with the locked .NET SDK.
Use a separately configured Entra CLI build containing the confirmed-delivery
fix merged in [#2301](https://github.com/hcoona/three/commit/962234899eef6c713ebce9ac2d62d59a575a5af1).
For a known compatible build, select an executable built from that commit or a
descendant that retains the fix. Verify the source revision of an existing
installation before using it. The [Windows package build instructions](../../../../public/app/unofficial-microsoft-entra-authentication-cli/docs/designs/windows-ado-authentication.md#portable-package-and-version)
describe local build prerequisites and version checks. Protocol 1 alone does not
identify a compatible build. An older CLI can emit a complete success frame and
exit 0 after its delivery cutoff, which the helper cannot distinguish from a
timely result.
Keep the CLI and Client Profile in their own location.

```powershell
$project = 'src/private/app/dev-credential-bridge/DevCredentialBridge/DevCredentialBridge.csproj'
dotnet publish $project -c Release -r win-x64 --self-contained -p:RestoreLockedMode=true
```

Put the publish directory containing `git-credential-devcred-bridge.exe` on your PATH.
Create `%LOCALAPPDATA%\DevCredentialBridge\config.json` with your own installation
paths, organization, account email, and exact resource tenant ID. A separate
file can be selected with `--config <absolute-path>` when configuring the helper.

```json
{
    "version": 1,
    "entraExecutable": "C:\\Tools\\Entra CLI\\azureauth-unofficial.exe",
    "bindings": [
        {
            "organization": "example-team",
            "accountEmail": "developer@example.test",
            "tenantId": "11111111-2222-3333-4444-555555555555",
            "profile": "C:\\Tools\\Entra CLI\\profiles\\selected.json"
        }
    ]
}
```

In a Git working copy, set `useHttpPath` and register the helper for your
organization. The optional empty helper entry clears earlier helpers for that
credential context when DCB should be the sole helper.

```gitconfig
[credential "https://dev.azure.com/example-team"]
    useHttpPath = true
    helper =
    helper = devcred-bridge
```

When multiple configured accounts can access the organization, select the
account email with Git's credential `username`. This is a default only when the
URL has no username. If the remote URL contains the organization as its
username, remove it or replace it with the intended account. Otherwise it takes
precedence and does not disambiguate the binding. For example, a username-free
URL is `https://dev.azure.com/example-team/example-project/_git/example-repo`.
In the relevant working copy, you can update the existing remote and set the
repository-local default. Substitute your own remote name, URL and email.

```powershell
git remote set-url origin 'https://dev.azure.com/example-team/example-project/_git/example-repo'
git config --local 'credential.https://dev.azure.com/example-team.username' 'developer@example.test'
```

The first command changes that remote's fetch URL and its push URL when no
separate push URL is configured. Check any separate push URL and other remotes
individually. See [Git remote](https://git-scm.com/docs/git-remote) and
[credential username](https://git-scm.com/docs/gitcredentials#Documentation/gitcredentials.txt-username).
Sign in through the Entra CLI before Git retrieves the credential. A
Git build supporting `authtype` is required, as documented in
[Git 2.46](https://git-scm.com/docs/git-credential/2.46.0#_inputoutput_format).

## Model and evidence

[GitEntraRequest](models/GitEntraRequest.tla) maps the parsed Git input and
child arguments to the [provider handoff](models/BridgeProvider.tla). It also
checks the [public bridge contract](models/BridgeContract.tla) directly. The
helper retains the normalized destination while the child receives the
configured account, tenant and Client Profile. The model fixes the Azure
DevOps default scope and silent-only strategy. An organization username acts
like an absent selector, so a shared organization still needs an account email.

The pending child response projects to the provider's pending material. Exit
status, account and tenant vary independently of the parsed response class.
The child protocol does not echo the Client Profile. The projection derives it
from the invocation. After validation the model projects a successful Git
reply to a delivered credential for that route. Byte-level framing, metadata,
Bearer syntax and expiry are represented by parser classifications.

[GitEntraChecks](models/GitEntraChecks.tla) holds the TLC checks and mutation
actions. The normal configuration checks both refinement properties, complete silent
success, safe Bearer fields, capability negotiation and ephemeral delivery.
Four mutations violate those obligations. The ordinary model also produces a
[reachable second-account delivery](models/GitSecondAccountWitness.cfg)
with its own tenant and Client Profile on a shared organization.

```sh
model=src/private/app/dev-credential-bridge/docs/models
mise run tla:tlc -- -workers 1 -config "$model/GitEntraRequest.cfg" "$model/GitEntraChecks.tla"
```

Keep `GitEntraChecks.tla` as the module and substitute each configuration
below for `GitEntraRequest.cfg`. TLC exits 0 on the normal model. An expected
violation exits 12 for an invariant or 13 for an action property.

| Configuration                          | Expected result                                                                                       |
| -------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| GitEntraRequest.cfg                    | Both refinements and the Git delivery checks hold.                                                    |
| GitWithoutCapabilityCounterexample.cfg | A call without the Git capability violates `CapabilityBeforeCall`.                                    |
| GitWrongExitCounterexample.cfg         | Delivering after an unconfirmed exit violates `CompleteSuccessBeforeReply`.                           |
| GitUnsafeBearerCounterexample.cfg      | Delivering an unsuitable token violates `BearerFieldIsSafe`.                                          |
| GitNonEphemeralCounterexample.cfg      | Returning a persistable credential violates `EphemeralOnly`.                                          |
| GitSecondAccountWitness.cfg            | The unmodified model reaches delivery to the second account, falsifying `SecondAccountNeverReceives`. |

These checks cover finite modeled safety. Credential-free contract scenarios
exercise helper behavior and process parsing. A Windows smoke check uses an
isolated Git for Windows configuration and a synthetic Protocol 1 executable.
An isolated Windows 11 x64 clone with Git for Windows 2.56.1 used the Bridge as
its sole helper and the existing Windows work session. The checkout was
verified shallow at the expected origin. The client observed an authorization
header and HTTP 401 followed by 200 in the clone. This evidence applies to the
selected host, account and repository.
[Read-only acceptance receipt](https://github.com/hcoona/three/pull/2309)
