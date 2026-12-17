# Entra CLI 1.0.0 Qualification Protocol

This protocol supports the Windows 11 x64 first-release decision in
[Issue #2523](https://github.com/hcoona/three/issues/2523). It does not approve
support, amend the [Profile gate](../product/compatibility-and-migration.md#externally-owned-client-profile-gate),
authorize a workflow dispatch, or substitute for the
[release gates](strategy.md#release-gates). Follow the accepted
[Delivery Wave](../../../../../../docs/delivery-wave.md#release-entra-cli-100-on-github-and-winget)
and [experiment safety policy](../research/experiment-safety.md). Stop if either
no longer admits a planned effect.

The [1.0.0 release disposition](first-release-disposition.md) records the
later decision not to repeat host qualification for the README-corrected
replacement. The executed protocol and its reported observations still apply
only to the original archive. WinGet checks remain required and must be bound
to the replacement and its public download before execution. The original
attempt ledger must not be reset.

## Bind the candidate before execution

Use the first-release Windows x64 portable Native AOT ZIP produced by the
repository's governed preparation for `entra-auth-unofficial` 1.0.0 from an
exact reviewed commit on `main`. Do not admit a non-public version, locally
repacked archive, dependency change outside the reviewed candidate, or mutable
latest URL. Before execution record the full commit, accepted protocol revision,
preparation run and artifact IDs, both ZIP sizes and SHA-256 digests, SDK and
locked MSAL/Broker/NativeInterop versions, and the WinGet client version when
applicable. Verify the local application ZIP and its bundled files against that
record. The bundled `visual-studio-legacy-wam.json` must have SHA-256
`b7b26fb3bcedeca62087dc3818e858dd9184ca37dbc9eb0abcbd310a839a2c75`.
Record a digest of the sanitized run manifest and use it in each result.

For a candidate requiring host qualification, qualify the preparation artifact
retained by the intended Official run while its write job awaits owner approval.
Record that run and attempt in the manifest and compare its waiting prepared
inputs to the qualified inputs before approval. For replacement run
`50127191025`, attempt 1 only, the applicable approval baseline is instead the
revision, preparation artifact, and application ZIP digest in the accepted
[exact replacement disposition](first-release-disposition.md#exact-replacement-subject).
Before owner approval, compare the waiting run and its retained preparation to
that baseline, without repeating host qualification. Do not use the canceled
run's archive or host evidence as the replacement's baseline.

If the selected commit, run, attempt, or application ZIP bytes do not match the
applicable baseline, stop. A different eligible candidate needs a new binding;
prior host evidence does not transfer and prior consumption does not reset.
WinGet use of the public GitHub asset is subject to the digest rules below.
This protocol does not authorize replacing a published asset.

## Host and effect bounds

- **Broker host:** one owner-designated Windows 11 x64 host, native invocation
  in its active, connected user session, an existing selected personal Microsoft
  account with Azure DevOps access, and a different existing corporate OS-default
  account. The operator identifies and verifies these roles locally. Record only
  the role relation and known or unknown starting state. Do not create an account,
  alter consent, reset WAM state, or acquire as the corporate default. If these
  roles are not available, stop rather than choosing a substitute.
- **Package consumer:** use the same designated Windows host for fresh
  extraction and per-user WinGet installation. Use a non-elevated user and a
  preconfigured WinGet client. Stop on managed restrictions. The only allowed
  configuration change is the [attended local manifest window](#attended-local-manifest-window)
  for this package. Do not claim clean-machine deployment, first-use account
  behavior, WSL, or ARM64 from this run.
- **Network:** explicit bundled Profile, `--tenant common` as the caller's
  selector, and Azure DevOps scope `499b84ac-1321-427f-aa17-267ca6975798/.default`.
  This Profile uses the public `https://login.microsoftonline.com/organizations`
  initial authority with MSA passthrough and the public transfer tenant
  `f8cdef31-a31e-4b4a-93e4-5f571e91255a` for resolved personal silent acquisition;
  see the [documented broker route](../designs/windows-ado-authentication.md#resolution-acquisition-and-failure-classification).
  Allow only the Microsoft public-cloud authority and WAM-owned Microsoft sign-in
  services for this request, plus ordinary WAM session/cache updates. Do not call
  Azure DevOps APIs, create a PAT, invoke a browser fallback, or approve new
  consent. WinGet may retrieve the bound community manifest and GitHub asset
  through the normal source. No private package feed.
- **Retention:** use a new local scratch root and WinGet-owned paths for this
  package only. Keep the real selectors in an operator-controlled local input,
  never in a commit, agent trace, transcript, or shared CI. Do not touch upstream
  AzureAuth, a prior installation, or shared WAM state except for the ordinary
  selected-account updates above. Keep those updates; do not sign out or clear
  caches as cleanup.

## Sequential execution

Use one operator and a local attempt ledger. Before each attempt, record its
start against the bound manifest, including starts that later fail or abort.
Across this protocol allow at most **two attended interactive-capable requests**,
**four silent-only requests**, **two fresh extraction checks**, and **two WinGet
install/uninstall cycles** (one local manifest and one public community source).
Do not run concurrently, retry after an unexpected effect, or start if remaining
capacity cannot be established. Revising a manifest or switching hosts does not
reset the ledger. Each CLI request uses a 60-second request deadline and a
90-second caller bound. Each extraction check is bounded by two minutes,
including its help/version probes. Each installation or removal has a
five-minute bound; if it cannot be stopped safely, leave the owned state in
place and stop.

| Case               | Procedure                                                                                                                                                                                                                             | Passing observation                                                                                                                                                                                                                                                                    |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fresh extract      | Verify ZIP hash, extract into a fresh root, run `--help` and `--version` from a different working directory with a minimal System32 `PATH`.                                                                                           | Both exit zero, display the unofficial identity and bound version, and the package includes the EXE, adjacent `msalruntime.dll`, exact Profile, notices, and licenses. No launch block.                                                                                                |
| Personal selection | A separate local caller runs the exact `authenticate --protocol 1` command with the bundled Profile, selected personal email and admitted scope. Use `interactive-if-needed` only with fresh operator readiness and existing consent. | A complete success frame and exit 0 with validated personal result metadata, not corporate-default identity. Record whether the route was silent or interactive and whether any prompt appeared; do not relabel a silent success as interactive evidence.                              |
| Silent reuse       | Invoke the same request in two fresh child processes with `non-interactive-only` after the selected account succeeds.                                                                                                                 | Both return complete, valid personal success with no interaction, no fallback, and no reported persistence failure. An unconfirmed persistence warning is reported as such, not proof of persistence.                                                                                  |
| Installed consumer | After GitHub publication and digest readback, follow the manifest and payload checks below, then run from an unrelated working directory. Check the community source only after the manifest PR is accepted.                          | Per-user install, exact version, verified installed payload, then uninstall that package only with no owned entry or command remaining. The pre-submission installed package must also pass one admitted silent request on the broker host. No upgrade claim without a second version. |

The repository owner selected host-only qualification for 1.0.0 in
[Issue #2523](https://github.com/hcoona/three/issues/2523). Do not provision or
use a second machine or VM for clean-install acceptance. Fresh extraction does
not make this host a clean machine. No publication or community submission is
performed by this protocol.

### WinGet identity and installed bytes

Before each install bind the x64 manifest files to the run manifest by SHA-256,
including the accepted `winget-pkgs` commit for the community cycle. Check exact
ID `hcoona.EntraAuthUnofficial`, version `1.0.0`, per-user scope, and the selected
installer's HTTPS URL against the verified public asset. For both cycles the
selected installer SHA-256 must equal the independently downloaded public asset
SHA-256 and the applicable pre-publication baseline: for replacement run
`50127191025`, attempt 1, use the accepted disposition's replacement application
ZIP SHA-256; otherwise use the ZIP digest bound before host qualification.
Keep the installed-file checks, the installed silent request, and the original
cumulative attempt ledger for the replacement. For the local cycle use only the bound local manifest files after
`winget validate`.
For the community cycle confirm the selected entry from source `winget`, then
request that exact package ID, version, source, architecture and user scope;
stop if the published manifest and the indexed installer do not match. Stop
before installation if there is a prior package entry or a conflicting command
or alias on that host; do not repair or replace it.

After installation and before the first launch, resolve the PATH entry to its
actual EXE (including any link target). Confirm it belongs to the newly recorded
package install directory. Compare the EXE and adjacent DLL and Profile hashes
with the matching files in the bound ZIP. Stop if resolution, directory ownership
or any hash is uncertain. Uninstall only the package identified by that cycle;
do not manually delete a conflicting PATH entry or any other installation.

### Local WinGet uninstall residue

The [local cycle checkpoint](https://github.com/hcoona/three/issues/2523#issuecomment-7818828339)
records a successful silent-only installed check. WinGet v1.30.320 uninstalled
the bound local package with exit 0. The user registration, command, link and
installation directory were absent on readback, but one exact user PATH segment
for that directory remained. A pre-install PATH snapshot is not available;
do not infer who added it. The owner chose to retain the manifest, disclose
this limitation and remove that specific stale segment under
[Wave #2547](https://github.com/hcoona/three/pull/2547). This replaces neither
the earlier SDK cleanup nor the community-source cycle. Do not repeat the
installation, enable settings, acquire another token or reset the ledger.

Before this repair, require independent review and acceptance of this procedure
on `main` and a fresh operator-confirmed quiet window. No other PATH writer,
installer or Settings edit may be active. Use one non-elevated process on the
same Windows account. Require the local binding and removal ledger SHA-256
values `c7b3efae54e86382702bc97c78d2f367b1b768615efe647c69ed6be509001b1c`
and `0b13f9cfc64ec591e197c807122474204ed302c2566c98974ff214965df8c26c`,
respectively. Check the removal receipt against the installed-caller manifest
and the passed silent receipt. Verify that the directory, registration,
command and link are still absent. Stop if a reinstallation, concurrent change,
prior attempt, uncertain state or identity mismatch is detected.

The sole target is the full literal value of the current user's local application
data directory joined with
`Microsoft\WinGet\Packages\hcoona.EntraAuthUnofficial__DefaultSource`.
Use the OS known folder locally, not an environment-variable expansion or a
suffix match. Accept only an unexpanded `HKCU\Environment` `Path` string of
kind `String` or `ExpandString`. Require a single ordinal match and no ambiguous
normalized equivalent. Split on semicolons preserving empty segments; remove only
the matched segment. Keep the whole value in process memory only.

Use a new, exclusive sanitized repair marker in the existing campaign root before
the one permitted write. Charge an interrupted or failed start; do not retry.
Follow the [single-write and verification rules](first-release-path-repair.md#single-write-and-verification)
with this target, this procedure revision, a distinct marker and the local
cycle's identity. Reread the raw text and type immediately before writing; if
unchanged, write once using the original registry value type. Reopen the key
and verify target absence, identical value type and ordinal equality to the
expected text, including all remaining segments, order and empty fields. Stop
within 30 seconds; uncertain outcome or failed verification requires owner
disposition. Do not write a rollback or alter machine PATH. Retain only
sanitized counts, attempt status and verification results in #2523.

For this local cycle only, verified manual removal and disclosure of the
WinGet limitation satisfy the final-state check for submission. Do not report
automatic cleanup as successful. The separate community cycle has no manual
repair grant: record any recurrence and stop for disposition.

### Attended local manifest window

The owner permits one temporary administrator setting change on the designated
host under [Wave #2541](https://github.com/hcoona/three/pull/2541). This is a
machine-wide window for one non-elevated local installation only, not an
exception for the community cycle. For the documented setting see
[WinGet local manifest installation](https://learn.microsoft.com/windows/package-manager/winget/install#local-install).
Do not change Group Policy, source configuration, installation trust settings,
or hash or malware checks. If policy blocks a step, stop; do not override it.

Before any change, bind the reviewed protocol revision, run `50127191025`,
attempt 1, its public application ZIP and the validated local manifest file
hashes as specified above. Recover the cumulative ledger for both archives:
one fresh extraction, one interactive-capable and two silent-only requests
were consumed on the original, and no installation cycle was consumed by
manifest validation alone. Check for any subsequent starts before proceeding.
No retry or new manifest resets those charges. Confirm that there has been no
prior setting window, no prior installation or command conflict, and no other
installer or settings writer is active. Use the existing user session and an
attending administrator. The owner must confirm readiness before elevation.

1. Run `winget settings export` locally, checking the administrator settings in
   memory without retaining other values or paths. Require `LocalManifestFiles`,
   `InstallerHashOverride` and `LocalArchiveMalwareScanOverride` to be Boolean
   false. Verify the administrator and non-elevated client see the same initial
   state. Stop on unreliable readback, management restrictions or uncertainty.
2. Prepare the ordinary user's bound install command and the administrator's
   independent restoration path before enabling. Record the window start in
   the local ledger before the first enable attempt. Charge failed, interrupted
   and partial starts. The administrator runs only the installed WinGet client's
   settings operations, never a package, manifest or broker command as admin.
   Use `winget settings --enable LocalManifestFiles` once. Verify that only this
   setting changed to true before the user launches WinGet.
3. Charge the local installation cycle before the launch. Use the verified
   local manifest directory with `winget install --manifest`, `--scope user`,
   `--architecture x64`, and `--disable-interactivity`. Do not use `--force`
   or any trust override. No other local manifest operation may run during the
   window. Bound the window to five minutes from the enable attempt; reserve
   time for restoration. End the install attempt by three minutes from the
   enable attempt or earlier on interruption. Cancel only owned work, verify
   termination within 15 seconds, and do not alter an installation whose
   ownership is uncertain.
4. On return, timeout, interruption, or failure, immediately run
   `winget settings --disable LocalManifestFiles` under the administrator,
   independently of whether the install succeeded. Use a bounded `finally`
   path and an attended fallback: if the controller exits unexpectedly, the
   administrator must check and restore the setting directly, including after
   any host interruption. Use at most 15 seconds per settings operation and
   stop all qualification if restoration or readback cannot be confirmed.
   Do not re-enable. In both normal and fallback cleanup, confirm the owned
   enable operation and its writers have exited before accepting final readback.
   A timeout or controller exit alone is not proof. If an outstanding enable
   could finish after an initial disable, treat that readback as provisional:
   after confirming writer exit, immediately disable again and repeat both
   readbacks. Require `LocalManifestFiles=false` in both contexts and the other
   administrator settings unchanged. Never repair an unrelated change. If
   writer termination or restoration is uncertain, report unconfirmed
   restoration to the owner immediately; do not proceed to launch or submission.
5. Only after verified restoration, follow the installed-byte, silent-only and
   package-specific removal checks above. Bind the installed caller and
   validator to this release and its remaining ledger, not the zero-start
   caller used on the original ZIP. Record only sanitized setting transitions,
   start and end times, exit categories, owned cleanup and digest checks in
   the evidence for [#2523](https://github.com/hcoona/three/issues/2523).
   If the installation failed, reconcile the actual installed state before
   any cleanup; an attempted installation spends the one local cycle.

### Resume the installed-consumer validator build once

[The local install checkpoint](https://github.com/hcoona/three/issues/2523#issuecomment-7818249503)
records the consumed administrator window and local cycle, verified restoration,
and startup of the installed 1.0.0. The subsequent noncredentialed validator
preparation wrote files but its worker group did not exit within five minutes.
The supervisor stopped owned workers and confirmed exit. Discard that build
as evidence; never run its outputs. Do not assume which worker stalled.

Under the owner's one-retry decision, after independent review and acceptance
of this amendment on `main`, resume only that preparation in fresh, owned
scratch. Verify the existing qualification record, confirmed worker exit,
unchanged off settings, unique user installation and exact installed bytes
again. Preserve the original run ledger and the [local window](#attended-local-manifest-window)
ledger. The original archive consumed one extraction, one interactive-capable
request and two silent-only requests. The local cycle has consumed the sole
window and local install; no installed silent call has started. Check for
additional consumption across all roots and stop if the balance is uncertain.
Do not elevate, re-enable local manifests, repeat the install, or reset limits.

Before the one allowed rebuild start, write an exclusive, sanitized start
record under the existing campaign root, including this accepted revision,
replacement source `f6c0c76bfba5959ada275fc7b359405ee0a29e2e`, preparation
artifact `17148604350`, and the local binding and ledger digests. Count failed
or interrupted starts. Use a fresh detached checkout at that exact revision,
the isolated SDK 11.0.101, locked Release restore and build, and the existing
public-source package cache. Disable SDK PATH registration before any SDK
operation. Keep build servers, node reuse and Git background maintenance off;
retain the dedicated worker containment and five-minute total deadline with
15-second exit confirmation below. Require successful exits and a drained
worker group. On any failure preserve uncertain state and stop, with no further
attempt under this amendment. Do not claim clean public restore from cache.

Only after successful preparation, bind the new validator and reviewed
installed-only caller, run the synthetic preflight, then resume the already
admitted single silent-only installed check and package-specific uninstall.
Require the same binding, privacy, timing, cleanup, and stop conditions below.
The community cycle and submission remain separate; no additional real
request is granted. Record only sanitized outcomes in [#2523](https://github.com/hcoona/three/issues/2523).

### Broker observation and validation

Expect only an identifiable Microsoft WAM sign-in or account-selection surface
in the attended Windows session, naming the known Microsoft-owned Visual Studio
registration where the provider shows it. The operator may select and sign in to
only the admitted personal account. A consent/approval request is a stop, not an
instruction to accept it. Record actual visible UI separately from the returned
`Interactive` route, which is not evidence that Windows showed a prompt.

Before real requests, build the Windows-local
[`ResultValidation.csproj`](../../../../../../tests/public/app/unofficial-microsoft-entra-authentication-cli/ResultValidation/cli/ResultValidation.csproj)
from the bound candidate checkout in Release mode with locked restore and the
repository-pinned SDK. Put it in owned scratch and bind the validator DLL,
runtime configuration and dependency file hashes, selected Windows .NET runtime
version, and reviewed local caller digest in the manifest. Build within five
minutes. Do not start real requests until the caller's private output handling
has been exercised with synthetic frames.

Disable optional telemetry. Capture CLI stdout only in bounded process memory
(at most 1 MiB) and record its exit status and receipt timestamp separately.
Start the bound validator with `dotnet <validator-dll>` and pass, in order:
unsigned decimal CLI exit code, receipt timestamp in invariant `O` format,
local expected email, `common`, request interaction policy, `Success`, expected
route (`Silent` or `Interactive`, exact casing), and the Azure DevOps scope.
For the selection case only, the caller may inspect just the `interaction`
enum from the frame to choose between the two declared routes. Silent-only
cases always expect `Silent`.

Write the bounded frame to redirected validator stdin and close it to signal EOF;
finish validation within 10 seconds. Accept validator exit 0 only with `Passed`,
`ProtocolValid`, and `MetadataValid` true. Silent reuse also requires
`PersistenceFailed=false`; retain `PersistenceUnconfirmed` as a distinct warning.
Keep only the explicit sanitized projection and clear transient buffers. Do not
echo arguments, store the frame, or retain raw stderr.

On timeout, unexpected prompt, consent request, invalid result, account mismatch,
disclosure risk, version/hash mismatch or unsafe cleanup, stop further attempts.
For extraction and validator build, use dedicated workers rather than a shared
shell or build server. During preflight, record the owned worker handles and
contain their children, or do not start. At a stop, close owned pipes, cancel
and, if still running, terminate only the identified workers and owned children,
including extraction, build, CLI, and validator processes. Allow up to 15 seconds
to confirm owned process exit and that no owned writer remains before touching
scratch. Do not terminate shared tooling or a shared broker.

The operator may cancel only an identifiable test prompt, including one surviving
CLI exit, through that prompt's own Cancel or Close control. Never dismiss an
unrelated prompt. If prompt ownership, worker exit, or safe termination is
uncertain, preserve the affected state and do not continue. After confirmed exit
and retention of sanitized evidence, remove only owned scratch extracts,
temporary build outputs and launch files. Preserve uncertain scratch state
locally without copying it into evidence.

## Evidence and release decision

Retain the sanitized manifest, outcome/route and match booleans, warning and
prompt categories, known starting state, host/runtime versions, timing and exit
observations, ledger including failed starts, and cleanup status in reviewed
release evidence linked from #2523. Do not retain account/tenant/machine IDs,
private paths, raw results, tokens, consent screenshots, or broker logs. State
whether each observation is from source, synthetic CI, or the existing-state
host. Record clean-machine deployment as not measured. If the required
interactive path, consent and audit
attribution, broker failures, or another applicable release gate lacks evidence,
retain that as an open gate; this protocol neither waives it nor treats a
successful silent call as its substitute.
