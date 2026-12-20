# Supervising a .NET test target

Basis: [Engineering authority](../../../../repo/docs/02-architecture/adr/0014-engineering-authority.md#decision), [locked native suites](../../../../repo/tests/README.md#native-net-suites) and [job tool identity](first-version.md#eng-004).

## ENG-012

A developer or job that has built and discovered a test target can
[run that target](../04-contracts/dotnet.md) and identify the process
and bytes it delivered. Two frameworks may discover the same cases in
assemblies with the same filename. Neither assembly can substitute for
the other. Require the selected checkout, tool, host, project, restored
framework, inner build, test payload, runner and discovery before launch.
A helper is not a test target.

Launch at most once in the selected slot. A completed handoff accounts
for the native exit, both streams and a fresh TRX. A failed process can
complete the handoff. A missing output must not conceal that failure.
The receipt does not claim case coverage or a passing job.
See [acceptance](../06-acceptance/dotnet.md#eng-012).
