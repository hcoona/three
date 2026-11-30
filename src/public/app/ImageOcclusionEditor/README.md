# Image Occlusion Editor

Image Occlusion Editor is a Windows application for editing image occlusions for
SuperMemo. It uses a WinUI 3 window and an SVG editor to draw an overlay over a
background image. The overlay is saved as a PNG with embedded SVG data so it can
be edited again.

## Get the application

See the [hcoona/three releases](https://github.com/hcoona/three/releases) for
available Image Occlusion Editor releases and their Windows x64 installer or
portable ZIP. Prereleases may be listed separately. Extract the portable ZIP
before running the application.

## Use the editor

Launch the executable with two existing image paths, for example:

```powershell
.\ImageOcclusionEditor.exe "C:\images\background.png" "C:\images\occlusion.png"
```

The background must be a PNG; the occlusion should be a PNG. The editor loads
any embedded SVG from the occlusion image. Draw or edit the overlay, then use:

- **Save** (Ctrl+Shift+S) to write the occlusion PNG and continue editing.
- **Save & Exit** (Ctrl+S) to write the occlusion PNG and close the editor.
- **Cancel** (Esc) to close without saving the current changes.

Saving replaces the supplied occlusion file. Reopen it with the same background
to edit the embedded SVG. The application requires both paths at startup; it
does not provide a file picker for choosing them.

## Templates

The legacy SuperMemo template text files are available in the
[repository](https://github.com/hcoona/three/tree/main/src/public/app/ImageOcclusionEditor/Resources).
The installer also includes them in its `Templates` folder. Copy a template's
text, paste it into SuperMemo, save it using Alt+F10 > Template > Save as
Template, and apply it to occlusion items with Ctrl+Shift+M.

## Licenses and credits

Image Occlusion Editor is distributed under GPL-3.0-or-later; see [LICENSE](LICENSE)
and [LICENSE.GPL3.txt](LICENSE.GPL3.txt). Parts derive from the SuperMemo
Community's MIT-licensed ImageOcclusionEditor; see [LICENSE.MIT.txt](LICENSE.MIT.txt)
and in-file attribution. Dependency licenses and notices are in
[THIRD-PARTY-NOTICES.TXT](THIRD-PARTY-NOTICES.TXT).

The project also acknowledges [SVG-Edit](https://github.com/SVG-Edit/svgedit),
[vvvv SVG](https://github.com/vvvv/SVG),
[FileSignatures](https://github.com/neilharvey/FileSignatures), and
[Image Occlusion Enhanced](https://github.com/glutanimate/image-occlusion-enhanced).
See the [changelog](CHANGELOG.md) for release changes and the
[packaging guide](https://github.com/hcoona/three/blob/main/src/public/app/ImageOcclusionEditor/docs/packaging.md)
for maintainer instructions.
