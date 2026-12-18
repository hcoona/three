# Workflow Delivery GitHub Release Integration Contract

This integration contract owns the GitHub Release destination, native
application preparation and its Release caller. It refines the
[MLD](../middle-level-design.md), whose [integration
mapping](../middle-level-design.md#integration-mapping) states the shared scope
and authority of the integration contracts.

## Concrete GitHub Release Integration

The installer recipe selects the registered release unit `image-occlusion-editor`
([declaration](../../../../../public/app/ImageOcclusionEditor/workflow-delivery.release-unit.yml)).
Its one build `windows-app` (definition `dotnet/github-release-assets-v1`)
declares two outputs: the `installer` primary package (`inno-installer`) and
the `portable` package (`portable-zip`).
[`cf-ddns-updater`](../../../../../public/app/cf-ddns-updater/workflow-delivery.release-unit.yml)
uses the [portable NativeAOT recipe](#portable-nativeaot-preparation) and
declares the Official channel. Its two Linux archives also include the
product's systemd examples.

[`coding-agent-notifier`](../../../../../public/app/coding-agent-notifier/workflow-delivery.release-unit.yml)
uses the same portable recipe for five archive outputs. The
[notifier download guide](../../../../../public/app/coding-agent-notifier/README.md#downloads-and-compatibility)
identifies the supported and build-only targets.

[`entra-auth-unofficial`](../../../../../public/app/unofficial-microsoft-entra-authentication-cli/workflow-delivery.release-unit.yml)
uses `dotnet/github-release-windows-zip-v1` for Windows x64. The 1.0.0 unit
is admitted to the Official workflow. Its conditional Profile selection is governed by
[Decision 0003](../../../../../public/app/unofficial-microsoft-entra-authentication-cli/docs/decisions/0003-treat-client-registration-as-an-external-dependency.md#conditional-100-distribution).
Admission permits gated preparation; the existing product and Profile gates
must pass before the owner approves publication.

[`dev-credential-bridge`](../../../../../public/app/dev-credential-bridge/workflow-delivery.release-unit.yml)
uses the [portable bundle recipe](#portable-bundle-preparation) for paired
Windows x64 and WSL 2 x64 Buddy archives. Live requests for this bundle select
`refs/heads/main`.

The caller `workflow-delivery-v3-github-release.yml` takes the unit,
destination and dry-run mode as dispatch inputs. Its destinations are:

| Destination                 | Channel  | GitHub Release kind                        | Environment                                      |
| --------------------------- | -------- | ------------------------------------------ | ------------------------------------------------ |
| `github-release-prerelease` | Buddy    | Prerelease, never marked latest            | `workflow-delivery-v3-github-release-prerelease` |
| `github-release`            | Official | Release; GitHub's default latest selection | `workflow-delivery-v3-github-release`            |

`ReleaseUnitCatalog.AdmitGithubRelease` accepts only declared unit, channel and
destination pairs and applies the shared ref check: live Buddy requires a branch
ref under `refs/heads/`, and live Official only `refs/heads/main`
([Official channel scope](common.md#official-channel-scope)). The Official
Environment's native branch policy should also be limited to `main`; it does
not replace this check.

### Coordinates

The native version is the product's NBGV `SemVer2` projection from its
committed `version.json`, read with the repository-pinned `nbgv` tool for the
selected ref and revision. The projected commit must equal the selected
revision. Live Official requires the native public-release projection. The
version may contain only ASCII letters, digits, `.` and `-`; the application does
not strip, inject or choose another field.

The Official tag is `release/image-occlusion-editor/v<SemVer2>`. This is the
repository's existing `release/<unit>/v<version>` tag convention and the tag
form already named by the product's NBGV `publicReleaseRefSpec`. The Buddy tag
is `buddy/image-occlusion-editor/v<SemVer2>`, a distinct coordinate as
WD-CHN-001 requires. The release title is `image-occlusion-editor v<SemVer2>`.
The two assets are `ImageOcclusionEditor-<SemVer2>-win-x64-setup.exe` and
`ImageOcclusionEditor-<SemVer2>-win-x64-portable.zip`.

A Buddy prerelease from `main` projects the same public version as an Official
release from the same commit, but under its own tag, so the two coexist and
neither observes the other. The repository's "latest" release is left at the
GitHub default for Official releases; Buddy prereleases are never marked
latest.

### Preparation

ImageOcclusionEditor preparation runs once on the supported Windows runner without write
capability, with the job token and OIDC variables removed from every native
command. It records these required checks in order and skips the rest after
the first failure:

1. `native-input`: subject admission, exact Git materialization, the committed
   declaration and inputs, complete Git history, the `global.json` SDK with
   `rollForward: disable` equal to the actual SDK, `dotnet tool restore`, the
   NBGV projection and, when a product `CHANGELOG.md` is committed, bounded 1–2
   version release-notes extraction via `ReleaseChangelog` (retaining the
   deterministic summary fallback until `image-occlusion-editor`'s
   `CHANGELOG.md` lands under `#1818`).
2. `build`: the product's own scripts, each run once:
   `Update-LocalSvgEditor.ps1 -Force`, `Publish-ImageOcclusionEditor.ps1` and
   `Build-InnoInstaller.ps1`, into fresh owned scratch. The application copies
   the single setup executable and writes the portable ZIP from the published
   tree with ordinal entry order and fixed entry times.
3. `contents`: the installer is a Windows executable, and the ZIP entries are
   exactly the published files, including `ImageOcclusionEditor.exe` and the
   bundled `svg-edit/index.html`.
4. `installer-consumer`: a silent per-run install of the original installer
   into owned scratch (`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /NOICONS`).
   The installed executable must equal the published one and the editor must
   be present.
5. `portable-consumer`: the original ZIP extracted into owned scratch, with
   the same check.
6. `original-bytes`: each original's size and SHA-256 are bound to the request.

The native environment carries the selected `GITHUB_REF` and `GITHUB_SHA`, so
NBGV projects the request's version. It uses owned temporary and
`GITHUB_ENV` files, so native cloud-build variables do not reach the runner.
Preparation has a 60-minute limit. It does not launch the installed
application; consumption proves installation and file layout, not runtime
behavior.

The editor download in `Update-LocalSvgEditor.ps1` is the product's own
resolution of its pinned `svgedit` npm version. The script pins that version's
npm integrity (`sha512` SRI) and verifies the downloaded package before
extraction; a mismatch deletes the package and fails preparation, and a
different version without a supplied integrity fails before download.

### Entra CLI Windows ZIP preparation

The `dotnet/github-release-windows-zip-v1` recipe invokes the product's
`packaging/windows/package.ps1` in a clean full checkout on Windows. It binds the
selected ref and revision to the native NBGV projection. The declaration
lists the source notices, licenses, package README and bundled profile under
`qualification.repository-inputs`. A change to any listed path selects Windows
preparation, which checks for those inputs in the selected commit. It produces
four originals:
`entra-auth-unofficial-<SemVer2>-win-x64.zip`, the corresponding `-symbols.zip`,
and a `.sha256` sidecar for each ZIP. Official preparation projects
`release/entra-auth-unofficial/v<SemVer2>` without creating a tag in dry-run mode.
On `refs/heads/main` the 1.0.0 candidate uses the public NBGV version; non-public
CI builds use a commit-qualified suffix. The product script selects a pinned
MSVC toolset and Windows SDK rather than the runner's defaults. The application
ZIP contains exactly the executable, `msalruntime.dll`,
the opt-in `profiles/visual-studio-legacy-wam.json`, `README.md`, `COPYING`,
`COPYING.LESSER`, `LGPL-3.0-linking-exception.txt`, and
`THIRD-PARTY-NOTICES.txt`. The bundled Visual Studio Profile is an owner exception
for unsupported prereleases. Bundling it in a non-publishing candidate for
qualification does not authorize Official distribution under that registration.

Preparation binds each original's size and SHA-256. The common observation and
publication path handles all four originals, including per-file upload and digest
readback. Controlled local qualification does not authorize real-account
authentication, a live dispatch or publication, and establishes only tested-source
behavior.

### Entra CLI first-release handoff

After the 1.0.0 live-admission revision is accepted and its ordinary CI passes,
the repository owner may separately initiate the Official workflow from `main`.
Preparation and observation have no content-write permission. Use the preparation
artifact from that **same run** for the product's
[first-release qualification protocol](../../../../../public/app/unofficial-microsoft-entra-authentication-cli/docs/validation/first-release-qualification.md).
Keep the `publish` job waiting at the `workflow-delivery-v3-github-release`
Environment. Do not approve it until the release evidence covers the run's full
revision and original ZIP bytes. The publishing job receives the same preparation
artifact ID as observation and checks the originals before writing.

An earlier dry run or any other run cannot substitute for this evidence. If the
request is canceled, expires, or its revision or artifacts differ, stop; treat a
new run as a new binding under the product protocol. Do not approve a run with
unknown inputs or use recovery as a route to promote a dry-run ZIP.

### Portable NativeAOT preparation

The `dotnet/github-release-portable-aot-v1` recipe declares one project entry
point and a nonempty set of output IDs from the following roster. Each output
must use its corresponding archive kind.

| Output ID     | Format | Native runner      |
| ------------- | ------ | ------------------ |
| `linux-x64`   | tar.gz | `ubuntu-24.04`     |
| `linux-arm64` | tar.gz | `ubuntu-24.04-arm` |
| `win-x64`     | ZIP    | `windows-latest`   |
| `osx-x64`     | tar.gz | `macos-15-intel`   |
| `osx-arm64`   | tar.gz | `macos-15`         |

The release declaration specifies an asset prefix, executable stem, required
common payload paths, optional Linux payload paths, and optional expected
smoke exit code (default zero). Assets follow
`<prefix>-<SemVer2>-<RID>.<extension>`. Each runner publishes the committed
project for its native architecture using locked restore and the committed
SDK. It verifies the native executable format, packages the declared files in
stable order with fixed archive timestamps, compares clean extraction against
the staged payload, and runs the extracted executable in a scrubbed environment.
The publish invocation reports the actual MSBuild informational version and
Git commit, both of which must match the bound NBGV projection before any
archive is produced.

The read-only preparation workflow binds the revision and version before
product execution. Each declared output selects its native runner job. Those
jobs receive the same immutable control and plan artifacts, independently
verify the native version, and each return one original and its checks. The
join requires one artifact ID per declared output from that execution and
rejects artifacts from undeclared producers. It verifies run/attempt, subject,
output identity, check coverage, size and digest before observation. Official
portable preparation requires committed release notes. The GitHub Release
observer, native gate, tag conventions, per-asset upload and byte-exact readback
consume the resulting complete preparation.

For a partial live portable release, select `main` in a fresh live dispatch
with the original unit and destination. Specify `recovery-run-id` and
`recovery-artifact-id` from the original run's
`github-release-prepared-<run-id>-1` artifact. This route uses the current main
control and binds the original target to the completed first attempt of the
same-repository dispatch. It verifies the artifact's origin and transfer digest,
then checks the qualification and each original's size and SHA-256. The
complete declared set comes from the single retained preparation, with 45 days requested
retention. The observe and publish jobs both require the existing compatible
Release and tag, and the publisher uploads only the missing originals under
current Environment approval. If the original artifact is unavailable, the
[rebuild-based route](../design/release.md#recovery) can still recover an exact
same-revision set.

For this recipe, GitHub Release creation appends each original's SHA-256
digests to the prepared notes before any upload. Both channels compare that
body on observation and after the native gate. This commits to the whole set,
including an original GitHub has yet to receive. A fresh same-revision build
whose missing archive has changed sees a container conflict even when every
served archive is byte-exact. No existing release body or asset is rewritten.
The release body does not replace the required readback of each uploaded file.

Ordinary PR CI runs a dry-run-only executable fixture through this same
preparation workflow. Each smoke result applies to its runner and tested
artifact. This CI workflow exercises only preparation, with no destination
access or publication capability.

### Portable bundle preparation

`dotnet/github-release-portable-bundle-v1` uses the portable version plan,
one native producer per declared RID, archive names, digest-bound Release
body and complete original join described above. The bundle producer owns
different publish and clean-consumer checks. The current `dev-credential-bridge-v2`
declaration requires a Windows `win-x64` ZIP and a WSL 2 `linux-x64` tarball
with the same version and revision. The pair uses the Buddy channel and its
existing protected publish Environment. Earlier Windows-only bundle
declarations retain dry-run admission. Recovery from a prior Release artifact
remains exclusive to the NativeAOT recipe. The
[Windows Git qualification protocol](../../../../../public/app/dev-credential-bridge/docs/buddy-release-account-verification.md)
binds acceptance to the retained originals while the first live Buddy run
waits for Environment approval.

The declaration names the first project, three additional projects relative
to the product, its Windows and WSL packaging scripts and explicit
repository inputs. Selection evaluates each platform's four Release graphs,
their locks and references, and includes the Windows consumer probe. The Windows
[packager](../../../../../public/app/dev-credential-bridge/packaging/windows/package.ps1)
requires each locked publish to report the planned version, informational
version and revision. It retains the staged tree for comparison and writes
the single original in ordinal order with fixed ZIP timestamps.

Preparation checks the original against the stage, validates the
[installation layout](../../../../../public/app/dev-credential-bridge/docs/windows-bundle.md#manual-installation)
and consumes the clean extraction from outside the checkout. A fresh Python
environment uses locked dependencies without installing workspace packages.
The [probe](../../../../../public/app/dev-credential-bridge/python/verify_windows_bundle.py)
exercises Git helper discovery, NuGet handshake and authentication claims,
the packaged Python backend with its private keyring helper, and the wrapper's
child environment and exit status. Only synthetic identities, a disposable
provider and isolated configuration are used. A missing entry, failed
consumer, incomplete producer roster or changed archive fails qualification.
The [WSL stage script](../../../../../public/app/dev-credential-bridge/packaging/wsl/stage.ps1)
and Windows packager use the [shared Native AOT stage](../../../../../public/app/dev-credential-bridge/packaging/stage-native.ps1).
Both producers require four native executables without managed sidecars.
The Linux producer writes a sorted tarball with executable modes on the two
public commands and the private keyring and NuGet helpers. Its clean consumer
checks the extracted bytes, modes and startup of all four adapters. The hosted Linux check can run without
WSL interop. A Windows provider smoke in WSL 2 is separate evidence.
See the [WSL manual installation guide](../../../../../public/app/dev-credential-bridge/docs/wsl-bundle.md).
Real accounts, provider compatibility and live publishing require their own evidence.

### Observation and Publication

Observation reads `api.github.com` for `hcoona/three` with the job
`GITHUB_TOKEN` (read-only outside the publisher), and does not mutate state.
It has a 20-minute limit and a 2 MiB metadata limit, and it records the single
required check `release-identity`.

- If the tag exists, it must be a lightweight tag at the selected revision.
  Any other existing tag is a conflict and is never moved.
- If no release exists for the tag, every asset is absent. A missing tag is
  acceptable only then, because creation binds the tag to the selected
  revision. An existing release whose tag is missing is a conflict, even when
  its assets are exact, so it is neither satisfied nor extended.
- An existing release must not be a draft and its prerelease flag must match
  the channel. Its body must equal the notes and archive digests for a portable
  release, or the prepared notes for an Official installer release.
- Every listed asset must be one of the prepared names in the `uploaded`
  state, with the prepared size (or an allowed same-version sibling store
  archive name when observing a shared browser-store Official anchor). Another
  name is a conflict; another state is unknown.
- Each listed asset is downloaded and compared byte for byte with its original
  (WD-REL-009). Read-only downloads can follow storage redirects. Equal bytes
  are exact; other bytes are a conflict.

Unavailable or contradictory facts are unknown and permit no mutation.

Only the `publish` job receives the destination Environment and
`contents: write` on its job `GITHUB_TOKEN`; no other credential is used.
It refreshes the complete observation and refuses to enlarge the reviewed
writes. The observation transfers container presence, not a numeric release
ID. The publisher obtains its own ID from this refresh or its own create
response; a later job cannot reuse it. When the release is absent, it creates it once at the selected
revision, which also creates the tag. Then it uploads each missing asset,
installer first. A failed or ambiguous create or upload stops all further
writes. Existing exact assets are retained, and different assets are never
replaced or deleted. Create and upload requests do not follow redirects.
There is no automatic resend, rerun recovery or compensation.

The separate no-write `verify-result` job observes again and downloads every
asset. An identical existing release is satisfied without writes. A conflict
is unsatisfied, and missing or unknown state blocks completion. The repository
does not enable GitHub immutable releases, so retention after completion
relies on the release and asset non-overwrite behavior above.

Rebuilding the same revision is not guaranteed to reproduce identical
installer or ZIP bytes. After a partial publication, a fresh request whose
rebuilt bytes differ observes a conflict instead of completing the subset.
This fail-closed behavior is accepted: the existing assets are never
overwritten, and the owner decides the next step.

### Caller

The caller uses the read-only preparation workflow for each recipe. It then
runs `observe`, gated `publish` and `verify-result` on Linux. Control,
preparation and originals move between jobs by same-run artifact ID with the
native digest check.
`job-inputs github-release receive <phase>` binds the received preparation's
subject to the request. One concurrency group per unit serializes both
channels through verification, because they share one product version stream.
Dry run
runs preparation and observation, enters no write gate and never invokes the
create or upload endpoints.

Changes follow the [shared review core](../design/release.md#release-integration-review).
Controlled scenario tests cover preparation with a controlled Windows
toolchain, observation, publication order, non-overwrite and caller steps.
The Windows `GitHub Release native preparation (Windows)` CI job runs the
`GithubReleaseNativePreparation` tests: real preparation of these units on
`windows-latest`, including the ImageOcclusionEditor build, ISCC, silent install
and portable extraction, Entra CLI ZIP qualification and the Windows Bridge
part. The Linux native preparation job checks the WSL Bridge part when the
same preparation scope is selected. Both jobs retain the originals and
diagnostics as CI evidence.
The job runs in full validation and when either compared revision supplies a
changed preparation input. The scope reader takes entry projects and recipe
definitions from each revision's committed release declarations. MSBuild
supplies source, reference, import and publish-item inputs for the supported
Release/RID variants. Each query first checks the native restore graph for
committed locks and distinct, unlinked restore output directories inside the
variant's external scratch. It then restores its entry project in locked mode
with the repository's normal NuGet audit. Bridge evaluates the four projects
using each endpoint's own consumer declaration and repository NuGet
configuration. Both versions use the explicit Windows RID for the ZIP.
For WSL, historical `dev-credential-bridge-v1` uses a framework-dependent,
RID-less graph. The v2 consumer uses an explicit, self-contained
`linux-x64` graph. The v2 projects enable Native AOT for both RIDs.
Entra uses its declared Windows
runtime and the repository NuGet configuration for a Release restore. Its
version query and publish use the same Release configuration. ImageOcclusionEditor
uses the explicit Windows RID from its publish command and evaluates the
framework in the requested configuration for both publish and the installer.
Portable recipes set the recipe's RID, NativeAOT, self-contained and version-base
properties. The graph requires restore assets from the same variant's external
state.

The graph compares native copy metadata case-insensitively and includes files
copied from evaluated `ResolvedFileToPublish` items. A repository target that
adds files during publish needs a supported native adapter. The graph rejects
unsupported effective repository targets before resolving scope. For native
targets from the SDK and locked packages, the scope reader relies on their
evaluated inputs and the recipe's explicit committed inputs. NBGV supplies the
effective version inputs for each build and the recipe's direct version
projection. Each recipe contributes its scripts and explicit assets,
including the Entra Windows README, notices, profile and shared licenses,
ImageOcclusionEditor's installer and editor inputs, and the portable recipes'
payloads and Linux payloads.

The job also consumes the shared workflow and toolchain inputs, Workflow
Delivery control, and the suite's source and native build resources, including
embedded fixtures. Scope retains the consuming endpoint for added, removed
and renamed inputs. Missing or unsupported required recipe inputs fail scope
selection. Validate requires the job's result. Neither proves live GitHub
behavior or the Environments' configuration.

### GitHub Release Destination Completion

The MLD's [post-publication completion](../design/release.md#post-publication-completion)
contract applies when GitHub Release is the primary destination.

Buddy prereleases and Official releases require a lightweight tag at the
selected revision and one non-draft Release with the expected prerelease flag.
Portable releases in both channels require a body matching the digest-bound
notes. Official Windows releases require a body matching the prepared notes
when present. The uploaded asset set must
match the qualified preparation, including the size and the bytes served for
each asset. The installer recipe supplies an installer and a portable ZIP; the
Entra CLI recipe supplies two ZIPs and their checksum sidecars. The portable NativeAOT
recipe supplies one archive per declared target.
