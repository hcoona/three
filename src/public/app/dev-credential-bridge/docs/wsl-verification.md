# Native WSL Bridge verification

Use the corresponding [Delivery Wave](../../../../../docs/delivery-wave.md) and
[experiment policy](../../unofficial-microsoft-entra-authentication-cli/docs/research/experiment-safety.md).
Bind preflight and execution to the accepted protocol commit. This measures
existing-state interoperability on one workstation.

## Interop source check

On 2026-12-13 both WSL triggers in the [recheck registry](../../unofficial-microsoft-entra-authentication-cli/docs/research/rechecks.yaml)
fired. The [previous WSL review](../../unofficial-microsoft-entra-authentication-cli/docs/research/local-workflow-recheck.md#wsl-broker-ownership)
still applies. For RECHECK-003, [AzureAuth #460](https://github.com/AzureAD/microsoft-authentication-cli/issues/460)
remained open, last updated 2026-05-13. Windows delegation and its proposed
fallback are not an upstream guarantee. For RECHECK-005, [#462](https://github.com/AzureAD/microsoft-authentication-cli/pull/462)
was merged at `1129bef7`. Upstream HEAD still matched the reviewed
`00eead2e` Linux broker detection and fallback. [Microsoft guidance](https://learn.microsoft.com/en-us/entra/msal/dotnet/acquiring-tokens/desktop-mobile/linux-dotnet-sdk-wsl)
still identified revision `5311d7ae`, with a separate Linux broker, unlocked
libsecret keyring and Linux dependencies. The WAM dialog guidance specifies
WSL 2.4.13 or later. Here WSL interop launches the Windows CLI directly.
Windows owns WAM and storage. Unavailable interop or failed acquisition
ends the request without another mechanism.

## Subjects and trust boundary

- Use the designated x64 WSL 2 distribution and its Windows 11 x64 host.
  Record kernel, host, client and runtime versions. Use a clean detached
  checkout of the exact Bridge candidate commit under [#2320](https://github.com/hcoona/three/issues/2320).
  Only the four native Bridge adapters and their shared core from the WSL
  implementation PR may vary. Keep production project dependencies,
  SDK 11.0.101, package locks and shared build inputs identical to
  [41439f95](https://github.com/hcoona/three/commit/41439f95cbf574651bd2c041295abf8faefee944).
  Prepare Release binaries offline from the existing public package cache
  in locked mode. Require credential-free adapter tests. Use Git 2.53.0,
  that SDK, Python 3.14.10 with pip 26.3, uv 0.13.13, Node 26.15.0 with
  npm 11.21.3 and pnpm 12.26.0 for the applicable live checks.
- Before credentialed preflight, bind each candidate to a retained SHA-256
  manifest identifying the accepted protocol commit, full candidate commit,
  SDK, dependency locks, actual clients, provider and built application
  hashes (including managed assemblies). Record its digest and independent
  review in the implementation PR. Verify the exact files against it before
  use. A changed candidate needs a new reviewed manifest within these bounds.
  A moving branch or editable PR description cannot identify the subject.
  The manifest grants no permission, changes no limit and cannot replace a
  protocol amendment for an out-of-scope change.
- Verify the original Windows Entra CLI ZIP, revision, broker versions and
  bundled Visual Studio legacy WAM profile against the
  [Windows subject](windows-buddy-account-verification.md#subject-and-environment).
  Extract the verified ZIP into a fresh user-controlled host directory.
  Use only the existing work and personal selectors, their confirmed
  resource tenant UUIDs, public login.microsoftonline.com tenant authorities,
  native WAM (including login.live.com for the personal account), and
  Azure DevOps scope `499b84ac-1321-427f-aa17-267ca6975798/.default`.
  Keep existing signed-in accounts and broker state. Allow normal silent
  session updates. No UI, sign-in assistance, cache inspection or reset.
- Only the native WSL adapters consume Windows Protocol 1 over redirected
  interop pipes. Require silent mode, telemetry off, a complete validated
  response and successful exit. Deliver credentials only through the
  selected tool protocol, or scoped environment keys for trusted npm/pnpm
  children. Trust the local user and both operating systems. Suppress
  tracing, dumps, diagnostic logs and other authentication mechanisms.
  Never record protocol traffic, credentials or raw client output.

## Read checks

Use fresh, isolated processes outside the checkouts, with private temporary
settings, home and caches. Disable prompts and inherited sources, helpers,
auth headers, proxies with credentials, rewrites, fallback and auditing.
Check exact HTTPS destinations before use. Read only the designated origins,
feed settings, package and lock metadata and local account inputs. Never
run checkout scripts. Record sanitized invocation markers without reading
credential streams. Keep client output in memory for fixed outcome checks.

1. For each owner-designated checkout use the confirmed origin, first with
   no helper (expect denied access), then with only the native Bridge
   helper (expect successful `git ls-remote` and a helper get). Use both
   explicit bindings and check reselection in fresh processes.
2. Use only the work checkout's Azure Artifacts feeds, including their
   equivalent organization-specific addresses and trusted service-advertised
   package resources. Select one exact locked artifact per ecosystem,
   with its recorded digest. Use one source per fresh client. Exercise an
   isolated NuGet restore of a dependency-free package, pip and uv wheel
   reads without dependencies, and npm and pnpm tarball reads with scripts
   disabled. Disable unrelated lookups, shared caches and public fallback.
   Allow only required read requests to those feeds and their HTTPS package
   delivery endpoints. Check the configured and service-index origins against
   the selected Azure Artifacts feed and organization. Restrict authenticated
   requests to those approved HTTPS origins. Allow cross-origin package
   redirects only through clients that strip credentials and use anonymous
   or service-signed URLs. Stop if this cannot be established. Require
   a denied anonymous control for the same source and artifact or a sanitized
   positive adapter result marker, a matching adapter invocation,
   successful client completion and matching artifact integrity. Report
   missing inputs or inconclusive checks separately. Use only synthetic
   credentials and loopback receivers for upload or publish tests.

## Termination and evidence

Use a separate sequential local ledger for this new WSL consumer experiment.
The earlier Windows-only campaign consumed all eight Git starts and
receives no further attempts here. Record each start including negative controls, failures and
interruptions before launch. Allow up to six starts per role for Git and
six per package client under the Entra experiment policy. Bound each to
three minutes and cumulative live execution to 60 minutes. Check prior
consumption before retrying. Stop an attempt on timeout or cancellation,
close owned pipes and terminate the owned process group. Check owned
Windows CLI exit separately within 45 seconds. Never terminate WAM.
Stop all work on unexpected identity, prompt, destination, exposure,
effects, unknown capacity or uncertain process or file ownership.

Remove only owned transient files, settings, downloaded artifacts and
caches after exit. Retain normal WAM updates. Keep local and public evidence
to subject and protocol identities, sanitized environment, role, operation,
interaction, exit and integrity observations, timing, consumption, cleanup
and limitations. Exclude account, tenant, host, path, package, feed and
repository identifiers and private content. Review results independently
before claiming success. This does not qualify a release or cold sign-in.

## Named-authority verification

This follow-up checks the two named selectors implemented in
[#2448](https://github.com/hcoona/three/pull/2448). The earlier sections pin
a different subject and describe a closed campaign. For this follow-up,
apply their isolation, approved destinations, package integrity, disclosure,
cancellation and cleanup rules with the subject and limits below.
The [December 13 source recheck](../../unofficial-microsoft-entra-authentication-cli/docs/research/local-workflow-recheck.md#tenant-selectors-for-existing-windows-and-wsl-callers)
covers the same host delegation and Profile. No Linux broker or new
registration is selected.

### Named-authority subjects

- Build the four native WSL adapters in Release from the clean detached
  [implementation merge](https://github.com/hcoona/three/commit/a19cadcf2b0dff558f6e4e48c36dd79357c6f91e)
  with SDK 11.0.101 and committed locks against the existing public package
  cache. Use the previously declared client versions for each applicable
  check. A missing tool or dependency stops the affected check.
- Use the Windows Entra CLI package from
  [the reviewed Windows preparation job](https://github.com/hcoona/three/actions/runs/49057841004/job/150904048362)
  at PR head `dfcb0cedc8f79b01e2556098e42acfab13130723`, whose source tree
  equals the implementation merge. Use its matching receipt and digest,
  bundled broker and Visual Studio legacy WAM Profile. Record the producer
  revision from the receipt and verify its tree against that pin. Extract to a fresh
  local temporary directory. Record package, provider, Profile and broker
  digests and actual dependency versions. Do not use an ambient install.
- Before any credentialed preflight, retain and independently review a
  sanitized SHA-256 manifest with the accepted protocol commit, both exact
  source revisions, package provenance, SDK, lock identities, client
  versions and executable and managed application hashes. Verify the
  inputs against it before execution and record its digest with the
  results. Use the same designated WSL distribution and Windows desktop
  as the fixed-GUID campaign. Retain no broker contents.

### Named-authority checks

Use the previously designated targets, isolated processes and explicit
full-email bindings. Call only the four native adapters with Windows WAM
in silent-only mode. Use the Azure DevOps default scope. Admit Public Cloud
authority and discovery at `login.microsoftonline.com`, including the
`organizations` route for both named selectors and the legacy silent personal
transfer route for `common` under the
[accepted provider mapping](../../unofficial-microsoft-entra-authentication-cli/docs/architecture/client-application-identity.md#provider-mapping).
The transfer tenant is an internal routing value. Allow ordinary selected-account
WAM processing, including `login.live.com` for the personal account. Apply the
prior exact resource tenant restriction only to the fixed-GUID control.
Keep tokens inside the application paths. No separate raw token probe.

1. For each designated Git origin run an anonymous control followed by
   the work role's `organizations` and `common` reads or the personal
   role's `common` read. Use `git ls-remote` for the same ref of each
   origin. Require a helper invocation, the expected sanitized outcome
   and no prompt, then repeat from a fresh process if needed to resolve
   an inconclusive observation. A fixed-GUID read may diagnose an alias
   failure within the same role and scope if the owner-provided tenant
   is already available. Report it separately.
2. For each package adapter, use the work role and `organizations`
   against one previously authorized locked artifact per ecosystem.
   Apply the prior read checks, including separate pip and uv and npm
   and pnpm fresh processes. Check `common` with the same NuGet artifact
   as a second representative package read. Compare all successful
   downloads with the recorded lock integrity.
3. Use existing credential-free evidence for the consumer-tenant
   rejection under `organizations`. Do not try the personal session
   with that selector. Record the configured selector and sanitized
   outcome per case, including unavailable silent sessions. Treat internal WAM
   routing and actual resource tenant as unobserved.

### Named-authority limits and disposition

Use a new sequential local ledger for this campaign. Do not reopen or
reset either prior fixed-GUID campaign. Allow six Git starts per role,
four NuGet starts, and three for each of pip, uv, npm and pnpm, including
any controls, failed starts and retries. Allow three minutes per start
and 60 cumulative minutes. Check capacity and append the start before
invocation. Keep the prior 45-second Windows child verification and
stop conditions. A denied or interaction-required selected-account
result ends that case, except for the allowed fixed-GUID control.
Remove owned temporary data. Have the sanitized results independently
reviewed and retire the corresponding Wave entry when the result or
stop disposition is accepted. Existing-state observations do not qualify
cold sign-in, first-run consent or publication.

### Named-authority results

The [protocol revision](https://github.com/hcoona/three/commit/04a0f089e0ed6d623d419f0e53e0270e281f07f5)
covered a Windows 11 x64 build 26300 host and native x64 WSL 2.
The run recorded kernel `6.18.64.2-microsoft-standard-WSL2`. The same host
reported Windows build 26300.10251, WSL 3.1.0.0 and Ubuntu 26.04.1 at closeout.
The reviewed run manifest has SHA-256
`f64c3531ad33533bf7fd27958116ff55b91684cf3138f6928f8c4135a2272e55`.
It binds Bridge `a19cadcf`, provider `0.1.0-alpha.1075.gb39c4de116`
at producing revision `b39c4de1`, and the provider ZIP digest
`a009add89dd137a401a93c4649663dcd650cdc4021b36a3b57649015cc7f790f`.
The provider used MSAL and Broker 4.93.0, NativeInterop 0.20.7 and the
bundled Visual Studio legacy WAM Profile. Both roles used existing account
sessions, the Azure DevOps default scope, isolated application settings and
caches, and telemetry off. WAM owned Windows session state and its ordinary
updates. Every acquisition requested silent-only mode. No operator
interaction was used.

| Role and client   | Selector                  | Observed result                                                                                                                                                                              |
| ----------------- | ------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Work Git          | `organizations`, `common` | Both returned the requested HEAD record through the native helper. The anonymous control was denied.                                                                                         |
| Personal Git      | `common`                  | The helper ran. Initial Git failure was inconclusive. Git reported an access denial on retry. The anonymous control was denied.                                                              |
| Personal Git      | Exact GUID                | Same origin, account, package and Profile. The helper returned a credential and Git read HEAD.                                                                                               |
| Work pip and uv   | `organizations`           | Both completed the locked wheel read. For each client the retained positive outcome required successful keyring exit and integrity. Anonymous uv was denied. Anonymous pip was inconclusive. |
| Work NuGet        | `organizations`, `common` | Neither completed the locked read. The anonymous control and the additional `common` attempt also failed without an identified cause.                                                        |
| Work npm and pnpm | `organizations`           | Both locked reads remained inconclusive after retry. Neither completed its artifact integrity check.                                                                                         |

Treat the personal result as a limitation of the observed `common`
journey. The same-target GUID control established a working route.
The Git report and the helper invocation do not identify WAM's internal
routing, returned resource tenant, or a root cause. Keep the exact GUID
for that target. The inconclusive package checks establish neither a
Bridge regression nor live package support under the alias on those clients.

The sequential ledger recorded 21 starts and 35.58 seconds including
process checks. Starts by scope were work Git 3, personal Git 4, NuGet 4,
pip 2, uv 2, npm 3 and pnpm 3. The remaining counts were 3, 2, 0,
1, 1, 0 and 0 in that order, and are retired with the grant. No earlier
campaign's budget was reused. Each start has a Windows exit check.
The sanitized manifest and ledger were retained locally. The temporary
provider, test settings, package downloads and caches were removed.
No release or publication was exercised.

## Authority diagnostics

Follow up the [named-authority results](#named-authority-results) on the
same workstation. Distinguish a provider result from repository access,
and a package client failure from a failed credential request. The
[interop source check](#interop-source-check) was reconfirmed on 2026-12-13.
Issue #460 remained open, #462 merged at `1129bef7`, upstream HEAD was
`00eead2e` and the Microsoft guidance remained at `5311d7ae`. Windows
still owns the broker. No Linux broker or fallback is in scope.

### Diagnostic subjects and observations

Apply [named-authority subjects](#named-authority-subjects), including
the clean build, exact Windows package, client versions, and independent
manifest review before credentialed preflight. Keep the named-authority
identity, Profile, endpoint, silent-only, isolation, approved target,
integrity, disclosure, termination and cleanup rules. Limit clients to
Git, NuGet, npm and pnpm. Keep the original build for package acceptance.

For diagnosis only, also permit a local detached commit directly on the
pinned Bridge merge. Change only `EntraProtocol.ReadResult` to emit a
private fixed marker on validated success. For personal Git, compare the
already validated result tenant metadata in memory with the designated
resource GUID, retaining only match or mismatch. Keep acquisition,
validation, credential handling and delivery unchanged. Record and review
the exact delta, commit and binaries in the manifest. Never inspect token
contents, log protocol data or retain identifiers. Never ship this build.
Use only allowlisted client error categories, helper operations, positive
markers, exits, timing and integrity checks. Discard client output in
memory. Do not infer internal broker routing or server policy.

1. For personal Git, compare anonymous, `common` and exact resource GUID
   reads of the same HEAD using the same account, helper and Profile.
   Record helper get, successful acquisition marker when available, Git
   accept or erase request if present, and Git outcome separately. A
   different tenant under `common` is an expected diagnostic possibility.
   Do not try `organizations` with the personal account.
2. For work NuGet compare `organizations` and `common`, and for work npm
   and pnpm use `organizations`. Apply the [read checks](#read-checks)
   to one locked dependency-free package per ecosystem. Use the configured
   source or its exact same-feed organization equivalent with matching
   bindings. Compare anonymous and authorized cases separately for each
   source. Permit exact GUID controls. Correct isolated client invocation,
   temporary configuration and local diagnostics within those bounds as
   needed. Verify actual NuGet and npm file digests or pnpm frozen integrity
   enforcement and installed identity. Never execute package code.

### Diagnostic limits

All earlier budgets remain closed, including the 21 starts above. This
separate diagnostic allocation adds at most five personal Git starts and
ten starts each for work NuGet, npm and pnpm including controls. Use a
fresh sequential ledger. Check remaining capacity and record each start
before invocation, including failed and interrupted attempts. Limit each
to three minutes, including the separate Windows exit check within 45
seconds, and the total to 60 minutes. Keep all [stop conditions](#termination-and-evidence).
End a denied or interaction-required account case without retries, allowing
the separate GUID control. Remove owned temporary data after verified exit.
Retain sanitized evidence for independent review. Retire unused capacity
with the reviewed results or stop disposition. No release qualification.

### Diagnostic results

Under [the accepted protocol](https://github.com/hcoona/three/commit/ce86545cfa2f32540ed1fbc2b76a3e67cef68df9),
the same x64 Windows 11 desktop (26300.10251) and native WSL 2
(3.1.0.0, Ubuntu 26.04.1 LTS, kernel `6.18.64.2-microsoft-standard-WSL2`)
used the existing work and personal WAM sessions. All acquisitions used
the bundled Visual Studio legacy WAM Profile, Azure DevOps default scope,
public cloud, silent mode and telemetry off. Each client used fresh
temporary settings and caches. No interactive step or prompt was observed.
Normal selected-account WAM updates may persist.

The reviewed manifest has SHA-256
`a691bea59b80caf19f9f4a1c161384235379ff2917815ca04122247dcf609e9e`.
It binds the [original Bridge and provider](#named-authority-subjects),
the same provider ZIP digest and versions as the [prior run](#named-authority-results)
(MSAL and Broker 4.93.0, NativeInterop 0.20.7), and local diagnostic
commit `afe066edf799cb895d197c0097acd71352c4c9eb` on `a19cadcf`. The
retained patch has SHA-256
`ba8b664461d1b76ee571b50296e8a6b7cd45b692f704aa97bf9c6146f519fdf7`.
Only the diagnostic Git runs used this change. After complete success
validation the helper wrote a best-effort equality marker to a separate
private file. It compared the result tenant with the local resource GUID
without inspecting the token. Neither identifier was recorded.

**Personal Git 2.53.0.** The anonymous control could not obtain a
credential. With `common`, the diagnostic helper validated a silent result
for the selected account. The result tenant differed from the target
tenant. Git requested `get` then `erase` and reported authentication
failure. With only the tenant selector changed to the resource GUID, the
comparison matched, Git requested `get` then `store` and read HEAD. The
original helper also read HEAD with that GUID. These operations identify
the failing boundary and a working binding. The comparison does not trace
broker routing or the service's internal authorization decision.

**Work package reads.** Each configured source denied its anonymous
control with 401. All successful reads used the original Bridge and the
exact organization-specific source from the checkout, with a single
locked dependency-free package per ecosystem.

- .NET SDK 11.0.101 restored the package in locked mode with both
  `organizations` and `common`. Each process opened the plugin's Bridge
  core. The source and cache metadata matched. The first `organizations`
  restore exited zero but its integrity check was inconclusive because
  the verifier compared the entire signed archive with the lock content
  hash. On fresh restores for both selectors, the SDK's
  [PackageArchiveReader.GetContentHash](https://github.com/dotnet/dotnet/blob/d203efbcc95e6e682202de9bfe890a1bfd20a3f9/src/nuget-client/src/NuGet.Core/NuGet.Packaging/PackageArchiveReader.cs#L458-L482)
  recomputed the matching content hash from the downloaded file. The raw
  archive SHA-512 matched the archive sidecar, a separate check.
- On Node 26.15.0, the wrapper launched npm 11.21.3 through Node and
  pnpm 12.26.0 as a native executable with `organizations`. With scripts
  disabled, npm packed the exact version and the tarball matched the
  lock SHA-512. A frozen pnpm install enforced the same integrity and
  matched the installed name and version.

The original failures in [#2451](https://github.com/hcoona/three/pull/2451)
lack enough diagnostic evidence to attribute their client exits to a
specific cause. The successful reads cover these configurations on one
workstation. They do not establish cold sign-in, publication or release
readiness.

The ledger (SHA-256
`bc5c0f11dd931190e8bd1880d7dea8526349bc5aba122cbeaec98907276343d9`)
records 12 sequential starts and 37.893 seconds. Personal Git used four
starts, NuGet four, npm two and pnpm two. The remaining one, six, eight
and eight respectively retire with this grant. Previous budgets stayed
closed. All Windows exit checks passed. No interruption, remote write or
cache reset occurred. Temporary selections, downloaded packages, caches
and the Windows extraction were removed. Only sanitized evidence is retained.
