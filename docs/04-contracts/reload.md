# Configuration reload boundaries

The [repository index](../README.md#repository-guarantees) owns the
[RELOAD-001](../03-requirements/reload.md#reload-001) interoperability check.
The [file provider](../../libraries/WebHdfs.Extensions.FileProviders/docs/README.md)
and [options subscriber](../../libraries/MicrosoftExtensions.Options.DedupChangeExtensions/docs/README.md)
participate without a production dependency on each other. Their
participation does not put them in a group. A separately registered
[joint contract](../03-requirements/joint-contracts.md#joint-001) would
reference their Component IDs, not take ownership of either project.

| Boundary | Assumption and obligation |
| --- | --- |
| Writer | Atomically change one regular file at `/app/a` up to twice. Each revision has a distinguishable signature. An open returns one complete revision. |
| Provider | `Watch("a")` captures a baseline. A failed poll leaves it intact. A successful difference latches the token once before delivery. With no baseline, the first successful poll latches. Metadata is not a lease on later bytes. |
| Monitor | The stock .NET 11 `OptionsMonitor` obtains the next token before refreshing the default instance. The factory looks up and opens the live file. Only after the current consumer returns may the next token drive a new refresh. |
| Subscriber | Start at A. Compare the immutable value at each serial admission with the preceding sample. Only a difference owes a callback. Observe its argument at entry; do not read the monitor again to reconstruct it. |

The check uses a trusted in-process transport, not a cluster. It includes
a transient polling failure and a failed successor baseline once both
writes are visible. It excludes failed payload reads, disappearing files,
disposal races, arbitrary graphs, concurrent admissions and intermediate
writes indistinguishable to the watcher. A metadata error is not an
empty configuration. No component promises to retry a failed consumer.
