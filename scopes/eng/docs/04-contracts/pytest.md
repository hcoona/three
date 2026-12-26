# Bound pytest execution

[ENG-010](../03-requirements/pytest.md#eng-010) is the native execution
handoff, not another discovery or a command taking arbitrary arguments.
For normal local use run `mise exec -- uv run --locked -m repo.scripts test-python`.
Full [CI](../../../../repo/docs/05-design/ci.md) uses the same adapter.
Both select and check the direct tool first. Only use a trusted checkout,
native environment and fresh private job storage. This is not a sandbox.

## Operation

`eng execute pytest` consumes one UTF-8 JSON order on standard input.
The caller enters the selected project, supplies its prepared external
workspace and native environment and waits for the command's output
and exit. This worker operation needs neither a second Pkl export nor
a successful plan. A rejected plan can never pass CI; independent work
must still be observable. Do not use this operation as a full verifier.

Bind the attempt, candidate (or local worktree), project, fresh execution
ID, discovered interpreter and pytest identity, and distinct case IDs
per physical assignment. Never take a program, command line or test
expression from a case name. Disallow repeated, missing, overlapping
or empty assignments. Match the actual collection to each assignment
before running its cases. Keep working directory, interpreter and
plugin observations with the execution.

| Physical slot | Work and completion |
| --- | --- |
| `repository` | All regular cases. First shared CLI consumer. |
| `independent` | Optional, only explicit independent TLC cases. No CLI handoff. |
| `models` | Remaining TLC cases or the entire model suite without a split. Second CLI consumer. |
| `companion` | Optional, separately enrolled independent TLC cases. No CLI handoff. |
| `isolated` | All cases in a separately locked pytest project. Runs alone. |

Shared work starts with `repository` and any `independent`. After
both terminal observations, including handling of both output streams,
start `models` and any `companion`. Only slots in the same wave may
overlap. A companion requires the full four-slot layout. Publish after
joining the last wave. Give each process private pytest
cache, temporary storage, phase report and model report when applicable.
Attempt every assigned process once, including after a failed neighbor.
Do not consider a worker complete before observing its native session
finish, process exit and both stream closures. A launch failure is a
gap, not an exit. A missing session finish leaves a gap even with exit
zero. Reject stale or misrouted evidence before combining reports.

Use the locked pytest and pluggy versions. A later pluggy monitor
around the [observed lifecycle](../05-design/pytest.md) is unsupported:
the adapter requires the dispatch identity established by pluggy's
`add_hookcall_monitoring`. Recheck the `_inner_hookexec` observation on
upgrades. The adapter does not replace the dispatcher or recover
completion from a partial hook chain.

## Wire fields

The [driver](../../../../repo/scripts/ci.py) sends a project order, not a
report to import. These internal names evolve with the matching checkout:

- `checkout` is the absolute caller-selected root, `project` is `.` or
  the relative locked test project. Match the actual working directory.
  `candidate` must identify HEAD by full object ID in CI. Only the
  narrower development operation uses the literal `local`.
- `attempt` identifies the job. `invocation` is a fresh compact UUID
  per project collection. `tool` and `assemblyHash` identify the selected
  entry by absolute path and lowercase SHA-256 in addition to the caller's
  full payload comparison. A matching digest alone is not a selection.
- `runtime` contains the native `directory`, `python`, `executable`,
  `prefix`, `pytest` and `plugin` observations. `assignments` maps
  slots to nonempty lists of unique native node IDs. Compare with
  `selection.json` in the private `CI_PYTEST_WORK` and with actual
  execution. The environment selects `CI_PYTEST_PYTHON` for shared
  tests or `UV_PROJECT_ENVIRONMENT` for the isolated locked uv run.

## Enrollment

For a shared project with [additional model approvals](../../../../repo/docs/05-design/pytest.md#model-enrollment),
`runtime.enrollmentHash` identifies the exact root `pyproject.toml`
bytes by lowercase SHA-256 when the list is nonempty. Carry that value from discovery through
the order and the worker sessions. Do not use it in an isolated
project. The original independent family remains available without
additional permissions.

[ENG-014](../03-requirements/pytest.md#eng-014) requires a matching
manifest for additional independent work. Verify the root input and
literal family membership before launch, as well as the existing
discovery agreement. Only the parameter suffix is opaque. Check the
[wave-specific grant](../../../../repo/docs/05-design/pytest.md#model-enrollment)
for every additional non-CLI case. A companion family cannot also be
assigned to the first non-CLI slot. A different fixture can disqualify
a case from both; the model then stays in `models`. Refuse an
invalid order without issuing a worker. A failure after launch cannot
be retried as a different partition. Retain the session and actual
exit observations of the other workers.

## Result

Write one [result](command-results.md#process-boundary). Native logs go
to stderr, never protocol stdout. An invalid order gives diagnostics
without execution. Otherwise return `execution` with the subject and
one observation per slot, including failures and gaps when available.
An incomplete observation prevents a pass even alongside a known
failure. Do not replace native exits with the CLI exit or an aggregate
exit. A successful execution establishes only the requested sessions;
the [attempt](../../../../repo/docs/05-design/pytest.md) must reconcile
individual phases, dynamic subtests, configurations and all other work.

Compare the returned `order` and each element of `workers`. Inspect
`slot`, `ticket` (invocation and slot), `startedMs` and `endedMs` on a
single elapsed clock, `drained`, native `exit`, `failed`, `gaps` and
the native `session` when present. A session includes the same ticket,
runtime, collected `cases`, the distinct absolute `modules` paths of
those cases, `finish` after the session hook, `returned`
after native command cleanup and the `phaseHash` of the emitted bytes.
The worker's `phaseHash` and `configurationHash` attest only to the
observed journals at closure, not to a trusted producer. An absent
configuration journal hashes as empty. Only exits 0 and 1 can close
ordinary sessions. A skipped phase can be accurately reported by a
complete session and must still leave a job coverage gap.
