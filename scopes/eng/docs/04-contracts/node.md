# Bound Node command

[ENG-011](../03-requirements/node.md#eng-011) uses `eng execute node`
for one selected member step. For ordinary use prefer the
[workspace driver](../../../../repo/tests/README.md#nodejs-workspaces).
This matching-checkout interface requires a trusted, stable checkout,
a private job directory, Git, Node and pnpm. It neither interprets the
catalog nor accepts a command line or arbitrary program on stdin.
The initial target is the Linux job. Package hooks run native code.

## Order

Send one UTF-8 JSON order on stdin from the selected member. Supply
the exact candidate commit, attempt, fresh runtime invocation, absolute
clone root and relative member, selected tool path and assembly digest,
runtime and pnpm versions, paths and hashes. The launcher verifies the
full CLI payload before use. The invocation is unique to the frozen
runtime clone. Within that clone issue each member step only once.
Bind the actual native member list, manifest and the step's inputs
before dispatch. A fresh private output location is not a prior report.
Never submit duplicate or empty test IDs. [Unbound diagnostics](../../../../repo/docs/05-design/node.md#dispatch-and-closure)
are not a second way to qualify the step.

| Step | Operation |
| --- | --- |
| `lint`, `build`, `test:delivery` | Run the named package script via pnpm. Do not replace delivery by build. |
| `typecheck` | Run ordinary typecheck, adding `--listFiles --pretty false` when conventional tests require input coverage. |
| `test` | Require the exact script `vitest run`. Match the dynamic list and preselected case IDs. Request JSON in a fresh private file. |

Check the effective runtime under pnpm as well as the selected Node
and pnpm tools. The runtime observation applies to this environment;
it cannot prove what interpreters arbitrary package scripts start.

## Result

Use the [command process boundary](command-results.md#process-boundary).
Reject an invalid order without starting the member script. On dispatch
return `nodeExecution` identifying the order, native completion,
stream drainage and the output digest where required. Report a missing
launch as a gap without inventing an exit. Wait for the child and both
streams. Native logs never go to protocol stdout.

A zero CLI exit means a complete handoff with a successful process.
A nonzero native exit is a finding. On Linux the actual child
exit and a signal mapped to 128 plus its number can be indistinguishable.
Treat codes at or above 128 as potentially interrupted, even with a
complete file. Unavailable evidence takes status
precedence but cannot hide that finding. Use the [job comparison](../../../../repo/docs/05-design/node.md)
to match the actual bytes to the command and the required case set.
Neither a digest nor a command exit establishes semantic coverage.

## Wire fields

- `runtime`: `checkout`, `candidate` (full Git object ID), `attempt`,
  `invocation` (fresh compact UUID), and the `node` and `pnpm`
  programs, each with `path`, `version` and `digest`. Match the
  prepared runtime roster, Git root and HEAD. Check version under
  `pnpm exec node` as well. Digests are lowercase SHA-256.
- `member`: exact repository-relative path. Use the ordinal in
  `roster.json` beside `checkout-INVOCATION` for the corresponding
  private `reports/INDEX` directory. Bind `manifestHash`, `step`,
  `tool` and `assemblyHash`. Reserve one launch slot per step.
- `files`: required member-relative compiler test inputs, otherwise
  empty. `cases` and `listingHash`: unique IDs and digest of
  `cases.json` for testing, otherwise an empty list and string.
  Compare the complete native discovery, not a filtered request.
- Optional `deliveryFile`: the member-relative file selected for
  [direct delivery](../../../../repo/tests/README.md#nodejs-workspaces).
  If supplied, only `test:delivery` is valid. Require the manifest to
  run exactly that file with Node. Never turn the field into an
  executable argument. An omitted field cannot authorize file credit.
- `nodeExecution`: original `order`, `nativeExit` if observed,
  `drained` and `outputHash` for `results.json` or `types.txt`
  when available. The job consumes these bytes exactly once. Check
  the [retained projection](../../../../repo/docs/05-design/node.md#reading-a-report)
  even when the command itself concluded normally.
