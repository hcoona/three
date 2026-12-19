# Diagnose a checkout launch

Use the [task](../04-contracts/bootstrap.md) in a trusted worktree after
[local setup](../../../README.md#local-checks). Set `ENG_BOOTSTRAP_TRACE=1`
in its environment for the selected assembly path and a SHA-256 line
per output file on stderr. Check the path at launch, not the build
log's temporary path. A nonzero exit with a CLI result is not a
reason to run another version. For example, fix a broken catalog using
the [command diagnostics](../../../scopes/eng/docs/04-contracts/command-results.md).

If no executable starts, check Git, the invocation directory, the
selected SDK, the locked restore and build output. The
[explicit build](../../../scopes/eng/docs/04-contracts/execution.md#building-on-demand)
isolates construction from local reuse. Do not fix an unsuccessful
build by running a tool found on PATH.

For damaged local state keep the diagnostic, affected record and files
for comparison. Stop concurrent uses, then remove just the affected
input directory and retry as a new request. The task stores builds
under `eng/<repository>/<input>/` in the user's absolute
`XDG_CACHE_HOME`, otherwise `LOCALAPPDATA` or `~/.cache`. The repository
key is derived from the absolute common Git directory. The cache must
be private, outside the checkout and Git metadata. Do not share it
between users or restore it in CI. There is no automatic eviction.
After all uses stop, obsolete entries and abandoned temporary directories
in this repository's namespace may be discarded.

Repeated builds can mean the [reuse profile](../05-design/bootstrap.md#reuse-profile)
no longer applies. Compare changes to the recipe, toolchain and environment
before updating the profile. Never edit a receipt to manufacture a match.
