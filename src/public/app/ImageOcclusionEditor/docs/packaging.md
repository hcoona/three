# Publish and Installer Responsibilities

Project maintainers use this record to locate the existing packaging stages.
The scripts and project file own executable settings; these observations are
not a release-channel selection or a new support commitment. The
[GitHub Release integration contract](../../../../private/app/workflow-delivery/docs/integration/github-release.md)
runs these scripts once on Windows to prepare the released installer and
portable ZIP.

[Publish-ImageOcclusionEditor.ps1](../script/Publish-ImageOcclusionEditor.ps1)
publishes into `out/ImageOcclusionEditor/<Configuration>/<TargetFramework>/<RuntimeIdentifier>/`.
It selects locked restore when the package lock exists and invokes CycloneDX
for an SBOM after publishing. It copies `README.md`, `CHANGELOG.md`, `LICENSE`,
`LICENSE.GPL3.txt`, `LICENSE.MIT.txt`, and `THIRD-PARTY-NOTICES.TXT` to the
publish root. The portable ZIP uses that root, and the installer consumes the
same staged files. Missing source documents fail publishing. Its parameters and
error handling remain the executable contract.

[Build-InnoInstaller.ps1](../script/Build-InnoInstaller.ps1) consumes the existing
publish output, stages the Inno Setup inputs, and invokes ISCC. It does not run
`dotnet publish`. Its output-root parameters determine the consumed paths.

[The WinUI project](../ImageOcclusionEditorWinUI3/ImageOcclusionEditorWinUI3.csproj)
owns the Windows target, RID, self-contained and NativeAOT settings and retained
trim-warning policy. These settings alone do not prove compatibility, successful
publishing or an accepted release matrix. The existing [README](../README.md)
and license/notice files retain their user and attribution interfaces.

This routing preserves the distinct publish, installer and project-setting
observations from the [publish digest][publish], [installer digest][installer]
and [project digest][project] at the accepted repository baseline. The scripts
describe the earlier baseline; the scripts are the current source of packaging behavior.

## Run the Windows Bridge Scenarios

Use an interactive Windows x64 desktop with the repository's pinned .NET SDK
and the WebView2 runtime. Run these commands from the repository root.

```powershell
$project = "tests/public/app/ImageOcclusionEditor.NativeScenarios/ImageOcclusionEditor.NativeScenarios.csproj"
dotnet restore $project --locked-mode
dotnet run --project $project --no-restore -c Release
```

The scenarios use temporary PNG fixtures, a controlled editor document, and a
separate WebView2 profile. They verify argument round trips, selected-image
access, and native save message delivery after a fragment change. The
executable returns a nonzero exit code on failure or timeout.

## Refresh Third-Party Notices

Both packages include the checked-in [third-party notices](../THIRD-PARTY-NOTICES.TXT).
After a change to the editor's
locked NuGet dependencies, regenerate the full notice from the repository root
and review the diff alongside the dependency change. The generator uses locked
restore and CycloneDX for the NuGet inventory. It identifies PNGCS as a library
maintained in this repository and includes the upstream notices from the
resolved PNGCS package.

```powershell
dotnet tool restore
pwsh -NoLogo -NoProfile -NonInteractive -File src/public/app/ImageOcclusionEditor/script/New-ThirdPartyNotices.ps1
```

For `svgedit` upgrades, Renovate refreshes the pinned SHA-512 integrity value
and regenerates the SVG-Edit section in the same pull request. This operation
reads the license and attribution from the integrity-verified npm package and
leaves the NuGet inventory untouched. These upgrades require a manual merge.
Review the attribution diff before merging.

[publish]: https://github.com/hcoona/three/blob/b673ee27aab8553a4ee259bcaca87a197178463c/docs/wiki/sources/2026-04-21-image-occlusion-editor-dotnet-publish-script.md
[installer]: https://github.com/hcoona/three/blob/b673ee27aab8553a4ee259bcaca87a197178463c/docs/wiki/sources/2026-04-21-image-occlusion-editor-inno-installer-script.md
[project]: https://github.com/hcoona/three/blob/b673ee27aab8553a4ee259bcaca87a197178463c/docs/wiki/sources/2026-04-21-image-occlusion-editor-winui3-csproj.md

## Verify package documents

On Windows, run the normal publish and installer scripts, then create the
portable ZIP from the publish directory. Extract the ZIP and install the setup
into a fresh directory. Compare the six files listed above at the root of each
package with the source files (for example, using `Get-FileHash`), and open the
README links from each package. The existing release qualification checks the
installer and portable executable/editor paths; it does not check document
parity. A local staging check alone does not establish that a Windows installer
was built or installed successfully.
