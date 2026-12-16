# Entra CLI 1.0.0 Qualification Protocol

This protocol supports the Windows 11 x64 first-release decision in
[Issue #2523](https://github.com/hcoona/three/issues/2523). It does not approve
support, amend the [Profile gate](../product/compatibility-and-migration.md#externally-owned-client-profile-gate),
authorize a workflow dispatch, or substitute for the
[release gates](strategy.md#release-gates). Follow the accepted
[Delivery Wave](../../../../../../docs/delivery-wave.md#release-entra-cli-100-on-github-and-winget)
and [experiment safety policy](../research/experiment-safety.md). Stop if either
no longer admits a planned effect.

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

Before approving publication, compare the actual prepared inputs to the
qualified inputs. If the selected commit or application ZIP bytes differ, stop;
do not transfer runtime evidence to the new bytes. A new eligible candidate
requires a new bound manifest and remaining attempt capacity. Community testing
accepts only the publicly served GitHub asset whose bytes match the qualified
application ZIP. This protocol does not authorize replacing a published asset.

## Host and effect bounds

- **Broker host:** one owner-designated Windows 11 x64 host, native invocation
  in its active, connected user session, an existing selected personal Microsoft
  account with Azure DevOps access, and a different existing corporate OS-default
  account. The operator identifies and verifies these roles locally. Record only
  the role relation and known or unknown starting state. Do not create an account,
  alter consent, reset WAM state, or acquire as the corporate default. If these
  roles are not available, stop rather than choosing a substitute.
- **Clean consumer:** one owner-designated Windows 11 x64 installation without
  development tools, using a non-elevated user and a preconfigured WinGet client
  for the manifest phase. If local manifests are blocked by host policy, stop;
  do not change OS or WinGet policy in this protocol. No WSL, ARM64, or first-use
  account claim follows from this run.
- **Network:** explicit bundled Profile only; public-cloud Microsoft Entra/WAM
  authority and broker sign-in services for the selected account, `common`
  authority and Azure DevOps scope `499b84ac-1321-427f-aa17-267ca6975798/.default`.
  Only acquisition and ordinary WAM session/cache updates are allowed. Do not call
  Azure DevOps APIs, create a PAT, invoke a browser fallback, or approve new
  consent. WinGet verification may retrieve the single authorized GitHub asset
  and its community manifest through the normal source. No private package feed.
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
**four silent-only requests**, **two clean extraction checks**, and **three WinGet
install/uninstall cycles** (up to two local manifest cycles and one public
community source cycle).
Do not run concurrently, retry after an unexpected effect, or start if remaining
capacity cannot be established. Revising a manifest or switching hosts does not
reset the ledger. Each CLI request uses a 60-second request deadline and a
90-second caller bound. Each installation or removal has a five-minute bound;
if it cannot be stopped safely, leave the owned state in place and stop.

| Case               | Procedure                                                                                                                                                                                                                             | Passing observation                                                                                                                                                                                                                                                                                                                                                    |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Clean extract      | Verify ZIP hash, extract into a fresh root, run `--help` and `--version` from a different working directory with a minimal System32 `PATH`.                                                                                           | Both exit zero, display the unofficial identity and bound version, and the package includes the EXE, adjacent `msalruntime.dll`, exact Profile, notices, and licenses. No launch block.                                                                                                                                                                                |
| Personal selection | A separate local caller runs the exact `authenticate --protocol 1` command with the bundled Profile, selected personal email and admitted scope. Use `interactive-if-needed` only with fresh operator readiness and existing consent. | A complete success frame and exit 0 with validated personal result metadata, not corporate-default identity. Record whether the route was silent or interactive and whether any prompt appeared; do not relabel a silent success as interactive evidence.                                                                                                              |
| Silent reuse       | Invoke the same request in two fresh child processes with `non-interactive-only` after the selected account succeeds.                                                                                                                 | Both return complete, valid personal success with no interaction, no fallback, and no reported persistence failure. An unconfirmed persistence warning is reported as such, not proof of persistence.                                                                                                                                                                  |
| Installed consumer | After GitHub publication and digest readback, validate the proposed manifest, install using it, and run the command from an unrelated working directory. Repeat from `winget` only after the community PR is accepted.                | Per-user install, command resolution, exact version, adjacent DLL and Profile, then uninstall that package only with no package entry or PATH alias left behind. The pre-submission installed package must also pass one admitted silent request on the broker host, subject to the same install and authentication bounds. No upgrade claim without a second version. |

The clean-consumer and broker checks may use the same host only if it satisfies
both roles; a developer machine with a working broker cannot stand in for clean
consumer evidence. Use separate local-manifest cycles if the two roles require
separate hosts. No publication or community submission is performed by this protocol.

For broker calls the caller holds stdout only in bounded process memory (at most
1 MiB), separately records the exit status and completion time, then feeds the
bytes through stdin to the repository's Windows-local `ResultValidation` tool
at the bound candidate revision. Use the expected email, `common`, requested
interaction policy, expected outcome and route, and Azure DevOps scope. For the
selection case the two allowed success routes are declared above; the local
caller may read only the `interaction` enum from the frame to select that route
for validation. Silent-only cases always expect `Silent`. Accept only a
successful validator invocation with `Passed`, `ProtocolValid` and
`MetadataValid` true. Clear transient bytes after validation; never reach a shell
pipeline, log or file that echoes the frame. Disable optional telemetry and do
not retain raw stderr. The operator records only whether the expected surface
appeared. On timeout, close caller-owned pipes and stop candidate-owned children
only; do not terminate a shared broker. An unexpected prompt, consent request,
wrong account, invalid result, disclosure risk, unsafe cleanup, or version/hash
mismatch stops the protocol.

## Evidence and release decision

Retain the sanitized manifest, outcome/route and match booleans, warning and
prompt categories, known starting state, host/runtime versions, timing and exit
observations, ledger including failed starts, and cleanup status in reviewed
release evidence linked from #2523. Do not retain account/tenant/machine IDs,
private paths, raw results, tokens, consent screenshots, or broker logs. State
whether each observation is from source, synthetic CI, an existing-state host,
or a clean installation. If the required interactive path, consent and audit
attribution, broker failures, or another applicable release gate lacks evidence,
retain that as an open gate; this protocol neither waives it nor treats a
successful silent call as its substitute.
