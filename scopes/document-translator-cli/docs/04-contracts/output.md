# Observing a document commit

For [DOC-001](../03-requirements/baseline.md#doc-001), the destination
starts absent or containing earlier bytes. Private writes and flushes
must not change that observation. The commit replaces the destination
with the whole result, never by truncating the previous file in place.
A failed attempt must leave the destination absent or unchanged.

[OutputOracle](../../verification/OutputOracle.tla) restricts the
[protocol](../../specs/OutputCommit.tla) to ten reproducible invocations.
It checks that each step is an allowed step or stutter and records
input, original state, force flag, [exit code](../05-design/baseline.md)
and final state. The application must independently produce these
observations for every input.

| Input | Realization | Model path |
| --- | --- | --- |
| Protected Markdown | A fenced code block with BOM and CRLF has no translatable segments. | If replacement is allowed, copy and flush privately, then commit. |
| Invalid UTF-8 | Reject before sending any prose. | Reject without publication. |
| Blocked parent | A regular file occupies the required output directory. The target must be absent. | Preflight fails with a file I/O error. |

Both force settings apply. An existing destination without force is
always a validation failure. With a previous file, keep a hard link to
the old bytes: even a successful replacement must not mutate that file.
This distinguishes in-place writes with identical final bytes. It is not
a proof of atomicity under arbitrary scheduling, interruption or power
loss. Cancellation and late move failures remain separate native cases.
