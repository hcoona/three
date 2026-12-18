# First handoff: verification to an acceptance consumer

[ENG-005](../03-requirements/scopes.md) introduces one read-only
projection of a verified checkout, not a second catalog validator.
The current [two command paths](first-version.md#c-boundaries) remain
separate. Only the verification path can request this output.

1. The command boundary passes the projection request into verification.
   The typed export, inventory and registration checks each run as for
   ENG-002. The optional projection also observes the direct repository
   test directory through the same checked path resolver. A registered
   boundary inside that reserved directory prevents the view.
2. The model's `registered` roots come from successful registration
   resolution. `suites` contains the owners of existing direct test
   directories, not directories guessed from a test filename.
   `ProjectScopes` drops every provisional row unless output was requested
   and the verification status is `ok`. The CLI publishes the view with
   the same logical commit as the [command result](../04-contracts/scopes.md).
3. An acceptance consumer checks each referenced file against the
   eligible roots for its declaring scope. It may not add another root.
   The fast file check can reject malformed declarations but cannot
   issue a verified inventory. The real checkout comparison is a
   regression test, not an alternative implementation of ownership.

Keep `context` local: adding an invalid project elsewhere must still
permit an unrelated local answer, while suppressing the verified view.
Do not turn `.` into a registration for arbitrary loose files.

## Navigation

[ENG-006](../03-requirements/scopes.md#eng-006) adds a second observation
of the same verified state. `RepositoryScope` is the root of navigation
but is absent from the path index for registered claims. A
`RegisteredScope` can receive native registrations. Only a
`ComponentScope` can supply the primary identity and declared uses.

The [scope model](../../specs/ScopeView.tla) represents paths by segment
sequences. For a non-root row, `Enclosing` applies the existing boundary
operator to the parent directory. The first enclosing scope in
[`Parents`](../../src/Registration.cs) is that boundary. The complete
chain, including the repository, supplies candidate suite roots. Only
existing direct suites can appear in the eligible list.

A component's group comes from the declaration, not from that first
enclosing scope. `OwnClaims` corresponds to the direct registrations
indexed for the owner. Use the same project role in a local lookup.
Participants are references to verified component IDs, never parent
links. Projecting these facts requires no new reads or commands.
The snapshot has no transition across versions: a changed checkout
requires another verification.

## Physical placement

[ENG-007](../03-requirements/layout.md) uses the same checkout and
publication boundary. `ReadInventoryAsync` collects all Git names during
layout verification and includes every explicitly registered project
path regardless of Git enumeration. The placement input is a set of
paths; the registration index separately retains competing claims.
[Topology](../../src/Topology.cs) checks each registration against
its immediate physical parent, independently of files. With that
condition established, the model's recursive path check is equivalent
to checking the deepest enclosing registered root and the next slot.
A path in an unclaimed child slot has no owner. The explicit repository
asset base and host entry list supply the other allowed locations.

Local queries apply the same asset and child-slot boundaries to the
resolved query, without a Git inventory. A suite collision with a
registration withholds the suite even when the repository owner is
known. Keep diagnostics for incomplete input and suppress the projection
unless verification is complete. These checks add no claim about file
contents, test discovery or forward progress of child processes.
