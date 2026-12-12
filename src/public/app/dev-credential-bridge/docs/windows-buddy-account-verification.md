# Windows Buddy Account Verification

This protocol covers [Bridge packaging and delivery](https://github.com/hcoona/three/issues/2349)
and the [Entra CLI provider](https://github.com/hcoona/three/issues/2346) under
[Release Plan 3](https://github.com/hcoona/three/issues/2344).
Use it only with the corresponding Delivery Wave entry and this independently
reviewed protocol accepted on `main`. Apply the
[Entra CLI experiment policy](../../unofficial-microsoft-entra-authentication-cli/docs/research/experiment-safety.md).
Bind the run to this protocol's accepted revision before starting.

## Subject and environment

- Use the original outputs from
  [Windows native preparation](https://github.com/hcoona/three/actions/runs/48925121436/job/150475791207)
  in [CI artifact 16595327837](https://github.com/hcoona/three/actions/runs/48925121436/artifacts/16595327837).
  The downloaded artifact's SHA-256 is
  `f44c906dee9f7c4bf1b32e3d6b76019cc9263d20f17503e041e329ff47a73d99`.
  Use the following two Windows x64 application ZIPs.

    | Product   | Original version                                           | SHA-256                                                            |
    | --------- | ---------------------------------------------------------- | ------------------------------------------------------------------ |
    | Entra CLI | `0.1.0-alpha.1072.g9414d0f507`                             | `ca32686530ab43fa474abc4bec19ad4b8a8543f3f0a2707521458597b01014a4` |
    | Bridge    | `1.0.0-beta.261.g6aa7ae4ac7bc73cdc2e6f972f71e882ed05b3a13` | `e715e508169930c2a3723759464345e089019a70ff7d4736a325ad64a288b36c` |

    The producing revisions are
    [Entra CLI 9414d0f5](https://github.com/hcoona/three/commit/9414d0f5) and
    [Bridge 6aa7ae4a](https://github.com/hcoona/three/commit/6aa7ae4ac7bc73cdc2e6f972f71e882ed05b3a13).
    The Entra CLI candidate uses MSAL and broker package 4.93.0 and
    NativeInterop 0.20.7. Comparison with
    [main 1fa3d476](https://github.com/hcoona/three/commit/1fa3d476da21d7fc380d3b2b35991790b05712a7)
    found no Bridge source differences and only Entra CLI validation
    documentation changes in the two product trees. Record the actual
    extracted identities and keep both originals. The Windows host uses these
    prebuilt bytes offline. No dependency staging, local build, or host C++
    tooling installation is part of this run.

- Use the designated native Windows 11 x64 desktop session with Git for
  Windows and WAM. WSL may start native PowerShell, Git and the local
  supervisor. Credential transport stays between native Windows processes.
  Neither WSL nor the supervisor reads token-bearing streams or broker state.
- Extract into new user-controlled directories and use an isolated configuration
  and temporary Git settings. The owner supplies the exact email selectors,
  the read-only work checkout, the personal clone URL, and the vacant clone
  destination as local inputs. Use the pinned Microsoft Visual Studio public
  client registration in the bundled `profiles/visual-studio-legacy-wam.json`
  for each role. The Bridge requires the actual resource tenant UUID for each
  role and checks the returned tenant and authority. Record how that UUID was
  established locally. Stop that role if the tenant cannot be established or
  the path needs a tenant-neutral request. The existing personal-account
  probe's transfer routing value does not establish the resource tenant.
  Use the Azure DevOps scope
  `499b84ac-1321-427f-aa17-267ca6975798/.default`, the public Entra
  `login.microsoftonline.com/<tenant>` authority, and the native WAM identity
  path, including Microsoft account sign-in at `login.live.com` when
  applicable. No standalone browser, custom authority, PAT or unrelated
  account or service is in scope.
  Keep the currently signed-in Windows accounts and any existing WAM state.
  A clean extraction tests first use of this bundle with existing OS state.
  A cold WAM first sign-in remains unverified if that initial state is
  unavailable under this protocol.

## Execution and evidence

1. Check the original archive digests, preparation receipts, and the version
   and revision information available from the extracted packages.
   Verify the logged-on host, Git version, exact HTTPS origins, and empty
   personal destination before any account action. Resolve the work target
   from its local checkout without changing its files or configuration.
   Abort if either target differs from the owner's local input.
2. If a role requires sign-in, prepare a separate attended native Entra CLI
   `authenticate` invocation with the same profile, exact tenant, account
   selector and scope, using `interactive-if-needed`. Wait until the owner
   is ready to operate the expected native WAM prompt. The owner alone
   chooses the account and responds to sign-in, consent or unlock prompts.
   Contain protocol stdout inside native Windows pipes, check the complete
   response and exit status, and retain only typed outcome and match booleans.
   Do not print or persist the frame, even on transport failure.
3. Use a fresh native Git process for each action. Clear inherited credential
   helpers, authorization headers, askpass and URL rewrites in the child
   configuration. Disable Git credential and HTTP tracing. Use one anonymous
   Git read per role as the negative control. Configure only the extracted
   Bridge helper and the locally provided bindings for subsequent Git
   commands. The Bridge Git helper uses silent Entra acquisition.
4. For the work role, read the designated remote from the existing checkout.
   For the personal role, create only the necessary parent directories and
   perform the requested shallow clone with no submodules to the vacant
   local destination. Leave a completed clone with the owner. Run a new
   silent Git read for each role. Record a sanitized helper `get` invocation
   marker without inspecting helper input or output. The account case passes
   only with an unambiguous binding, a denied anonymous control, and successful
   Git results through the sole candidate helper. When the host presents both
   roles, check the expected outcomes for both selections and record ambiguity.
5. Use only the scoped identity path above and HTTPS reads to the two
   owner-designated Azure Repos targets. Stop on an
   unexpected authorization path, account, destination, prompt, or external
   effect. The operation does not cover Git hooks, filters invoking external
   tooling, submodule fetches, private package restore, or Azure DevOps writes.
   Isolate Git configuration so repository-managed optional tooling cannot
   broaden the clone's network effects.

## Bounds and closeout

Allow at most one attended sign-in and four sequential Git starts per role,
including the anonymous control, and at most one successful retained shallow
clone. Count incomplete starts. Do not start a second clone unless a failed
attempt was reconciled and any partial checkout owned by the run was safely
removed. Cap each sign-in at three minutes, each read at two minutes, each
clone at five minutes, and the live portion at 25 minutes. A timeout ends
the attempt.
Terminate the owned native launcher tree, ask the attended operator to close
any owned prompt, and verify child exit before retrying. Do not terminate a
shared WAM process. Retain normal authentication updates. Remove only
verified run-owned temporary configurations, partial clones, and newly
created empty parent directories. Stop further work when cleanup ownership
or remaining allowance is uncertain.

Record each start before execution in a local sequential ledger. Retain the
protocol revision, public artifact identities, sanitized capability and state
observations, role/operation outcomes, timing, interaction and cleanup.
Keep account and tenant selectors, remote paths, private refs and source,
raw process output and all credential material out of logs and public records.
Review the sanitized evidence under the experiment policy before making claims
about either account path. Evidence applies to these exact CI originals.
The separate release issues still require qualification of the actual
publication candidates and readback of the public assets. This protocol does
not authorize release dispatch, destination publication, or an Official
support claim.
