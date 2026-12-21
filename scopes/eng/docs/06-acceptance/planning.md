# Planning acceptance

## ENG-009

Refines [ENG-009](../03-requirements/planning.md#eng-009) via [Analyze](../../src/Impact.cs): expand explicit scope relations on each observed side, keeping verification independent of the impact set.
TLA+: [Plan](../../specs/ChangeImpact.tla) → [ExactPlan](../../verification/ImpactOracle.cfg)

- Compare the real CLI with the [oracle](../../verification/ImpactOracle.tla).
  Include a nested member, a joint contract, an unrelated component,
  shared source, an extra implementation reference and repeated local IDs.
  Check the reasons, enclosing decisions and independent full selection.
- Compare deleted and untracked paths, a move, an empty diff and a
  configuration. Include a relative caller and unusual filenames.
  A Git warning, conflicting index, bad prior, invalid unrelated document
  or dirty pinned checkout cannot publish partial answers.
- Exercise [registration changes](../../../../repo/docs/06-acceptance/groups.md#comparing-revisions)
  with and without an explicit prior. An audience or helper edit is
  visible without a component removal. Change only an imported Pkl
  audience setting outside the catalog directory. Without a prior,
  inspect all scopes, including for a removed module; the candidate
  receiver must reject a lost catalog reason. A changed ID is not a move.
  Creating an empty test directory changes availability, not registration.
  Include supplementary characters in the file inventory. A declared
  project hidden from Git cannot supply a clean planning snapshot.
- Compare an installed command with the direct build. Verify that
  working changes do not alter a clean base's interpretation. Check the
  [attempt consumer](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-004)
  separately: selecting a suite does not establish its completion.
