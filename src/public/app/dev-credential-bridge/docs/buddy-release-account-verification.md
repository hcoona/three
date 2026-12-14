# Windows Git Check for the Paired Buddy Release

This protocol supplies the remaining real-account evidence for
[#2349](https://github.com/hcoona/three/issues/2349) and
[#2346](https://github.com/hcoona/three/issues/2346). Before accessing private
inputs or accounts, bind execution to this independently reviewed protocol and
its [Delivery Wave](../../../../../docs/delivery-wave.md) entry accepted on
`main`. Apply the [Entra CLI experiment policy](../../unofficial-microsoft-entra-authentication-cli/docs/research/experiment-safety.md).

## Evidence carried forward

The [Windows dual-account campaign](https://github.com/hcoona/three/issues/2349#dual-account-verification)
exercised both account roles with the opt-in Visual Studio WAM profile, including
clean Bridge setup with existing WAM state, a personal shallow clone, account
switching and silent reuse. The shared Bridge tenant check and Entra CLI
authority handling changed after that campaign.
[Authority change](https://github.com/hcoona/three/pull/2448).

For WSL, the [fixed-tenant run](https://github.com/hcoona/three/pull/2446)
covers both Git roles and the work-account NuGet, pip, uv, npm and pnpm reads.
The [Windows bundle record](windows-bundle.md#scope-and-prior-verification)
covers earlier native Windows work-account NuGet, pip and npm reads.
The [follow-up](wsl-verification.md#diagnostic-results) covers the original
Bridge build and the exact-resource-tenant workaround for personal Git. The
[Bridge product tree comparison](https://github.com/hcoona/three/compare/a19cadcf2b0dff558f6e4e48c36dd79357c6f91e...6095711f42c6d3b342d3bbb2e93839a7bb7ddd24)
shows unchanged adapter sources, project files and locks since the later WSL
implementation. The public Entra CLI and the provider used in that run have
the same product tree at `9b9b6f73` and `b39c4de1`. Their archived bytes and
embedded version identities differ. The current Windows and WSL package
installation and adapter startup checks are in the
[paired Buddy dry-run](https://github.com/hcoona/three/actions/runs/49225019468).
The WSL and package qualification carries forward those real-account
observations and uses synthetic checks for the final archive layouts.
The remaining live check concentrates on native Windows Git with the actual
paired release ZIP. Independent review must account for any product or
dependency changes that invalidate this carry-forward before testing.

## Bind the release originals

- Use the application ZIP from the
  [public Entra CLI 0.1.0-alpha.1073 release](https://github.com/hcoona/three/releases/tag/buddy/azureauth-unofficial/v0.1.0-alpha.1073),
  source [`9b9b6f73`](https://github.com/hcoona/three/commit/9b9b6f7350849f67a234eaba420ac0c94eb70528),
  5,584,936 bytes, SHA-256
  `5b70fd9cfa53a6c7dd8e90581c21e24f8c4bfc4a3a03cf71d149257ccf766989`.
  Use its bundled `profiles/visual-studio-legacy-wam.json` explicitly for both
  roles.
- Before dispatch, verify that the current GitHub Buddy Environment
  requires human approval and that its deployment branch rules cover `main`.
  Confirm with the authorized reviewer that the publisher stays on hold
  until the reviewed Git smoke passes. Stop if the gate can be skipped, the
  hold cannot be confirmed or the workflow can publish before approval.
- Select the Windows x64 ZIP from one owner-authorized live Buddy workflow
  attempt on `main` for `dev-credential-bridge`. Before any account operation,
  require that the joined Windows ZIP and WSL tarball have successful producer,
  preparation and destination observation records and share a version and
  source revision. Download the joined originals by immutable artifact ID.
  Verify their sizes and SHA-256 values against the preparation receipt and
  verify that the publish job for this attempt is waiting at the protected
  GitHub Buddy environment. Abort on an unexpected destination state or if the
  write job has started. The workflow consumes these same retained bytes after
  approval.
- Compare the candidate source and release inputs with the
  [paired dry-run revision](https://github.com/hcoona/three/commit/6095711f42c6d3b342d3bbb2e93839a7bb7ddd24).
  Allow governing records, Buddy admission, revision and version metadata
  changes. Stop for a change to adapter source, package layout, package
  dependencies or build inputs outside that bound. Independent review of the
  manifest must verify that the earlier WSL and synthetic evidence still
  applies.
- Retain a sanitized, content-addressed manifest before effectful preflight.
  Record the accepted protocol commit, workflow run/attempt and artifact ID,
  candidate revisions, version and hashes for both Bridge originals, provider
  and profile hashes, the extracted Git helper hash, and Windows and Git
  versions. Verify the manifest before running the check. Record its digest
  in the reviewed result for the exact pending workflow attempt.

## Silent Windows Git reads

Use the previously designated Windows 11 x64 desktop session and the same two
Azure Repos HTTPS origins, selected full-email roles and confirmed exact
resource tenant GUIDs. Configure a fresh extraction and run-owned temporary
settings using the [installation guide](windows-bundle.md#manual-installation).
The provider remains separate. Use the same public tenant authority and Azure
DevOps scope as the [Windows verification protocol](windows-buddy-account-verification.md).
Keep WAM state in place and permit normal silent reuse and renewal for the
selected account. Stop an affected role if the origin, account or tenant is
missing or ambiguous, or if the provider needs interaction. This check uses
existing WAM state. A sign-in, new consent, account registration or cache
reset belongs to a separate decision.

Use fresh native Git processes with isolated configuration. Clear inherited
helper, HTTP header, proxy credential, askpass and URL rewrite settings. Disable
prompting, tracing, telemetry for the provider and HTTP redirects with
[`http.followRedirects=false`](https://git-scm.com/docs/git-config#Documentation/git-config.txt-httpfollowRedirects).
Run one anonymous `git ls-remote` for each origin and require denied access.
With both bindings present, then read work, personal, work, personal in
distinct `git ls-remote` processes using only the extracted helper. Require
a matching role binding, a sanitized helper `get` marker, successful client
exit and the expected HEAD shape for every positive read. The marker observes
invocation only. Leave protocol and credential streams inside the owned
commands and keep all output in memory for fixed outcome checks.

## Bounds and closeout

Keep a new sequential ledger for this smoke check. Record a start before
launch, including controls, failures and interruptions. Allow three starts
per role, two minutes per start and 15 minutes total live execution. Stop on
timeout, unexpected interaction, destination, identity, disclosure or effect,
or if remaining allowance or ownership is uncertain. Reap owned processes and
remove only verified run-owned files after exit. Leave existing WAM state and
ordinary selected-account updates in place.

Record public subject identities and digests, role, outcome and validation
booleans, interaction, timing, consumption and cleanup. Keep private identifiers,
paths, references, raw client output and credentials out of evidence. Review
the result independently. Verify the pending publish job still references the
same run, attempt and original digests before seeking its separate approval.
For a failed, incomplete or stale check, cancel the campaign's own waiting
run if it is still in flight or confirm a hold with the authorized reviewer.
This protocol does not grant workflow dispatch or protected Environment
approval.

## Execution result

The accepted protocol revision was
[`110e3f2d`](https://github.com/hcoona/three/commit/110e3f2df0f0a74f47a432da0c64531f1e27c1ac).
The smoke used the Windows ZIP from
[Buddy run 49405572910](https://github.com/hcoona/three/actions/runs/49405572910),
attempt 1, at
[`e0b1f0cb`](https://github.com/hcoona/three/commit/e0b1f0cb8abfb76c92945c6bfeaa4a50e2fae135)
with the public Entra CLI 0.1.0-alpha.1073 and the bundled opt-in Profile.
The [provider's Windows lock](https://github.com/hcoona/three/blob/9b9b6f7350849f67a234eaba420ac0c94eb70528/src/public/app/unofficial-microsoft-entra-authentication-cli/Authentication.Windows/packages.lock.json)
pins MSAL and Broker 4.93.0 and NativeInterop 0.20.7.
The manifest SHA-256 was
`126511224c7f5c14645f00dfeab258b62652c7e4063a616c8e01a792f338bcc7`.
The sanitized ledger SHA-256 was
`51ca970d6b12c5b958c93d3e3bf6b8e07bf9aba540d1fc12abf29c4d907f185e`.

On Windows 11 x64 build 26300.10251, Git for Windows 2.56.1.windows.2
denied both anonymous controls with the helper disabled. Four fresh processes
then returned HEAD through the selected helper in work, personal, work,
personal order. The validated bindings used the respective exact resource
tenants and existing WAM sessions, with silent acquisition and provider
telemetry disabled. The run consumed its six allowed starts in 16.843 seconds.
All six invocations exited within their limits. The run removed its owned
temporary extraction and settings and retained ordinary WAM state.
No attended login was used.
The qualifying WSL and package evidence remains the prior real-account reads
combined with the final archive's synthetic preparation checks.

Independent review verified the manifest, ledger, candidate binding, limits and
pending publish Environment with no material findings. The owner authorized
the dispatch and delegated approval after the reviewed smoke.

## Publication and readback

The [Buddy 1.0.0-beta.265 release](https://github.com/hcoona/three/releases/tag/buddy/dev-credential-bridge/v1.0.0-beta.265)
points to `e0b1f0cb8abfb76c92945c6bfeaa4a50e2fae135`. A separate public
download verified each released file against its prepared original.

| Published original                                      | SHA-256                                                            |
| ------------------------------------------------------- | ------------------------------------------------------------------ |
| `dev-credential-bridge-1.0.0-beta.265-win-x64.zip`      | `4602d11538c8dd4226b89e2a5eab5a724ffea89f175c057c992213965ae347cd` |
| `dev-credential-bridge-1.0.0-beta.265-linux-x64.tar.gz` | `a102d4f71f35add9ac3cfe71eb8ab3069f8f8a2e5a6d8fc4aaf1c4623c6d076d` |

The release record retains both digests. The companion Entra CLI remains
separately downloadable from its [Windows Buddy release](https://github.com/hcoona/three/releases/tag/buddy/azureauth-unofficial/v0.1.0-alpha.1073).
