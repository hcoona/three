# From watch to subscriber

[RELOAD-001](../03-requirements/reload.md#reload-001) composes two
packages in a [consumer](../../tests/fixtures/Reload.cs.in). The consumer
is a .NET 11 fixture, not another product. The package interfaces and
their production dependencies stay separate.

## Why the order matters

A latched change token is spent. If a service opens the file, then starts
its next watch, a writer can replace the file in between. The new baseline
already includes that write. All subsequent polls can legitimately report
no change, leaving the service stuck on the old value.

In the tested monitor, obtain the successor **before** reading. Activate
its callback after processing the current sample. A write before the new
baseline is included in the live open. A later write changes the signature
of the successor, even if no callback is registered yet. The open might
already include that write, so the extra refresh need not cause an extra
subscriber call. This relies on the [stated boundaries](../04-contracts/reload.md),
not on a one-to-one correspondence between writes and callbacks.

## Refinement

[ConfigReload](../../specs/ConfigReload.tla) observes only publications,
live opens and entries to the deduplicated listener. A new open cannot
overtake an owed callback. The writer may stop at any time. Weak fairness
applies to necessary reads and owed callbacks, not redundant refreshes.

[ReloadProtocol](../../specs/ReloadProtocol.tla) instantiates the existing
[watch](../../libraries/WebHdfs.Extensions.FileProviders/specs/PollingChangeToken.tla)
and [serial options](../../libraries/MicrosoftExtensions.Options.DedupChangeExtensions/specs/SerialOracle.tla)
specifications. The following projection hides the monitor's private steps.

| Concrete boundary | Component operation | Service view |
| --- | --- | --- |
| Register on a stable file, starting at A | Initial active watch, then `Bind`; default snapshot subscription | Empty histories |
| Replace the inode or append to the file | `SameMtimeSameSizeFileSwap` or `ModifyChildInPlace` | `Publish` records B or A respectively |
| Poll, latch and deliver | [PollIfDue](../../libraries/WebHdfs.Extensions.FileProviders/src/PollingFileChangeToken.cs), then one callback | Stutter, including on transport failure |
| Request a successor and get file metadata | `FileOptions.GetChangeToken` calls [Watch](../../libraries/WebHdfs.Extensions.FileProviders/src/WebHdfsFileProvider.cs); the factory calls `GetFileInfo` | Stutter; neither operation commits a read |
| Capture immutable response bytes at [CreateReadStream](../../libraries/WebHdfs.Extensions.FileProviders/src/WebHdfsFileInfo.cs) | `Read` admits the decoded value with its revision | `Open` samples the revision visible at that instant |
| Dispatch the sample | [OnChangeDedup](../../libraries/MicrosoftExtensions.Options.DedupChangeExtensions/src/OptionsDedupChangeExtensions.cs) compares the snapshot; `Enter` records an actual listener entry | `Notify` for a difference, otherwise stutter |
| Resume polling | Register the successor callback | Stutter |

The packet and option values are immutable and no other admission overlaps
the factory. Thus the model can place admission at the live open, even
when a writer runs before the real listener. The snapshot policy ignores
object identity; all post-registration objects use the same abstract
label. The two-token model covers both firings. After the second firing
the runtime obtains a third baseline, but no more writes or faults are
allowed, so this adds no watch transition in the projection.

A poll can fail once. The successor's baseline may also fail once, but
only after the last write. The next successful poll then latches even
with unchanged metadata. With finitely many writes and faults and one
serial monitor, weak fairness of `Step` requires an enabled internal
transition eventually to advance. `Settles` checks that the last revision
is sampled and no call stays owed. `Converges` checks what the subscriber
sees. A real timeout signals a failed experiment; it is not a proof of
fairness or a bound on production latency.

## Replay in both directions

[ReloadOracle](../../verification/ReloadOracle.tla) predicts a full
component trace for each input. Separately, [ReloadEdges](../../verification/ReloadEdges.tla)
records allowed transitions directly from the service specification.
The client receives neither set of outputs. Replay its events from empty
histories: keep each write and notification, and pair each open with its
subsequent raw monitor argument. Place the pair at the open, even if the
writer intervened. Do not infer a sample from a write or a file length.

The first view detects an unexpected rearm or request. The second asks
whether the observed service steps were legal and whether the monitor
and subscriber had caught up at the observation boundary. Both must pass.
A late baseline can violate the protocol without changing the visible
value in that particular schedule.
