# .NET target refinement

[DotnetTarget](../../specs/DotnetTarget.tla) models a single inner
test target after native selection. The [order](../04-contracts/dotnet.md)
binds two uses of the executable: discovery and the actual command.
The [driver](../../../../repo/docs/05-design/dotnet.md) owns discovery;
the CLI checks its sealed inputs, not the semantics of a second parser.

1. Decoding and observing identity stutter. Compare the selected host,
   SDK, tool and project, the restore ordinal, evaluated properties,
   payload and discovery files. On Linux require execute access for
   the host selected from PATH, not merely a matching basename. Equal case names do not establish
   `SameTarget`. A changed selection or occupied output cannot reserve
   a launch.
2. The exclusive marker commits `Reserve`. Use fixed arguments and
   the verified absolute program. `Start` can fail without any native
   exit. Never release the slot for a retry after losing the response.
3. [SuperviseAsync](../../src/ProcessRunner.cs) observes both drains
   and the OS exit independently. Failed drains are still observations.
   Capture the TRX digest only after all three observations. Keep
   nonzero exits even without usable output.
4. `Publish` supplies one response. The caller checks the handoff,
   consumes the corresponding bytes and separately judges coverage.
   An unavailable supervisor cannot confer success on diagnostics.

Weakly fair progress assumes finite files, eventual child termination
and EOF, responsive storage and host scheduling. No guarantee is made
about arbitrary build hooks, a cancelled host or hostile storage.
