# Observable contract and refinement

| Specification                                    | State and behavior                                                                                                                                                                                                                 |
| ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [AptRepository](../../specs/AptRepository.tla)   | Each suite has a catalog of package identities and digests by index slot. A publication atomically adds a package to its requested slots. A caller can learn that its request succeeded, and a reader can pin the current catalog. |
| [AptPublication](../../specs/AptPublication.tla) | Each suite has a signed pointer. The origin also holds immutable DEBs, By-Hash indexes and outstanding conditional writes. Publishers read a base, stage objects, submit a write and reconcile its outcome.                        |
| [ByHashDelivery](../../specs/ByHashDelivery.tla) | A separate reader model follows two successive signed versions through an edge cache. It compares lookup by the pinned hash with lookup at a mutable index path.                                                                   |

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
  commit. The [orphan witness](../../verification/OrphanConflictWitness.cfg)
  reproduces this consequence of the path choice. A By-Hash index key
  includes its suite, slot and digest.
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
boundaries. [Finite inputs](../../verification/AptFixtures.tla).

Origin reads are strongly consistent. An acknowledged write persists, and the
store compares a validator and replaces the pointer atomically. The model
distinguishes absent and different committed catalogs. Changes of validator
for identical catalog bytes can cause extra retries. The checks give finite
evidence under those assumptions. Progress under repeated failures depends on
the store and scheduling. The [implementation and client checks](../../README.md#implementation-and-client-checks)
exercise specific SDK and APT configurations. A serialized publisher fallback,
detached signatures and transactions across suites would need their own
argument. [R2 consistency and conditional writes](https://developers.cloudflare.com/r2/reference/consistency/).
