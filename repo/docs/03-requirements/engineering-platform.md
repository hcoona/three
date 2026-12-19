# Engineering responsibility

Basis: [Engineering CLI review](../02-architecture/adr/0014-engineering-authority.md#human-inputs).

## PLATFORM-001

A developer or agent must be able to tell who sets a requirement, which
tool establishes the facts, which operation judges it and which checks
still require review. Changing the caller must not change ownership or
turn a narrower observation into a broader verdict.

During transition reject additional top-level commands and aliases in
the repository script runner. Keep the existing entry points until their
consumers and failure cases have moved. A change to the reader itself
must be visible to verification review, even without catalog edits.
A declared test must be in the owner's suite or a real enclosing
scope's suite, not just in a directory named `tests`.

Use the [boundary cases](../06-acceptance/engineering-platform.md#platform-001)
and [cutover criteria](../02-architecture/engineering-platform.md#cutover).
A candidate may produce evidence but cannot approve its own change.

## PLATFORM-002

The repository provides a way to start the checked-out CLI in a trusted,
stable worktree without first installing it or resolving its catalog.
This applies [ADR-0014](../02-architecture/adr/0014-engineering-authority.md#decision)
and [ENG-004](../../../scopes/eng/docs/03-requirements/first-version.md#eng-004)
to the caller. The launch mechanism is a design choice.

Use a known matching build across ordinary edits and linked worktrees.
Read the current files on every request. Build privately with locked
dependencies if no match is known. Never publish a partial or failed
build. Stop on damaged evidence or a failed launch. Do not try another
executable on the search path. Preserve the caller's directory, arguments,
output streams and normal exit code. CI must still select one fresh
verification tool per job independently of developer state.

See the [launch contract](../04-contracts/bootstrap.md) and
[acceptance cases](../06-acceptance/engineering-platform.md#platform-002).
