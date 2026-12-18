# IO.Github.Hcoona.MicrosoftExtensions.Logging.MSTest acceptance

## MSTLOG-001

Refines [MSTLOG-001](../03-requirements/package.md#mstlog-001) via [IsEnabled](../../src/MsTestLogger.cs): the enabled level governs which messages reach the test output; packaging must preserve the provider type.

Predicate: Compare output with the filter, category, event and exception for a fixed input. No cross-thread ordering is promised.

Resolve the packaged MSTest provider in a fresh consumer. A filtered event must not reach the test output; enabled events must retain their category and level.

Run the [native suite](../../tests/MicrosoftExtensions.Logging.MSTest.Tests/UnitTest1.cs)
with [the repository's test command](../../../../repo/tests/README.md#native-net-suites).
Compare the level, category, event ID, message and exception with the
requested output. The [package test](../../tests/test_contract.py) builds every
target and retains the [nullable compatibility exception](../../src/CompatibilitySuppressions.xml)
for `BeginScope`. This is not a release step.
