# From the wire to the first lookup

[EditableChunk](../../specs/EditableChunk.tla) models what a
[caller](../04-contracts/chunks.md) may observe. The
[oracle](../../verification/ChunkOracle.tla) adds a queue and two
positions on the wire. `Start` includes `Init`. `Refines` checks
every change of the abstract view, not only the last observation.

| Step | Concrete meaning |
| --- | --- |
| `Prepare` | On an unmarked carrier queue the caller's chunk, or use `CopyChunksFirst` on an existing input. The safe copy reaches `CloneChunk`; copying nothing does not. |
| `Encode` | `WriteRow` initializes the writer. `WriteFirstChunks` visits both permitted groups around the optional palette. `shouldWrite` must honor the ordering constraint. Group choice and compression do not change the view. |
| `Close` → `Finish` | Only successful `PngWriter.End` seals the output. The caller waits for this, not a partial stream. No recovery or atomic file replacement is implied. |
| `Inspect` → `Lookup` | `GetChunksList` reads through the first IDAT header. `Factory` uses the registered type and calls `ParseFromRaw`. Sample before any row and after each row. Reading the last row also exposes trailing chunks. |

The editor returns after `End` without calling `Dispose` on the writer.
Snapshot that file before disposal. It must already contain the complete
image, including IEND, and remain unchanged through reopening.

The concrete test uses a 2×2 RGBA carrier. Mode 0 queues on clean
input; modes 1 and 2 copy safe metadata or nothing from independent
input. Payloads 1 and 2 are distinct UTF-8 strings, 0 is absence.
The two wire slots encode the marker before and after image data;
the last three fields are typed lookups. Map the actual bytes and
strings back to symbols. If two labels use the same example, one
symbol will be missing even if all nine cases ran. Separate encodings
need not have identical compression or order unrelated chunks alike.

The bounded driver assumes successful calls and weak fairness of
`Step` for `Complete`. It must reach all nine final observations. The
client can stop at the first lookup; that prefix must already agree.
This does not prove termination for arbitrary streams or validate
malformed images. The [checks](../06-acceptance/chunks.md#png-002)
keep the byte and type observations separate.
