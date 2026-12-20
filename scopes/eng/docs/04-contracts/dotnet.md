# Bound .NET test execution

[ENG-012](../03-requirements/dotnet.md#eng-012) uses `eng execute dotnet`
from the checkout root. The [driver](../../../../repo/docs/05-design/dotnet.md)
prepares the builds and native selection before invoking this internal
command. Use the matching checkout tool, a trusted stable Linux tree
and SDK, regular files and a fresh private directory outside the tree.
The command reads no catalog and accepts neither arbitrary arguments
nor a list of tests to filter by.

## Order

Send the exact bytes of the private `selection.json` as one UTF-8 JSON
object on stdin. Bind:

- `checkout`, `candidate` (exact Git commit for CI or `worktree` for
  a local run), `attempt`, `project` relative to the checkout and
  `projectHash`. `invocation` is a fresh compact UUID per project.
  The local marker is not a revision or permission to reuse results.
- `tool` and `assemblyHash` identify the supervisor. The driver also
  checks the whole job payload. `host` has `path`, `digest` and
  `version` for the active dotnet program and selected SDK.
- `directory` is the absolute target slot, the zero-based ordinal of
  `framework` in the locked restore under `project-INVOCATION`.
  Match `restoreHash` of the project's `restore.json`, `buildHash`
  of the slot's `build.json` and the MSBuild properties. Use
  `assembly` equal to this inner build's exact `TargetPath`,
  `targetHash` of that file and `payloadHash` of `payload.json`
  listing the runtime and symbol files with their hashes.
- `runner` is `vstest` for the xUnit adapter, otherwise `mtp`.
  `cases` is the nonempty unique selection from the driver.
  `listCommand` and `methodsCommand` are the actual discovery argument
  lists including the host (empty method command for MTP).
  `listingHash` identifies the original discovery stdout in
  `listing.txt`; `methodsHash` identifies the FQN file `names.txt`
  for VSTest, empty for MTP. Use lowercase SHA-256 throughout.

## Delivery

Reserve `test.started` exclusively. Reject a previous or linked
`tests.trx`. Invoke the selected dotnet host once, using argument
lists with the assembly and directory as individual values:

- VSTest: `vstest ASSEMBLY --Logger:trx;LogFileName=tests.trx --ResultsDirectory:DIRECTORY`.
- MTP: `ASSEMBLY --results-directory DIRECTORY --report-trx --report-trx-filename tests.trx`.

Use the [process protocol](command-results.md#process-boundary).
After reservation report `dotnetExecution` with the original `order`,
the `command` including the program, `nativeExit` if observed, `drained`
and `outputHash` of the TRX when available. A failed launch has no
invented exit. A nonzero native exit is a failure; a possible Linux
interruption (128 or above), missing report or incomplete stream
also prevents completion. Exit zero requires complete delivery and
process success. It does not validate the case results.
