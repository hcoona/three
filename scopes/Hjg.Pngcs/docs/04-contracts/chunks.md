# Reading a custom chunk before pixels

[PNG-002](../03-requirements/chunks.md#png-002) covers a caller that
uses [FactoryRegister](../../src/Chunks/PngChunk.cs) with a delegate.
Register once before reading, with no concurrent registry changes. In
the editor, [startup](https://github.com/hcoona/three/blob/42e9433b017d209164dff8586d3a7ac690f5b327/src/public/app/ImageOcclusionEditor/ImageOcclusionEditorWinUI3/App.xaml.cs#L95-L96)
registers [PngChunkSVGI](https://github.com/hcoona/three/blob/42e9433b017d209164dff8586d3a7ac690f5b327/src/public/app/ImageOcclusionEditor/ImageOcclusionEditorWinUI3/PngChunkSVGI.cs).
Its private `svGi` chunk holds the UTF-8 bytes of an SVG string.

- [WriteSvgToChunk](https://github.com/hcoona/three/blob/42e9433b017d209164dff8586d3a7ac690f5b327/src/public/app/ImageOcclusionEditor/ImageOcclusionEditorWinUI3/Services/OcclusionFileService.cs#L165-L204)
  starts from a freshly rendered PNG without an overlay, queues the
  chunk with `Priority` set and writes rows in order. The chunk's
  `BEFORE_IDAT` constraint matters even without priority. A separate
  library client can copy this chunk because the final **lowercase**
  `i` means safe to copy, as [IsSafeToCopy](../../src/Chunks/ChunkHelper.cs)
  specifies, despite the reversed comment in the editor source.
- [GetSvgOverlay](https://github.com/hcoona/three/blob/42e9433b017d209164dff8586d3a7ac690f5b327/src/public/app/ImageOcclusionEditor/ImageOcclusionEditorWinUI3/Services/OcclusionFileService.cs#L85-L112)
  calls `GetChunksList().GetById1`, closes the reader and takes the
  string from the typed result. It never drains the rows. A late
  chunk might be visible to a different caller after the last row.
  A missing chunk returns null at the library boundary.
- Successful encoding alone says nothing about reader admission.
  The default reader skips an ancillary chunk at or above 2 MiB,
  even when the payload's character count is lower. Other metadata
  limits also apply. [The editor mismatch](https://github.com/hcoona/three/issues/2672)
  remains open at that boundary. A skipped chunk is not an empty
  overlay. This check does not change the limits or qualify the UI.
