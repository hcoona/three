# Worker refinement

The [execution protocol](../../specs/WorkerBatch.tla) starts after one
tool selection. The [caller](../../../../repo/docs/05-design/pytest.md)
checks the actual executable and fixes the discovery inventory.
No step in the adapter invokes the top-level verifier or builds a reader.

1. Validate a complete job order before any dispatch. Assign one channel
   per physical process. Order decoding and creating private files stutter
   until the work is sealed. Reject an invalid order without launching.
2. Launch fixed argument lists and drain both output streams concurrently.
   The independent lane has no selected CLI fixture. Join the first wave
   before the remaining model consumer. Failure of a process cannot cancel
   the attempt to run an independent neighbor. Reuse no evidence or
   temporary directory across calls.
3. Observe the native collection and terminal hook, including worker
   identity. Compare those observations with the sealed selection and
   the actual process exit. Observe whole hook calls through pluggy,
   including unwinding later-registered wrappers. The pinned pluggy
   adapter requires its call monitor to remain outermost for the test
   loop, finalization and command return. Another monitoring layer can
   interrupt after an inner observer has seen zero. If the dispatch
   boundary changes or cannot be identified, withhold completion.
   An interrupt before
   finalization invalidates completion even if the runner maps it to
   exit zero. An incomplete journal, foreign ticket,
   changed interpreter or missing terminal observation is not completion.
   Only the current session can contribute a successful observation.
4. Report after closing all slots, not on the first passing process.
   Keep failure and incomplete coverage separate. The parent retains
   the native observations for the [case comparison](../../../../repo/specs/CIProtocol.tla).
   Publication is the visible step. Progress assumes finite inputs,
   terminating children, eventual stream EOF and a responsive host.

This model does not authenticate a dishonest checkout, prove Python
test behavior or select a safe arbitrary parallel workload. Exercise
the real runner and the [delivery boundary](../06-acceptance/pytest.md#eng-010).

## Admission refinement

[ModelEnrollment](../../specs/ModelEnrollment.tla) refines the seal
of the existing worker protocol. The [native classification](../../../../repo/docs/05-design/pytest.md#model-enrollment)
and the checkout determine the proposed and approved families.
Decoding the order, matching the native inventory and checking the
root manifest stutter until `Gate`. `MaySeal` requires the same
assignment, current enrollment and a subset, not merely an intersection.
A missing grant for an additional family gives a terminal refusal
without starting a worker. No configuration evaluation through the
catalog is involved.

After admission the original dispatch, isolation, closure and progress
rules apply. The execution plugin must still match the actual cases
before running them. A later change of fixture that transfers a case
between slots leaves both sessions incomplete; no task can supply a
different slot's result. The [assessor](assessment.md) checks delivered
runtime identity and session seals, not a second discovery.
