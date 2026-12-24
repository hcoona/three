# Registered PNG chunks

Basis: [Custom chunks](https://github.com/hcoona/three/blob/42e9433b017d209164dff8586d3a7ac690f5b327/src/public/lib/Hjg.Pngcs/README.md#features), [copy policies](https://github.com/hcoona/three/blob/42e9433b017d209164dff8586d3a7ac690f5b327/src/public/lib/Hjg.Pngcs/Chunks/ChunkCopyBehaviour.cs), [early lookup](https://github.com/hcoona/three/blob/42e9433b017d209164dff8586d3a7ac690f5b327/src/public/lib/Hjg.Pngcs/PngReader.cs#L569-L581) and the editor's [reopen operation](https://github.com/hcoona/three/blob/42e9433b017d209164dff8586d3a7ac690f5b327/src/public/app/ImageOcclusionEditor/README.md#use-the-editor). These are inherited interfaces.

The editor illustrates the existing API. This is not a new format or a
decision on [replacement](https://github.com/hcoona/three/issues/1821).

## PNG-002

A caller registers a single custom chunk with a factory and requires it
before image data. After a successful write, a fresh reader must return
that typed value **before the first row**. Reading the pixels must not
change it. A missing chunk must remain absent. A visible image with only
a late or unreadable overlay is not an editable round trip.

Use a non-interlaced image and payloads within the reader's load policy.
Queue before writing rows. For a second writer copying metadata, retain
a safe-to-copy chunk with `COPY_ALL_SAFE`, omit it with `COPY_NONE`.
Neither operation may change the samples. See the [interface](../04-contracts/chunks.md).
