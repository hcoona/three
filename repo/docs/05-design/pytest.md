# Pytest execution boundary

[PLATFORM-005](../03-requirements/engineering-platform.md#platform-005)
refines [native expansion](planning.md#where-finer-selection-becomes-known).
The driver owns the environment roster, attempt and prior selection.
[Assessment](assessment.md) decides the automated result. [eng](../../../scopes/eng/docs/04-contracts/pytest.md) owns
the supervised execution and session integrity. Pytest supplies native
collection, lifecycle events and test observations through its plugin.

## Selection and dispatch

Collect each known project once without filtering its cases. Keep module,
marker and test-root checks. An unresolved project is never a source of
tests for a different environment. On that already incomplete run only,
pass all unresolved directories to the plugin for both discovery and
execution, including in a locked sibling. A known nested project retains
its own subtree, not unrelated files in a broken enclosing project.
Exclude matching explicit initial paths (including expanded testpaths)
and ignore that subtree during traversal. Pytest 9 also probes `test*`
directories before collection; during that startup hook only, narrow
its conftest lookup to exclude these paths. Recheck that internal hook
on upgrades. Do not change testpaths or hide overlap with a valid
isolated project. Keep the manifest gap and the entire unresolved
module inventory. Before execution seal the logical phase sets and
disjoint physical work. Every case must occur exactly once. Bind an
execution ID to the attempt, candidate or local workspace, project and
interpreter. Check the job tool again at use. Do not require a valid
catalog for independent checks.

The two [shared CLI consumers](../../../scopes/eng/docs/04-contracts/pytest.md#operation)
must not race each other. Each may overlap at most one non-CLI process
with explicitly isolated models and private JVM state.
Do not split an isolated project. This is bounded overlap, not a cache
or a permission to skip tests.
The full caller may [overlap native work](ci.md#native-overlap) with
the shared exchange. This adds no pytest worker and never applies to
isolated projects or standalone `test-python`.

## Model enrollment

[PLATFORM-010](../03-requirements/engineering-platform.md#platform-010)
uses `independent` by default. The original parameterized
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

An optional `companion-tlc` list under the same table names a subset
of `independent-tlc` using the same syntax. It cannot include the
original family above. An absent or empty list changes nothing.
For an eligible additional family in that subset choose `companion`
**instead of** `independent`. A first-wave grant alone never authorizes
a second-wave neighbor. No eligible companion means no such process.
A nonempty companion requires all four shared slots; a rejected order
is not a reason to try another layout.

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

Review the test body, imports, helpers, fixtures and every parameter of
each enrolled family on changes. Check both pairs: for example, a test
may safely share the first wave but depend on a file that an ordered
model writes. Moving it can also advance expensive searches into
native builds. Only use private, independent checks.
Dynamic fixture access, shared output and dependence on prior cases
cannot be ruled out by names or a digest. Use [independent review](../02-architecture/adr/0012-review-verification-changes-independently.md),
not a claim that the adapter proves isolation of arbitrary test code.

## Worker hints

In a shared execution, look for `pytest hint` on the log channel.
For example, `models setup 17/64` (with `:models` following the
invocation ID) refers to position 17 of the 64 assigned cases, not
17 passing tests. Compare the SHA-256 with the exact UTF-8 pytest
node ID. The digest is a lookup hint, not authentication or secrecy.
A setup report may record failure. The last teardown does not establish
session completion. Even an unqualified diagnostic run can print hints.

After matching collection, the [plugin](../../tests/ci_pytest.py)
samples at most 64 assigned IDs, including both ends. For a list of
size `n`, take the distinct zero-based positions
`floor(i * (n - 1) / 63)` for `i = 0..63`. This covers every case for
`n <= 64`. Use the assignment, not the order of callbacks. For each
sampled parent, after writing, closing and hashing a setup or teardown
row, consume that phase's key and try one stderr write. No child
reports, raw IDs or outcomes. Allow at most 128 writes of at most 192
bytes per worker. Loss or a short write of this optional message does
not retry it. The [normal drain](../../../scopes/eng/src/ProcessRunner.cs)
still applies, including gaps on stream failure. This is not a
heartbeat: long intervals and interleaved logs are possible.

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

Compare the native `item.path` set at discovery, sealed in
`inputs["pytest selection"]` (append the project suffix for an isolated
run), with the union of that project's worker `session.modules`. A
module can contribute to multiple slots. Require every planned module
in the appropriate project. Do not infer the files from displayed IDs.
For the companion also compare its own reported module set with the
[explicit family paths](../../../scopes/eng/docs/05-design/pytest.md#second-wave).
An ordered sibling may report the same file but cannot supply it.

For shared work compare `repository`, `models` and any `independent`
and `companion` exits; for isolated work compare `python PROJECT`.
All model slots feed the same logical suite. Compare their
separate `configurations` pairs (configuration path, native case)
with the required inventory and the declared model bindings.
Unqualified sessions may retain phase findings but cannot supply
missing model links. Raw process text stays in the job log. Absolute
paths identify the environment at observation time, not locations
to reopen or execute later.

## TLC inputs

[PLATFORM-012](../03-requirements/engineering-platform.md#platform-012)
protects the native observation before the worker seals its journal.
With TLA+ Tools 1.7.4, passing an absolute path to a generated module
can make the checker read a configuration next to that module instead
of the one in the working directory. The two runs can even have the same
state count. Use [run_tlc](../../tests/tlc.py) with simple stems and
the owner's `verification/` as the working directory. Keep the selected
regular configuration there. Resolve local modules in that directory
and `specs/`, adding only explicit participant specs. Reject ambiguous
module names. Use a private JVM directory for each call.

To replay observations, pass `replay=` a nonempty list of records, not
a path or TLA+ source. Use identifier keys, booleans, small integers,
simple strings (ASCII letters, digits, hyphens and underscores, including
the empty string), lists and nonempty nested records. The helper adds
a fresh private `TlcReplay` module extending the requested model and
defining `RecordedRows`. Bind it with e.g. `Records <- RecordedRows` in
the owner's configuration. For a finite witness search, put
`CHECK_DEADLOCK FALSE` there only when exhaustion means no match.
The test must check the exact witness property and exit; an arbitrary
violation or tool failure is not a witness.

Replay and `trace=` output are separate single-worker modes. For
large exhaustive checks `workers=2` through `4` use that many native
threads with `-lncheck final`, still checking temporal properties. Keep
the normal TLC defaults otherwise. Neither option starts a pytest
session or expands enrollment.

For a single TLC worker, including faults, trace producers and replays,
pass `-XX:CompileThresholdScaling=2.0` to that JVM only. This
[delays compilation](https://github.com/adoptium/jdk25u/blob/1513e3f76ff3526c24d7d8610b38872fd653ab1f/src/java.base/share/man/java.md#L1830-L1838)
on the locked HotSpot VM. Short processes can spend less CPU on JIT
work; a long search can take longer. Keep all tiers available. Do not
choose the profile by case or expected duration. Multiple TLC workers
keep the default thresholds.

Only the isolated TLC process uses `-XX:UserThreadWaitAttemptsAtExit=0`.
On the locked Temurin 25 JVM this removes a [final wait for user threads in native code](https://github.com/adoptium/jdk25u/blob/1513e3f76ff3526c24d7d8610b38872fd653ab1f/src/hotspot/share/runtime/vmOperations.cpp#L497-L596).
It occurs after [TLC flushes its output](https://github.com/tlaplus/tlaplus/blob/5a47802b5c391f59ecdd44117981f4ff8c0656ba/tlatools/org.lamport.tlatools/src/tlc2/TLC.java#L1118-L1136)
and Java runs shutdown hooks. These checks need no asynchronous native
writes at that point. Recheck that assumption when changing tools.
Keep the subprocess timeout and wait for both exit and all output;
neither a trace row nor a final message establishes completion.

A configuration link records use, not a pass. On the locked checker
require parsing of the expected module paths and either completion or a
native violation (exit 0 or 10 through 14). An invocation alone, a parse
failure or a timeout does not count. Preserve the
process result for the caller. This relies on the selected tools, a
stable checkout and trusted tests, not on authenticating the producer.
Review the property, input projection and coverage against the contract.
