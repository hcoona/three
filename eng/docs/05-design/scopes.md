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
