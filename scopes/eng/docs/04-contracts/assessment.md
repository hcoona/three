# Closed-attempt assessment

[ENG-013](../03-requirements/assessment.md#eng-013) is the automated
decision for one full job. Use the [job driver](../../../../repo/docs/05-design/assessment.md)
rather than submitting an old artifact. This internal operation uses
the selected job CLI. It does not discover a checkout, run checks,
read the catalog or decide merge rights.

## Inputs

Run `eng assess` once at the checkout root with `CI_ASSESS_WORK`
naming a fresh private `assessment-INVOCATION` directory outside the
tree. Require a trusted stable Linux checkout and matching tools.
`order.json` binds the checkout, request (base, head, candidate and
attempt), fresh compact UUID, absolute CLI path and assembly hash,
history completeness and independently confirmed commits. Keep the
order separate from the projected observations. Bindings include:

- `selections`, `outcomes` and `subtests`: per-suite seals at selection and
  observation time; `codes`: the distinct observed exits per process,
  first observation first.
- `references`: at projection seal the configuration pairs for each
  pytest batch, each reported .NET source map and each Vitest reporter
  title map (`nodeTitles`, keyed by test suite, then by case ID). Include
  repeated pairs, configurations outside requirement routes and
  source records not used by any representative witness.
- `setups`: per-field seals for each locked .NET restore and inner
  build before discovery. Include every target's compiler inputs,
  even an empty list for a build-only target.
- `deliveries`: per-command seals of admitted .NET and Node records
  including the issued order, actual exit, receipt and any verified
  command and output references. For each admitted pytest batch,
  seal the `workers` array with all session and timing evidence.
  `nodeRuntimes` binds the runtime
  by version before install. `nodeListings` binds each test label to
  the SHA-256 of its dynamic Vitest list before dispatch.
- [Ruby](ruby.md) binds each order before launch through its digest in
  `inputs`. Include the example locations and descriptions as well as
  IDs. Seal the complete admitted record, including attendance, in
  `deliveries` and the closed `rubyExecutions` in `sections`.
- `sections`: seals of admitted plan, trace and declaration fields,
  closed adapter deliveries and projected requirements. `expansion`,
  `inputs` and `tools`: seals of individual fields at their acquisition
  boundaries. History is an independent selection, not an exit count.

Send the normalized [case evidence](../../../../repo/docs/05-design/ci.md#case-evidence)
as one UTF-8 JSON object on stdin. Keep the pre-assessment failures
and gaps under `findings`. Do not submit a prior decision. A seal
is lowercase SHA-256 of the exact JSON value bytes in the observation,
including array order. The driver encodes each value the same way
when sealing and submitting. Treat digests as identity, not authentication.
Reject duplicate fields, a different supervisor or directory, a reused
slot or an invalid order. Never infer current work from a truncated reply.

## Result

Reserve `assess.started` exclusively. For a judged request return
`assessment` in the [command result](command-results.md#assessment).
Include `request`, `invocation`, `orderHash` and `evidenceHash` of the
exact input streams, `scopeKnown`, `passed`, `checks`, `failures` and
`gaps`. Each check records its own failures and gaps. Include named
processes and suites, not just totals. `scope` reports plan reconciliation;
separate obligations cover evidence integrity, adapter delivery, links
and collector findings. The union determines the automated verdict.

Scope requires the admitted request, trace, known history, full discovery
work and concrete selections. A known selection can still lack an exit,
outcome or required receipt. A failed test can have complete evidence.
Neither a manual review nor a successful validator run repairs missing
work. Presence of a failure does not hide a gap.

Write the same result bytes without the terminating newline to
`decision.json` before delivery. Both the response and the actual
exit must reach the caller. Never retry a sent order. The caller still
checks the current request and publication; these observations cannot
authorize a different candidate, input set or attempt.
