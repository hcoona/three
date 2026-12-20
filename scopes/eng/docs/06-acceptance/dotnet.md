# .NET test execution cases

## ENG-012

Refines [ENG-012](../03-requirements/dotnet.md#eng-012) via [RunAsync](../../src/DotnetExecution.cs): match the original inner target, reserve its slot and publish the native exit and report digest after both drains.
TLA+: [Publish](../../specs/DotnetTarget.tla) → [ExactTarget](../../verification/DotnetOracle.cfg)

[Exercise the real command](../../tests/test_dotnet_execution.py).
Compare MTP with VSTest, including their different fixed argument
lists. Substitute the same-named assembly built for another framework,
the host, SDK, tool, project, dependency, runner, discovery or sealed
request. Keep all of them consistent with a sibling while only
MSBuild's original target disagrees. An earlier non-executable file
on PATH must not hide the selected host. Try an occupied report without a launch marker and a marker
without the report. Reject a build-only helper. Check a failed test
with and without output, interruption, failure to launch and failed
log drainage. A missing native exit is not zero.

Use the direct and installed tool. Compare with the [job controls](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-008)
and real locked suites before accepting the handoff.
