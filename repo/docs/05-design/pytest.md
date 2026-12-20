# Pytest execution boundary

[PLATFORM-005](../03-requirements/engineering-platform.md#platform-005)
refines [native expansion](planning.md#where-finer-selection-becomes-known).
The driver owns the environment roster, attempt and prior selection.
[Assessment](assessment.md) decides the automated result. [eng](../../../scopes/eng/docs/04-contracts/pytest.md) owns
the supervised execution and session integrity. Pytest supplies native
collection, lifecycle events and test observations through its plugin.

## Selection and dispatch

Collect each project once without filtering. Keep module, marker and
test-root checks. Before execution seal the logical phase sets and
disjoint physical work. Every case must occur exactly once. Bind an
execution ID to the attempt, candidate or local workspace, project and
interpreter. Check the job tool again at use. Do not require a valid
catalog for independent checks.

The ordinary and model consumers must not race each other. The one
additional lane may run only explicitly isolated model checks without a
CLI fixture. Its JVMs already have private temporary and state directories.
Do not split an isolated project. This is bounded overlap, not a cache
or a permission to skip tests.

## Model enrollment

[PLATFORM-010](../03-requirements/engineering-platform.md#platform-010)
uses the existing independent worker. The original parameterized
`repo/tests/test_ownership.py::test_tlc` family still requires no
`eng_assembly` fixture. For additional families use the root
[shared manifest](../../../pyproject.toml), not a component manifest
or a second catalog. Under `[tool.eng]`, `independent-tlc` is a list
of distinct literal `path/to/tests/test_module.py::test_function`
names. Use ASCII letters, digits and underscores, with dots and
hyphens also allowed within directory names. Use a module directly
under `tests/` with at least one enclosing directory. No parameter
labels, patterns, arguments or programs. Absence
grants no extra overlap. A malformed list or linked input cannot
authorize a batch.

Use the [native plugin](../../tests/ci_pytest.py) at discovery and
again in each worker. An additional family needs the TLC marker, the
exact module-level function and direct parameters. Require the actual
pytest temporary path and factory, not just those fixture names. Reject
extra fixture dependencies for this lane, including indirect CLI use.
On the locked pytest, check the active fixture definitions against
`DirectParamFixtureDef` and the original tmpdir functions and scopes.
A second registration can share a directory across cases even
when it wraps the same function. Recheck
these internal interfaces on pytest upgrades. Ineligible models stay
ordered. Isolated projects ignore the shared enrollment.

The [supervisor](../../../scopes/eng/docs/04-contracts/pytest.md#enrollment)
checks the request independently before launch. A new approval never
allows overlap between the two CLI consumers. Keep the original model
IDs for selection, including any parameters. In the evidence compare
`order.runtime.enrollmentHash`, the actual worker runtime, assignments,
session and the configuration journal from that physical slot. No
registration substitutes for actual execution.

Review the test body, helpers, fixtures and every parameter of each
enrolled family on changes. Only use private, independent checks.
Dynamic fixture access, shared output and dependence on prior cases
cannot be ruled out by names or a digest. Use [independent review](../02-architecture/adr/0012-review-verification-changes-independently.md),
not a claim that the adapter proves isolation of arbitrary test code.

## Closure

Match the actual receipt to the selection and invocation before
projecting to logical suites. A physical exit is never an exit for
another slot. Keep every successful, failed and missing observation
distinguishable. Reconcile primary phases and dynamic subtests as
[before](ci.md#work-within-one-attempt). Require the exact configuration
and selected parent case in the issuing worker before assigning TLC
evidence. A previous attempt, another shard or a different owner cannot
supply missing evidence. The command's result does not establish that
the whole job passed.

Hold the verified phase bytes until projection. Recheck the live
journal and report a subsequent change or deletion as a gap, but
project the verified snapshot, including child failures and skips.
Check the configuration bytes used against the identified slot.
An unchanged, matching configuration still links to a call in the
verified snapshot. That link does not clear the later journal gap. Do not search an untrusted list for
an already validated worker. A malformed slot must not suppress other
workers or allow a different one to fill the gap.

If the tool is unavailable before dispatch, keep the selection gap and
exercise independent tests for diagnostics only. No second attempt,
installed copy or unbound run can qualify the missing execution. Never
rerun an already dispatched or ambiguously started worker. A failed
process creation is different from a failed exchange after launch.
Missing tool and failed-process results must not hide independent failures.

## Reading an attempt

In `pytestExecutions` use the project path or `.`. The `order` contains
the expected physical assignments. The command exit is in `exit` and
`exits["pytest execution"]` (add the project suffix for an isolated
environment). Check `workers` even on failure. Recheck the order's project, candidate and
attempt against the full plan before closing the job. A consistent
answer for a different order cannot qualify. The job marks conclusive
slots in `closed` and only sets `admitted` for a complete delivery,
including one with a known failed test. No session can clear another
session's failure. For actual test success consult the job's failures,
gaps and phase outcomes.

For shared work compare `repository`, `models` and any `independent`
native exits; for isolated work compare `python PROJECT`. The last two
shared partitions feed the same logical model suite. Compare their
separate `configurations` pairs (configuration path, native case)
with the required inventory and the declared model bindings.
Unqualified sessions may retain phase findings but cannot supply
missing model links. Raw process text stays in the job log. Absolute
paths identify the environment at observation time, not locations
to reopen or execute later.
