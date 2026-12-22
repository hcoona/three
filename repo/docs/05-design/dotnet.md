# From locked restore to .NET evidence

[PLATFORM-008](../03-requirements/engineering-platform.md#platform-008)
refines the [full plan](planning.md) for [native suites](../../tests/README.md#native-net-suites).
Neither an outer build nor matching test names identify an inner
executable. Use the matching [target supervisor](../../../scopes/eng/docs/04-contracts/dotnet.md).
Trust a stable checkout and native tools, private storage and regular
files. Dependencies, build logic and tests execute code. Keep secrets
out of the checkout and test data. Digests identify bytes, not producers.

## Selection

Use the Git project and C# inventories independently of MSBuild.
Full CI pins the merge and uses the existing job CLI. A local
`test-dotnet` identifies the working tree, not a clean commit. Build
one direct supervisor and use a fresh attempt. Include uncommitted
edits and non-ignored additions. The optional `--report PATH` needs
a new file outside the checkout. It is not a full plan or verdict.

For each project use locked Release restore in a unique artifacts
directory. Check project, SDK and settings. Retain the ordered
frameworks before the inner builds. Keep each framework's build
observation and its own compiler inputs, even for a helper. Use all
three MSBuild test flags and the evaluated package references, not
a project name or the output that happens to exist. One target
cannot take another's executable. Record the test payload before
discovery, including DLLs, runtime JSON, shared objects and PDBs.

Check the actual discovery commands against the original target and
record their exits. Use [native identities and source evidence](ci.md#work-within-one-attempt).
A failed build or list command is not a test exit. Do not issue a qualifying order
for an ambiguous selection. A repeated MTP JSON identity field
prevents selection. For an otherwise readable list with repeated
UID rows or no rows, preserve the gap and run only once for diagnostics. A source metadata problem alone must not
hide the selected cases or the native run. Seal the selection before
dispatch. The CLI checks the binding to the raw listing and launch
inputs, not an independent implementation of discovery.

## Transfer and closure

[DotnetDelivery](../../specs/DotnetDelivery.tla) abstracts two test
frameworks with the same case and a separate build-only target. The
ordered plan is the restored selection. Setup and discovery stutter
within build and seal. A failed prerequisite closes an unavailable
slot. Compare each issued command with the build and both exits; a
missing or wrong receipt cannot qualify by case name. No tool or a
definite failure before sending the request permits one diagnostic run
with a permanent gap. Never repeat a sent request, rebuild the job
tool or switch adapters. Continue later targets even after a failure.
Progress assumes finite native work and eventual scheduling and EOF.

Consume the TRX snapshot once. Compare the supervisor's digest with
those bytes, not a later read. A conflicting seal excludes the output,
even if command evidence is also missing.
For each result check its execution and test ID against the corresponding
definition and exact `TestMethod` code base, not the lowercased storage
name. For VSTest also match the definition name to the complete
reported test name. Keep MTP on its selected UID, not the display name. Require terminal run
evidence as well as complete case coverage. Do not accept DTDs or
import general external reports. Preserve attributable failures even
when another row, the summary or the delivery is incomplete.

The [projection](../../scripts/trx.py) supports the flat UnitTest
reports of the pinned runners. Results, definitions and the summary
belong directly to the run. A displaced record, nested result set or
unsupported entry in a result or definition table leaves a gap.
Do not take a pass from a nested row or guess its identity from its
parent. For diagnostics follow only `InnerResults/UnitTestResult` edges
from this run's direct results. Each failed unit needs its own exact
binding to a direct definition. Never join another run's records or
arbitrary embedded data to this target. Reconcile the direct definitions,
counters and summary independently: an unbound child must not hide a
failed run summary. Repetition of the same flat outcome remains
idempotent. These checks cover the records used for qualification,
not arbitrary TRX extensions.

For a fixed snapshot this is an order-independent projection.
In [DotnetDelivery](../../specs/DotnetDelivery.tla), an unsupported
shape clears `complete` even with a valid receipt. An attributable
failure also sets `failed`. These correspond to the `partial` and
`both` cases of the [oracle](../../verification/DotnetDeliveryOracle.tla).
[CI-003](../06-acceptance/ci.md#ci-003) distinguishes conflicting
observations from repeats. No new work is dispatched to settle either.

Inspect `dotnetSetup` for project and host observations, restore,
build and discovery, including their separate process results. For
each test label in `expansion.builds`, inspect `dotnetExecutions`
for the sealed order, native receipt and admission. Compare the
corresponding job tool, `selected`, `outcomes`, `nativeLocations`
where required and both `exits[LABEL]` and `exits["eng " + LABEL]`.
Use `failures` and `gaps` together. A failed test can be fully
accounted for. Do not include raw TRX, SDK diagnostic streams or
environment dumps in the saved evidence.
