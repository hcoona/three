# From a file to a committed release

[Program](../../src/Program.cs) parses the batch, selects one origin and
copies each input into a private snapshot before processing it. The
[package reader](../../src/DebianControl.cs) derives the global pool path
from its Debian identity. The [catalog](../../src/RepositoryCatalog.cs)
checks identity across the suite, then attempts insertion **in every
requested slot**. An identical entry elsewhere is not a reason to stop.

[Publisher](../../src/Publisher.cs) authenticates the base and loads both
forms of each index. It stages the package, then new plain and gzip indexes.
A reused reference has already been read and verified against the base.
Only an applied conditional write of the signed release changes the
public catalog. Retain the pool object on a lost race; use a new catalog
and the new validator on the next attempt. A lost reply can leave a real
commit. A fresh invocation checks stored archive bytes even when the
catalog already contains the request.

## Six-call projection

[HistoryTests](../../tests/AptRepositoryPublisher.Tests/HistoryTests.cs) exercises the production batch
and SDK through a test-only transport. It records applied pointer writes
**before** the reply can be lost. Calls are nested synchronously at the
first attempted replacement, not arbitrary parallel threads. The outer
request cannot be resolved while the inner one is running. A request's
return code is observed separately from the commit. All other wire
operations stutter at the [public boundary](../04-contracts/publishing.md).

1. Publish A (`all`) to stable/main and pin the release.
2. Start B (amd64) for stable/contrib. Before it commits, call 3 adds
   **the same A** to stable/contrib. Call 2's stale condition must fail;
   its retry must include both A and B.
3. Call 4 adds A to testing/main and loses the reply. Observe the
   successful reread before the caller returns and pin the testing view.
4. Call 5 adds B to testing/contrib. Call 6 replays A in stable/contrib
   without another commit.

At each commit and pin keep a copy of the actual signed bytes and the
objects available then. Verify every view against that snapshot and
again against the final store. Map the archive name, version, architecture
and digest back to A or B. Sort only within each index; keep duplicate
entries visible. The slots in order are main/amd64, main/arm64,
contrib/amd64 and contrib/arm64.

The native test requires the entire observed event list to equal
[history.json](../../verification/history.json). The [replay](../../verification/HistoryReplay.tla)
independently reconstructs state from that same list. Check the original
`AptRepository!Spec` and the particular actor's `Publish`, `Confirm` or
`Observe` action. Require a visible effect for each named event and a
complete terminal acknowledgment set. This is a finite correspondence
check for these inputs, not a proof about arbitrary traces.

## Deadline and progress

[Batch](../../specs/Batch.tla) projects the deadline test onto three
ordered inputs in one native slot. The first is already present.
Two failed pool submissions represent repeated failure before the
second input commits. Expiry returns failure without reaching the
third. A separate caller reruns the batch against a healthy origin.
Only adding a new version changes the catalog. The cursor can advance
only after confirmation, including replay of the first version.

Weak fairness covers the modeled deadline, external rerun and healthy
steps, not a guarantee that a user will retry. This case has no pending
release PUT at expiry. In general a timeout does not retract an outstanding
write; the [origin model](../../specs/AptPublication.tla) covers delayed
writes and restarts. Keep progress under loss-free scheduling separate
from safety under arbitrary message loss.
