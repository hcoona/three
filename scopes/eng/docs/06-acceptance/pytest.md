# Native execution cases

## ENG-010

Refines [ENG-010](../03-requirements/pytest.md#eng-010) via [RunAsync](../../src/PytestExecution.cs): close each assigned process and compare its bound session before publishing a batch.
TLA+: [Publish](../../specs/WorkerBatch.tla) → [ExactBatch](../../verification/WorkerOracle.cfg)

- [Replay](../../tests/test_execution.py) successful, failed and incomplete
  sessions. Preserve a failed case before a damaged tail. Interrupt the
  native finish hook after the last passing teardown and exit zero;
  a complete set of phase IDs does not supply the missing finish.
  Include a caught zero-status interruption at the final test and one
  raised by an outer wrapper after the inner finish hooks returned.
- Replace observations with those of a previous successful invocation with
  the same IDs. Exchange partitions and vary the actual collection or
  interpreter. Require the current worker identity on each observation.
- Check real overlap with a synchronization point, not elapsed time alone.
  Require separate channels, at most two active processes, the ordered
  shared tool consumers and the same complete selection. Exercise a
  failed neighbor, missing executable, long output, installed tool,
  mismatched order and locked isolated project. Block one launch and
  fail the log destination in the same run. Retain the other two exits.
- Compare the [job evidence](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-005);
  CLI execution success does not discharge a manual obligation.

## ENG-014

Refines [ENG-014](../03-requirements/pytest.md#eng-014) via [ValidateAsync](../../src/PytestExecution.cs): before sealing the batch, require every additional independent family to be authorized by the current manifest and match the original assignments.
TLA+: [MaySeal](../../specs/ModelEnrollment.tla) → [ExactAdmission](../../verification/EnrollmentOracle.cfg)

[Replay the gate](../../tests/test_enrollment.py) with the original
family, eligible additional work, an ineligible fixture, an independent
failure and a fixture change after discovery. Compare refusal with
an admitted incomplete run. Rewrite the discovery and order together
to claim one unapproved case. Change the root input without changing
the approved set. Reject a missing digest, linked manifest, malformed
entry, duplicate enrollment or changed assignment. Preserve the
[worker controls](#eng-010) and [native cases](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-010).
