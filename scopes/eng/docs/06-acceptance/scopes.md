# Verified scope acceptance

## ENG-005

Refines [ENG-005](../03-requirements/scopes.md#eng-005) via [VerifiedScopes](../../src/Ownership.cs): use the verified inventory's direct directories and the registered ancestor chain. Add only the explicit repository test location. No projection exists before a successful verdict.

TLA+: [ProjectScopes](../../specs/ScopeView.tla) → [ExactView](../../verification/ScopeViewOracle.cfg)

The [CLI comparison](../../tests/test_eng_cli.py) exercises every combination
of default or requested output, three verification results and presence
of repository, group and member suites. A directory in an unregistered
container and a sibling's suite are always present. Neither may authorize
an acceptance check. Require the same direct suite as a corresponding
local lookup. An empty catalog with no suites still has a repository row.
A blocked suite cannot supply an apparently complete view. Register a
valid primary project under a competing root `repo` or `Repo`. Catalog
verification alone must reject the conflict, not publish `repo/tests`
twice. A lookup cannot supply the disputed owner. Check an unrelated
owner separately. Vary the host's case sensitivity: a published
repository suite must resolve back to the same owner and guidance
using the actual on-disk spelling. An independently addressable
sibling is not part of that suite.

In [PublishPartial](../../verification/PublishPartial.cfg) a failed check
leaks scope data. [TrustDirectory](../../verification/TrustDirectory.cfg)
lets a directory stand in for a registered owner. Require the specified
violation, not a generic model failure. The model checks a static
projection after [command completion](../02-architecture/command-protocol.md),
not arbitrary filesystem churn or process timing.

Check the [installed tool](../../tests/test_eng_delivery.py) as well as
the direct build. Compare every actual automated acceptance route with
the view, including shared tests. A passing case at a disallowed location
cannot supply a valid binding.

## ENG-006

Refines [ENG-006](../03-requirements/scopes.md#eng-006) via [VerifiedScopes](../../src/Ownership.cs): project enclosure, group membership, references, direct registrations and delivery declarations from the same successful inspection. Never reconstruct one relation from another.

TLA+: [ScopeTree](../../specs/ScopeView.tla) → [ExactRelations](../../verification/ScopeTreeOracle.cfg)

Vary whether Orders and Rules are grouped, whether Rules is nested,
whether Rules has an extra helper, its library audience and which
component participates alongside Peer. Compare all 32 input combinations
against the [real CLI](../../tests/test_scope_tree.py). In particular:

- Moving Rules under Orders changes its enclosing scope, not its direct
  group. A container with instructions or a suite is not a parent.
- Each primary, test and helper appears only on its owner. Match the
  owner-relative path and role to a direct project lookup. Two owners can
  have the same relative helper path. The root has no native claims.
- A second delivery kind is independent of the first. A missing audience
  is not private. Participant changes leave every other row alone.
- Withhold the whole view for a failed or incomplete verification. Repeat
  the positive and negative checks through the [installed tool](../../tests/test_eng_delivery.py).

See [negative controls](../../verification/README.md#scope-tree) and
the [scope design](../05-design/scopes.md#navigation). A successful
observation does not establish release, test execution or impact.
