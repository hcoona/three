# Change impact and discovery plan

[ENG-009](../03-requirements/planning.md#eng-009) requires the same
trusted checkout, Python reader and [publication boundary](trace.md#publication)
as full trace. Use the matching build in each checkout. Keep files, index,
references and tools stable during a request. No command here changes the
checkout, installs a tool, builds products, collects tests or grants approval.

## Requests

- `eng impact --base REV` compares a commit with the working tree.
  `eng plan --base REV` adds the full trace and verification plan.
  Resolve the base to a commit, not a tree or a file. The subject includes the full base and checkout
  commit, but the worktree result can include uncommitted edits. Never
  cache that result by commit. A local change does not identify a PR.
- Append `--prior-stdin` to either local request to supply the output of
  `eng impact --snapshot` from the clean, trusted **base** checkout.
  Require a successful producing process as well as its complete output.
  This is a fresh data handoff between matching profiles, not a CI report,
  versioned catalog export or authority to execute an old revision.
- For a clean two-parent candidate only, use
  `eng plan --base BASE --head HEAD --candidate MERGE --attempt LABEL`.
  Use full object IDs. The subject binds the actual checkout to both
  parents and the attempt. The host still verifies history completeness,
  message scope, build identity and final checkout.

Use Git's visible checkout, not ignored build outputs. Require a complete
ordinary index, no unresolved entries, assumed-unchanged or sparse paths.
Reject missing revisions, incomplete Git observations, unreadable ownership,
unqualified trace, dirty snapshots or mismatched explicit prior data.
Return [one result](command-results.md#process-boundary) without a partial
impact, plan, snapshot or trace on failure. `planning-unavailable` means
incomplete observations; `invalid-plan-request` means a rejected subject.

## Reading the answer

`impact.changes` preserves checkout-relative paths and Git status
(`A`, `D`, `M`, `T`, or `?` for a working addition). Moves have both paths;
a tracked deletion with an untracked replacement can have both entries.
Each observed side gives its role, owner root if owned, and guidance.
A non-owner role is never a claim by the repository. For a local request,
`impact.pending` lists additional dirty paths absent from the net diff,
if any. They count toward current impact at their working locations,
not as verified staged contents. `pending-without-site` flags paths
without a current file, such as a staged addition removed on disk.

`current` and, when supplied, `prior` explain their **own** sides:

1. Start with changed owners and changed registrations. Without a prior
   inventory, flag a catalog edit for inspection across the current scopes.
   Include every changed `.pkl` module and the catalog directory, even
   deletions: the catalog can import other checkout-local modules.
2. Follow direct membership and explicit joint participation in both
   directions to a fixed point. Report the reasons and the scope supplying
   each relation. These are potential consumers, not dependencies,
   inherited rules, projects or test eligibility.
3. Follow parent links for enclosing guides and decisions. Also show
   decisions directly referenced by changed record, rule or harness files.
   Include owner-local obligations, exact local file references from any
   owner and decision targets. Keep the declaring owner with every ID.
   A reference or decision target does not extend the guide chain.
4. Keep unknowns explicit. Native and undeclared dependencies need
   separate observation. Without a prior snapshot the historical graph
   is unavailable: show deleted paths but no old owners or ID deltas.
   With it, `comparison` lists added and removed IDs and both sides of
   altered registrations, including projects, group and commitments.
   Group and joint contract identities are typed paths, not component IDs.
   Observing a different suite directory or eligible list alone is not
   a registration change; inspect each side's scope view separately.

The `plan` always requests **full** coverage. Read its discovery inputs
alongside the returned `trace`: every scope, direct project, declared
use, suite, model, representative check, manual obligation and accepted
decision remains in scope. The Git inputs are starting sets, not the
native selection. Compare each list of input paths as a duplicate-free
set, not by traversal or Unicode sort order. A manifest under tests might be a helper. A package
might be outside the pnpm workspace. A check may run under several
runtimes. See the [attempt handoff](../../../../repo/docs/05-design/planning.md).
