# Append-only APT repository publisher

A publisher adds DEBs to a suite while readers continue to install from a
previously fetched, signed `InRelease`. The design question is whether a
publisher can crash, retry or race another publisher without losing a committed
package or breaking an older By-Hash view. The specifications model this part
of [issue #2299](https://github.com/hcoona/three/issues/2299).

The .NET 11 publisher implements the origin protocol for Cloudflare R2. See
the [operator guide](docs/operations.md) for the CLI, signing, cache policy,
APT source configuration and reusable GitHub Actions workflow.

## Implementation and client checks

The first storage backend uses the AWS SDK for .NET to send signed S3
requests to Cloudflare R2. The reader needs a trusted OpenPGP key and APT
with By-Hash enabled. The supported client configurations exercised so far are:

| Distribution       | APT   | Observed behavior                                                                                                                                                               |
| ------------------ | ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Debian 13 (trixie) | 3.0.4 | Fetched signed releases and By-Hash indexes over HTTP, installed a first version, upgraded it, and installed native amd64 and foreign arm64 packages.                           |
| Ubuntu 24.04       | 2.8.4 | Completed the same HTTP update, install and upgrade sequence. Both clients followed the signed `Acquire-By-Hash: yes` using their defaults and also worked with By-Hash forced. |
| Ubuntu 26.04.1     | 3.2.1 | Installed from a cached index after the publisher switched releases, refreshed, and upgraded with a dependency in another component using an isolated local APT repository.     |

The HTTP runs used disposable Debian and Ubuntu roots, a loopback S3 origin,
and a temporary signing key. The origin checked SigV4 and write preconditions.
The [test project](../../../../tests/private/app/apt-repository-publisher/AptRepositoryPublisher.Tests.csproj)
also checks the production HTTPS request shape through an in-memory transport,
interleaves competing publishers and injects ambiguous write outcomes.
The [first R2 release](../workflow-delivery/docs/integration/r2-apt-first-release.md#first-release-results)
records conditional writes on synthetic objects, cache behavior at the
sampled edge and public readback of the signed production repository.

On Linux with the tools listed in the [operator guide](docs/operations.md),
run the suite from the repository root:

```sh
dotnet test --project tests/private/app/apt-repository-publisher/AptRepositoryPublisher.Tests.csproj \
  -c Release -p:RestoreLockedMode=true
```

## Observable contract and refinement

| Specification                                    | State and behavior                                                                                                                                                                                                                 |
| ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [AptRepository](docs/models/AptRepository.tla)   | Each suite has a catalog of package identities and digests by index slot. A publication atomically adds a package to its requested slots. A caller can learn that its request succeeded, and a reader can pin the current catalog. |
| [AptPublication](docs/models/AptPublication.tla) | Each suite has a signed pointer. The origin also holds immutable DEBs, By-Hash indexes and outstanding conditional writes. Publishers read a base, stage objects, submit a write and reconcile its outcome.                        |
| [ByHashDelivery](docs/models/ByHashDelivery.tla) | A separate reader model follows two successive signed versions through an edge cache. It compares lookup by the pinned hash with lookup at a mutable index path.                                                                   |

The origin instantiates the observable contract in `Public`. The mapping takes
the catalog from each signed pointer, successful callers from the completed
requests, and the reader's view from its pinned manifest. A successful
conditional write maps to `Publish`, a caller learning success maps to
`Confirm`, and fetching `InRelease` maps to `Observe`. Uploads, failed writes
and restarts leave the abstract state unchanged. TLC checks the mapped
`Public!Spec` as a temporal property of the origin. This follows Lamport's
treatment of [refinement mappings and stuttering steps](https://lamport.azurewebsites.net/tla/proving-safety.pdf#page=39).

## Publication and recovery

- **Commit scope.** Each suite has one `InRelease` and one conditional-write
  domain. Initialization compares against absence. Replacement compares against
  the validator obtained with the authenticated base. Competing writes are
  resolved at the instant the store applies them. On a stale base the publisher
  rereads the committed indexes and merges its input again.
- **Package identity.** The model chooses one pool path per
  `(name, version, architecture)` across suites and components. The publisher
  maps Debian versions that compare equal to the same identity. Creating the
  pool object binds the bytes. An identical upload can reuse it. Different bytes
  produce a conflict even if the first publisher crashed before its first
  commit. The orphan witness below reproduces this consequence of the path
  choice. A By-Hash index key includes its suite, slot and digest.
- **Write outcomes.** A request can be dropped, applied before a reply is lost,
  or applied after the caller restarts. Restart clears the caller's local base.
  Its outstanding PUT can still compete with a retry. A verified reread that
  finds the requested bytes in every requested slot can report success. Equal
  outstanding requests from one publisher with the same base and payload are
  represented once.
- **Reader integrity.** Every committed manifest, including each historical
  one, must resolve to index bytes with the advertised digest and from there to
  DEBs with the recorded digest. The model checks object immutability as a
  property of transitions. The `history` variable records commits for TLC and
  participates in no publisher or reader decision.
- **Delivery policy.** The reader takes `InRelease` from the origin and may
  reuse successful immutable By-Hash responses. A prepublication miss must
  allow a fresh origin lookup after commit. A client using a mutable
  `Packages` path can receive bytes for a different signed version even when
  that path bypasses the cache. Such a fetch fails the digest check. The
  modeled snapshot guarantee requires By-Hash. The Debian format defines the
  [repository paths and authenticated metadata](https://wiki.debian.org/DebianRepository/Format).

## Bounds and assumptions

The finite fixtures use two publishers with one pending logical input each,
one reader and one or two suites. A slot stands for a component and a binary
architecture. The concurrent inputs include an `Architecture: all` package in
two `main` slots and a native package in `contrib`. The replacement fixture
starts with a valid pre-existing release. The model assumes a fixed set of
advertised slots, ideal authentication and collision-free digests. An index
digest is represented by its canonical contents, with availability and actual
stored bytes checked separately. The model starts at the output of signature
verification. Package parsing, OpenPGP and hash computation are trusted
boundaries. [Finite inputs](docs/models/AptFixtures.tla).

Origin reads are strongly consistent. An acknowledged write persists, and the
store compares a validator and replaces the pointer atomically. The model
distinguishes absent and different committed catalogs. Changes of validator
for identical catalog bytes can cause extra retries. The checks give finite
evidence under those assumptions. Progress under repeated failures depends on
the store and scheduling. The implementation and client checks above exercise
specific SDK and APT configurations. A serialized publisher fallback,
detached signatures and transactions across suites would need their own
argument. [R2 consistency and conditional writes](https://developers.cloudflare.com/r2/reference/consistency/).

## Reproduce the checks

Run from the repository root using the [locked TLA+ tools](../../../../docs/engineering/workspaces.md#tla).
The positive rows completed breadth-first search with one worker, TLC 2.19
(`tla2tools` 1.7.4), fingerprint polynomial 0, and an empty search queue.
Repeat the command with the configuration and module from a row to inspect
its result.

```sh
models=src/private/app/apt-repository-publisher/docs/models
mise exec -- python eng/scripts/tla.py sany "$models"/*.tla
mise run tla:tlc -- -workers 1 -fp 0 -config "$models/Replace.cfg" "$models/AptPublicationMC.tla"
```

| Configuration    | Module           | Positive check                                                                           | Distinct states |
| ---------------- | ---------------- | ---------------------------------------------------------------------------------------- | --------------: |
| Repository       | AptRepositoryMC  | Abstract append-only behavior, identity and acknowledgements                             |              34 |
| Bootstrap        | AptPublicationMC | Competing initial publications in an empty suite                                         |           5,425 |
| Replace          | AptPublicationMC | Concurrent updates of an existing signed release                                         |           3,680 |
| FairReplace      | AptPublicationMC | Eventual success of both compatible writers under weak fairness without crashes or drops |             258 |
| Replay           | AptPublicationMC | Two callers requesting identical bytes and slots                                         |             327 |
| CrossSuite       | AptPublicationMC | Independent suite pointers sharing the same DEB                                          |           1,148 |
| IdentityConflict | AptPublicationMC | One identity, different bytes and distinct suites                                        |             214 |
| ByHash           | ByHashDelivery   | A pinned immutable lookup succeeds across both versions                                  |              70 |

The five origin safety runs check refinement, current and historical readability,
durable acknowledgements, justified conflicts and immutable storage with arbitrary
crashes, message loss and scheduling. FairReplace separately checks that both
compatible publishers finish when crashes and message loss are excluded and
continuously enabled caller and store operations are weakly fair.

The following controls intentionally fail. The diagnostic and trace identify
the expected counterexample.

| Configuration               | Module           | Change and expected counterexample                                                                                                                                                              |
| --------------------------- | ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RacingCreate / StaleReplace | AptPublicationMC | Ignoring the absence or existing-validator precondition lets a second writer erase a package. The final `UncheckedCreate` or `UncheckedReplace` step violates the abstract next-state relation. |
| EarlyCommit                 | AptPublicationMC | Submitting before all By-Hash objects exist violates `HistoryReadable`.                                                                                                                         |
| OverwrittenPackage          | AptPublicationMC | Replacing bytes at an occupied pool path breaks `HistoryReadable` for a previously committed digest.                                                                                            |
| PrunedIndex                 | AptPublicationMC | Deleting a historical By-Hash object after a newer commit breaks `PinnedReadable` for an old reader.                                                                                            |
| AmbiguousSuccess            | AptPublicationMC | Reporting success while the PUT is outstanding breaks `AcknowledgedPresent`.                                                                                                                    |
| CachedMiss / MutablePath    | ByHashDelivery   | A cached 404 hides a newly published object, or a mutable path yields a hash mismatch. Both violate `PinnedFetchSucceeds`.                                                                      |

Four configurations use `AptPublicationMC` with the original protocol and
deliberately negate a reachable behavior. TLC returns a counterexample for each.

| Configuration         | Behavior witnessed                                                                                          |
| --------------------- | ----------------------------------------------------------------------------------------------------------- |
| OldPinWitness         | Both callers succeed while the reader still holds an earlier release.                                       |
| DelayedCommitWitness  | A conditional PUT commits after its publisher has returned to the read phase.                               |
| RecoveryWitness       | A verified reread confirms a durable publication after an ambiguous outcome.                                |
| OrphanConflictWitness | A crashed publisher's DEB conflicts with another caller's bytes while both suite pointers are still absent. |
