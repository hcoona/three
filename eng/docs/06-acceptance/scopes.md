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
A blocked suite cannot supply an apparently complete view.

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
