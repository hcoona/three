# From Git observations to a plan

[ChangeImpact](../../specs/ChangeImpact.tla) applies to a stable pair of
observations. [Command publication](../02-architecture/command-protocol.md)
and [tool selection](../04-contracts/execution.md) remain preconditions.

1. Begin with no answer. Run the existing full checkout and trace path once.
   Resolve paths with the same ownership instance. A failed observation
   withholds the result. The checkout reader, not the host, supplies file roles.
2. Pin Git revisions with replacements disabled. Read NUL-delimited
   path records, disabling rename inference, external diff and text
   conversion. Compare tracked changes and nonignored working additions
   with the names on both sides. Refuse malformed, incomplete or unsupported
   observations; never publish a guessed empty change. This relies on
   faithful Git operations and stable files, not on the modification time.
   For a local query also take the distinct porcelain status paths not
   covered by the net diff. Join these to current sites only, not to a
   hypothetical checkout of the index. Neither the snapshot nor a clean
   candidate can carry pending paths.
3. A clean base producer sends its verified view and observed file roles
   with the revision. A digest detects damage, not a dishonest producer.
   Reconcile against the requested base's Git names. Absent prior data
   maps to an invalid prior inventory for [Changes](../../../../repo/specs/CatalogReview.tla),
   not an empty one. Reject a broken explicit handoff. Do not resolve old
   project files using today's rules.
4. Join changed paths to the corresponding sides. Compare complete
   registrations by typed identity. A queue over membership and participation
   realizes the least fixed point in `Reach`; each root enters at most once.
   Cycles need no timeout. Parent navigation and reverse file references are
   separate projections, not expansion edges. Order the emitted sets by
   stable keys, not the order of Git traversal.
5. `Plan` keeps the full set regardless of reachability. Describe discovery
   work using the original checkout inventory, not a filtered diff. Only
   publication is visible; intermediate reads and graph steps stutter.
   Completion assumes finite inputs and termination of the external readers.
   See [the model comparison](../06-acceptance/planning.md#eng-009) for bounds.
