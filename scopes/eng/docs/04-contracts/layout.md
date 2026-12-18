# Layout and address contract

`eng verify layout` runs [catalog verification](command-results.md#verification)
including the scope view, plus [physical placement](../../../../repo/docs/02-architecture/repository-layout.md#physical-layout).
Use the same typed export, one Git enumeration and one exit. Return
`scopes` only on success. An `invalid-layout` diagnostic names the
misplaced registration or file. As for other verification requests,
a missing observation makes the verdict incomplete, not successful.

- The repository owner has `root: "."` and its row has
  `assetRoot: "repo"`. The repository suite is `repo/tests`.
  Other owners use their own roots for assets. Use `parentRoot`, not
  `assetRoot`, to locate a child slot.
- In `eng context`, the checkout root, repository assets and ordinary
  host entries resolve to the repository. The local suite and guidance
  use the same checked directory and path resolution as other scopes.
  Configuration and verified deployments keep their non-owner roles.
  A native project still requires an explicit registration. A loose
  file or an unclaimed child slot has no owner. A local owner does not
  certify every file location in the checkout.
- Repository engineering assets are under `repo/`: documents, models,
  verification, tests, transitional scripts, shared build inputs and
  the catalog. There is no component map under `repo/scopes/`.
  The [host entry list](../../src/Topology.cs) is explicit: repository
  entry documents, licenses, Git and workflow files, editor configuration
  and native tool configuration, manifests and locks. Changes to it need
  a discovery reason, negative example and review, not a broad wildcard.
- Combine Git's tracked and non-ignored local paths with every
  [registered project path](checkout-access.md#candidate-inventory),
  even when ignored or absent. A direct child slot contains only
  registered directories, not files or category folders. Reserve
  `scopes` without regard to case at a scope boundary but require the
  exact lowercase spelling for placement. An ordinary directory such
  as `src/scopes/` is not a slot.
  The check does not inventory unrelated ignored output, detect a new commitment
  without a declaration, infer native package contents or certify Git
  history. Review those separately.
