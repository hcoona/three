# Publisher acceptance

## APT-001

Refines [APT-001](../03-requirements/publishing.md#apt-001) via [PublishAsync](../../src/Publisher.cs): an applied conditional write adds to the target [catalog](../../src/RepositoryCatalog.cs); the [observed events](../../tests/AptRepositoryPublisher.Tests/HistoryTests.cs) must match the [replayed history](../../verification/history.json), including every caller's success.
TLA+: [Publish](../../specs/AptRepository.tla) → [Spec](../../verification/HistoryReplay.cfg)

Compare the [six calls](../05-design/publishing.md#six-call-projection)
with the [model checks](../../tests/test_apt_models.py). Expect 14 states,
five commits, six confirmations and two pins. Reject a missing commit,
a lost prior entry, a bad pin, the wrong actor and a truncated ending.
In a disposable copy return unchanged from `Include` when the pool key
exists anywhere in the suite. Call 3 would succeed without adding A to
contrib; the [regression](https://github.com/hcoona/three/issues/2608)
must detect it. Retain the [origin searches and controls](../../verification/README.md).

## APT-002

Refines [APT-002](../03-requirements/publishing.md#apt-002) via [PoolVersion](../../src/DebianControl.cs): choose one key per name, equivalent version and architecture; [create or verify](../../src/Publisher.cs) the bytes at that key, including after an interruption.
TLA+: [PutPackage](../../specs/AptPublication.tla) → [ConflictJustified](../../verification/IdentityConflict.cfg)

Compare [version pairs](../../tests/AptRepositoryPublisher.Tests/PackageVersionTests.cs) with
`dpkg --compare-versions`. Publish equivalent versions with different
payloads across suites in the [fixture](../../tests/AptRepositoryPublisher.Tests/PublicationTests.cs).
Reject the second without a new pointer or changed archive. Check
`OrphanConflictWitness` and `OverwrittenPackage` separately.

## APT-003

Refines [APT-003](../03-requirements/publishing.md#apt-003) via [Release](../../src/RepositoryCatalog.cs): publish authenticated sizes and digests for both encodings; a [pinned reader](../../tests/AptRepositoryPublisher.Tests/AptClientTests.cs) can still fetch the older immutable bytes.
TLA+: [Fetch](../../specs/ByHashDelivery.tla) → [PinnedFetchSucceeds](../../verification/ByHash.cfg)

Require the cached version-one install after replacement, then refresh
and resolve a dependency upgrade to version two. Inspect the installed
markers, dpkg status and foreign architecture candidate. Check the
historical release, bad index and signature cases. A stale cached miss
or mutable index lookup must fail the corresponding model control.

## APT-004

Refines [APT-004](../03-requirements/publishing.md#apt-004) via [PublishAsync](../../src/Program.cs): advance the batch only after [per-file reconciliation](../../src/Publisher.cs). A timeout cannot turn an uncommitted file into a completed prefix.
TLA+: [Advance](../../specs/Batch.tla) → [PrefixSafe](../../verification/Batch.cfg)

Require the [blocked write](../../tests/AptRepositoryPublisher.Tests/PublicationTests.cs) to be retried,
the third archive untouched and the old signed pointer preserved. Check
exit 1 with rerun guidance. On rerun, observe verification of the
seed before the first new commit. Require two successive signed views
with versions `{1, 2}` and `{1, 2, 3}`, not just the final set. Check
`Finishes` under the [stated assumptions](../05-design/publishing.md#deadline-and-progress).
Advancing past the blocked file or committing version three before
version two on rerun must violate `PrefixSafe`.
Also keep the 429, dropped reply, delayed application, signing failure,
malformed input and interrupted batch cases.

## APT-005

Refines [APT-005](../03-requirements/publishing.md#apt-005) via [TryPutAsync](../../src/R2ObjectStore.cs): the SDK sends a create-only condition or the exact validator; only the store decides whether the release is applied.
TLA+: [Resolve](../../specs/AptPublication.tla) → [RefinesRepository](../../verification/Replace.cfg)

The [in-memory SDK cases](../../tests/AptRepositoryPublisher.Tests/R2ObjectStoreTests.cs) do not establish
service behavior. For a separately authorized [operator run](../07-operations/operations.md),
record the exact upstream workflow, approved revision, artifact, suite,
client versions and outcomes. Check origin write preconditions under
contention, signature and edge freshness, successful immutable reads after
a miss, and the [client matrix](../../README.md#implementation-and-client-checks)
including HTTP and supported architectures. An unapproved ref, mutable
index fallback, stale miss or broken earlier view cannot qualify.
Do not infer approval from these tests.

## APT-006

Refines [APT-006](../03-requirements/publishing.md#apt-006) via [Main](../../src/Program.cs): invoke the [published assembly](../../src/AptRepositoryPublisher.csproj) outside the checkout, with no credentials or archive inputs.
Predicate: compare exit, stdout and stderr for each independent usage invocation. No invocation needs state from another.

Require the SDK payload and matching help on all three spellings.
With no arguments, expect the same usage on stderr and exit 1. Removing
the executable entry point must fail even when internal tests still link.
