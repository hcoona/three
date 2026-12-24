# Custom chunk acceptance

## PNG-002

Refines [PNG-002](../03-requirements/chunks.md#png-002) via [GetChunksList](../../src/PngReader.cs): the [consumer](../../tests/fixtures/Overlay.cs.in) uses a [registered type](../../src/Chunks/PngChunk.cs) to read what the [writer](../../src/PngWriter.cs) and [queue](../../src/Chunks/ChunksListForWrite.cs) placed before IDAT, including the [safe copy](../../src/Chunks/ChunkHelper.cs). Compare [each prefix](../../verification/chunks.json) with the [oracle](../../verification/ChunkOracle.tla) under the [mapping](../05-design/chunks.md).
TLA+: [Lookup](../../specs/EditableChunk.tla) → [Refines](../../verification/ChunkOracle.cfg)

Run the [installed clients and model checks](../../tests/README.md).
For all nine combinations check the file captured at `End` against the
one read after disposal. Writing IEND only on disposal must fail even
when the later file is valid. Check both rows, exact chunk count, side of
image data, UTF-8 bytes, CRC and all three typed observations. Also
close a fresh reader before reading any pixels and use the returned
value. Compare with the same table that TLC must emit completely. Using the
same SVG for both payloads must fail, even with both case IDs present.

`LateChunk` can recover the payload after the last row but misses
the first lookup. `OpaqueChunk` has correct bytes but no typed
result. `CopyDespiteNone` supplies an unwanted overlay. All three
must violate `Refines` on the first lookup, not fail during setup.
