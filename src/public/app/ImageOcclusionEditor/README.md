# Image Occlusion Editor

_Image Occlusion Editor_ is companion software to _SuperMemo_. It is meant as an **alternative** to the **built-in Image Occlusion** template, with the advantage of supporting multiple screen resolutions.

![warning](https://github.com/supermemo/ImageOcclusionEditor/raw/master/Resources/warning_24.png) This software works in tandem with **SuperMemo Assistant**, found [on this same GitHub profile](https://github.com/supermemo/SuperMemoAssistant)

## Table of Content

- [Image Occlusion Editor](#image-occlusion-editor)
    - [Table of Content](#table-of-content)
    - [Screenshots](#screenshots)
    - [Downloads](#downloads)
    - [Information](#information)
    - [Demonstration video](#demonstration-video)
    - [Additional Templates](#additional-templates)
    - [Configuration (Optional)](#configuration-optional)
    - [Special thanks, Credits, Licenses](#special-thanks-credits-licenses)

## Screenshots

|                                                          Occlusion Editor                                                           |                                                Occlusion in SuperMemo                                                 |
| :---------------------------------------------------------------------------------------------------------------------------------: | :-------------------------------------------------------------------------------------------------------------------: |
| ![v1.0 screenshot](https://raw.githubusercontent.com/SuperMemo/ImageOcclusionEditor/master/Resources/ImageOcclusionEditor-v1.0.png) | ![SuperMemo element window](https://github.com/supermemo/ImageOcclusionEditor/raw/master/Resources/ElementWindow.png) |

### Downloads

[**All releases**](https://github.com/supermemo/ImageOcclusionEditor/releases)

[**Latest version (installer)**](https://github.com/supermemo/ImageOcclusionEditor/releases/download/1.0/ImageOcclusionEditor_v1.0_Setup.msi)

### Information

**Usage**: `ImageOcclusionEditor.exe <BackgroundFile> <OcclusionFile>`

**Editing occlusions**: The SVG code is embedded inside the PNG Occlusion file, enabling edition of existing occlusions. Simply open them again with Image Occlusion Editing like you normally would.

### Demonstration video

[![Image Occlusion Editor Demonstration](https://img.youtube.com/vi/BJ1ZAYSGJ4M/0.jpg)](https://youtu.be/BJ1ZAYSGJ4M)

### Additional Templates

|                                             Occlusion + 1 HTML                                             |                                              Occlusion + 2 HTML                                              |
| :--------------------------------------------------------------------------------------------------------: | :----------------------------------------------------------------------------------------------------------: |
| [Download link](https://github.com/supermemo/ImageOcclusionEditor/raw/master/Resources/Template_IIOT.txt)  |  [Download link](https://github.com/supermemo/ImageOcclusionEditor/raw/master/Resources/Template_IIOTT.txt)  |
| ![Template_IIOT](https://github.com/supermemo/ImageOcclusionEditor/raw/master/Resources/Template_IIOT.png) | ![Template_IIOTT](https://github.com/supermemo/ImageOcclusionEditor/raw/master/Resources/Template_IIOTT.png) |

**How to** apply:

1. Copy the template in your Clipboard (Ctrl+C)
2. Open SuperMemo
3. Paste (Ctrl+V) the template
4. Save as Template (Alt+F10 > Template > Save as Template)
5. Apply the template (Ctrl+Shift+M) to your Occlusion Items

### Configuration (Optional)

In **ImageOcclusionEditor.exe.config**:

```xml
<setting name="StrokeColor" serializeAs="String">
    <value>2D2D2D</value>
</setting>
<setting name="StrokeWidth" serializeAs="String">
    <value>2</value>
</setting>
<setting name="FillColor" serializeAs="String">
    <value>FFEBA2</value>
</setting>
```

- **StrokeColor**: Default occlusion border color
- **StrokeWidth**: Default occlusion border width
- **FillColor**: Default occlusion background color

### Special thanks, Credits, Licenses

This repository currently distributes ImageOcclusionEditorWinUI3 under the GPL-3.0-or-later license. Some files contain code derived from the original ImageOcclusionEditor by the SuperMemo Community (MIT). Attribution is preserved in-file and below.

Credits and acknowledgements (non-exhaustive):

- SuperMemo Community — authors of ImageOcclusionEditor (MIT), from which parts of this project are derived.

Additional acknowledgements (legacy and related work):

- The people of the _SVG-Edit_ group for their [SVG editor](https://github.com/SVG-Edit/svgedit) (central piece of ImageOcclusionEditor)
- The people of the _vvvv_ group for their [SVG library](https://github.com/vvvv/SVG)
- _Neil Harvey_ for his [FileSignature library](https://github.com/neilharvey/FileSignatures)
- _Aristotelis P._ and predecessors for [the original idea](https://github.com/glutanimate/image-occlusion-enhanced), and years of using their Occlusion Addon in the past

Licensing and notices:

- Project license: see `LICENSE` and `LICENSE.GPL3.txt` (GPL-3.0-or-later).
- Attribution for derived MIT code: see `LICENSE.MIT.txt` and in-file notices.
- Dependency licenses and attribution: see [third-party notices](THIRD-PARTY-NOTICES.TXT).

If you believe a required notice is missing or incomplete, please open an issue so we can correct it.

## Packaging Maintenance

See [publish and installer responsibilities](docs/packaging.md) for the existing
script boundaries, and [refresh third-party notices](docs/packaging.md#refresh-third-party-notices)
for dependency updates.

## Release

This repository releases the editor as the `image-occlusion-editor` release unit
([declaration](workflow-delivery.release-unit.yml)) through the
[Workflow Delivery GitHub Release caller](../../../../.github/workflows/workflow-delivery-v3-github-release.yml).
Each release carries the Inno Setup installer
`ImageOcclusionEditor-<version>-win-x64-setup.exe` and the portable
`ImageOcclusionEditor-<version>-win-x64-portable.zip`. The NBGV version comes
from [version.json](version.json). Buddy releases are GitHub prereleases under
the tag `buddy/image-occlusion-editor/v<version>`; Official releases come only
from `main`, under the tag `release/image-occlusion-editor/v<version>`. The
[GitHub Release integration contract](../../../private/app/workflow-delivery/docs/integration/github-release.md)
owns the build, qualification and publication conditions.
