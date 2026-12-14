# Paired Buddy Release Account Verification

This protocol qualifies the two downloadable Bridge candidates and the public
Windows provider for [#2349](https://github.com/hcoona/three/issues/2349) and
[#2346](https://github.com/hcoona/three/issues/2346). Before accessing an account
or private input, bind execution to this independently reviewed protocol and its
[Delivery Wave](../../../../../docs/delivery-wave.md) entry accepted on `main`.
Apply the [Entra CLI experiment policy](../../unofficial-microsoft-entra-authentication-cli/docs/research/experiment-safety.md).

## Fixed inputs

| Original                                                |     Bytes | SHA-256                                                            |
| ------------------------------------------------------- | --------: | ------------------------------------------------------------------ |
| `dev-credential-bridge-1.0.0-beta.264-win-x64.zip`      | 148526469 | `5f260365d27740e08ca3ff1f0fd119dbdc7ce0e771f9fdd9e9c69973b1fd0dc4` |
| `dev-credential-bridge-1.0.0-beta.264-linux-x64.tar.gz` |   1536554 | `a90cdb8498accf7ff27faa26321173eb3e08f1cea6e67451fabb0da4b7596dd3` |
| `azureauth-unofficial-0.1.0-alpha.1073-win-x64.zip`     |   5584936 | `5b70fd9cfa53a6c7dd8e90581c21e24f8c4bfc4a3a03cf71d149257ccf766989` |

The two Bridge originals are in [Buddy dry-run artifact 16723091385](https://github.com/hcoona/three/actions/runs/49225019468/artifacts/16723091385),
run 49225019468 attempt 1 at
[`6095711f`](https://github.com/hcoona/three/commit/6095711f42c6d3b342d3bbb2e93839a7bb7ddd24).
The provider is the application ZIP from the
[public Buddy release](https://github.com/hcoona/three/releases/tag/buddy/azureauth-unofficial/v0.1.0-alpha.1073),
run [49219707699](https://github.com/hcoona/three/actions/runs/49219707699) attempt
1 at [`9b9b6f73`](https://github.com/hcoona/three/commit/9b9b6f7350849f67a234eaba420ac0c94eb70528).
Verify all three originals and their preparation identities before extraction.
Use the bundled `profiles/visual-studio-legacy-wam.json` explicitly for both
roles. Use the bundle paths and configuration in the [Windows guide](windows-bundle.md)
and [WSL guide](wsl-bundle.md). Use the x64 .NET 11 SDK 11.0.101 for NuGet on
both sides and the external Linux .NET 11 runtime for WSL apphosts. Use the
existing Git and package clients on the designated workstation. Verify their
versions and applicable credential, redirect and isolation capabilities before
accessing the targets. Leave an affected row pending if its required client
or SDK is unavailable.

Use only the owner's designated Windows 11 x64 desktop session and its native
WSL 2 x64 distribution from the [Windows campaign](windows-buddy-account-verification.md)
and [WSL campaign](wsl-verification.md). Reuse the owner-designated work and
personal Azure Repos HTTPS origins, confirmed exact resource tenant GUIDs and
account selectors, and the selected work Azure Artifacts feeds and exact
locked packages. Keep the selectors, targets and integrity metadata local.
Stop an affected row on an absent or ambiguous binding. Prepare fresh
run-owned extraction, configuration, tool settings and caches. Leave
existing installations and OS and broker state in place.

Before effectful preflight, retain a sanitized manifest and SHA-256 covering the
accepted protocol commit, source revisions, archive identities, extracted
adapter, provider and profile hashes, and installed client, SDK and OS versions.
Verify against the manifest before use. A changed archive or source revision
needs a reviewed protocol amendment. A lost or expired CI artifact may be
recovered only as a copy matching the frozen digest.

## WSL source rechecks

For RECHECK-003 and RECHECK-005, the 2026-12-14 public check confirmed
the inputs of the [previous WSL interop review](wsl-verification.md#interop-source-check).
The upstream [WSL delegation request](https://github.com/AzureAD/microsoft-authentication-cli/issues/460)
remained open, last updated 2026-05-13. The [Linux broker change](https://github.com/AzureAD/microsoft-authentication-cli/pull/462)
remained merged at `1129bef7`. Upstream
[main](https://github.com/AzureAD/microsoft-authentication-cli/tree/00eead2e08afa3df445542ece098fcc7af4373df)
still matched the reviewed revision. [Microsoft's MSAL.NET guidance](https://learn.microsoft.com/en-us/entra/msal/dotnet/acquiring-tokens/desktop-mobile/linux-dotnet-sdk-wsl)
remained at source revision `5311d7ae` and still described a Linux broker
with an unlocked Linux keyring. The experiment continues to use Windows
interop and the selected Windows profile. Before effectful preflight, check for
a material change to the relied-on sources or Windows interop behavior. If
found, review its effect on this protocol before running the WSL rows.

## Account and read matrix

Use the Azure DevOps scope `499b84ac-1321-427f-aa17-267ca6975798/.default`,
the public tenant-specific `login.microsoftonline.com` authority, and native
Windows WAM, including the Microsoft account path at `login.live.com` when
applicable. Enable neither tracing nor telemetry for the provider. Windows
owns account state and reusable credentials. Allow normal WAM reuse and renewal
for the selected account. Use silent Bridge invocations on both platforms.
WSL uses the selected Windows provider over the existing interop path. Keep
Bridge and provider protocol traffic in the owned tool pipes. Never inspect,
print, or retain that traffic.

| Surface                            | Roles                     | Required observations                                                                                                                                                                                                                 |
| ---------------------------------- | ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Git for Windows and native WSL Git | Work and personal on each | Anonymous access denied for each origin. Run work, personal, work, personal as four fresh silent processes with both bindings present. Each selected request uses the sole extracted helper and returns the designated origin's HEAD. |
| Windows NuGet, pip and npm         | Work                      | The installed plugin, private keyring helper and registry wrapper each complete one read of the designated locked package in a fresh client context.                                                                                  |
| WSL NuGet, pip, uv, npm and pnpm   | Work                      | Each installed adapter completes its selected read of the designated locked package in a fresh client context.                                                                                                                        |

Use the account selection and Git isolation procedure from the
[Windows protocol](windows-buddy-account-verification.md#execution-and-evidence)
for negative controls, helper selection and short-lived settings. Use
`git ls-remote` for all Git reads. Disable redirects with
[`http.followRedirects=false`](https://git-scm.com/docs/git-config#Documentation/git-config.txt-httpfollowRedirects)
in the isolated child configuration. Use the [WSL read controls](wsl-verification.md#read-checks)
for package integrity, including on Windows. Establish authentication by a
denied anonymous control for the same artifact or a matching positive adapter
marker. In either case require an expected adapter invocation, successful
client exit, and matching locked package integrity. Use only the designated HTTPS origins and scoped service-advertised
package delivery endpoints, with the redirect checks in the WSL protocol.
Isolate the client environment and caches, disable scripts and public fallback,
and do not run checkout code. For Windows, use the documented
[NuGet procedure](windows-cutover-read-only-acceptance.md#runs) and the
[pip and npm procedures](windows-cutover-read-only-acceptance.md#python-and-npm-downloads)
within the single-feed and integrity limits above.

First use refers to a fresh installation of the three verified archives.
Record the initial WAM state as observed or unknown. If silent acquisition
requires interaction, stop that role and record the outcome. A separate
attended native Windows CLI sign-in may proceed only within the accepted Wave,
after the owner confirms readiness for the actual action. Only the owner may
respond to an expected native WAM sign-in or unlock prompt. Stop on a request
for new consent, registration or administrator permission. Follow the
[native attended procedure](windows-buddy-account-verification.md#execution-and-evidence)
with the same selected identity, profile, tenant and scope. Stop on an
unexpected prompt. Do not sign out or clear caches to simulate cold sign-in.
Treat cold WAM sign-in as unverified unless observed from that natural state.

## Bounds and evidence

Use a fresh sequential ledger for this exact candidate campaign. Retain the
closed campaigns and their existing consumption. Record every start before
invocation, including controls and interrupted starts. Allow at most four Git
starts for each platform and role, two starts per listed package client on each
platform, and one separately attended Windows CLI start per role across the
campaign when the Wave permits it. Allow two minutes per Git read, three minutes
per package action or attended CLI start, and 75 minutes of total live
execution. End the attempt on timeout and stop the campaign on unexpected
identity, prompt, destination, disclosure or effect, or if remaining capacity
or ownership is uncertain. An approved attended action requires an expected
interaction and the owner's readiness before launch.

On stop, close owned pipes and terminate only owned client processes. For WSL
verify the owned Windows CLI exits within 45 seconds. Leave shared WAM and
normal selected-account authentication updates in place. Remove only verified
run-owned temporary files, downloads and settings once the process exits.
Record the protocol and manifest digests, per-row outcomes, account role,
capability, marker and integrity booleans, timing, consumption, and cleanup.
Keep private identifiers, refs, paths, package metadata, raw client output,
protocol frames and all credentials out of evidence. Review the sanitized
evidence independently before making candidate claims. This protocol covers
read-only acceptance on the designated workstation. The present Workflow
Delivery recipe admits Bridge only for Buddy dry-run and does not promote its
retained archives. A later live preparation may produce different bytes.
Apply this evidence only to the frozen inputs above. Before publication,
verify that the actual originals match the account-qualified digests or
qualify the new exact candidate under a reviewed amendment. Live Buddy
admission, release dispatch and public readback have separate release controls.
