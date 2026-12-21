# Node execution cases

## ENG-011

Refines [ENG-011](../03-requirements/node.md#eng-011) via [RunAsync](../../src/NodeExecution.cs): check the member step and runtime before launch and wait for independent exit, streams and required output before publication.
TLA+: [Publish](../../specs/NodeStep.tla) → [ExactStep](../../verification/NodeOracle.cfg)

Use the [process controls](../../tests/test_node_execution.py).
Exercise all five steps, including typecheck with and without test
inputs. Repeat the same case under another runtime and a different
candidate with the same tree. Substitute a manifest, selected list,
executable, runtime under pnpm or output location. Reject the change
before it can authorize execution. Test an existing report without a
launch marker, and a marker without the report. Keep arbitrary case text out of the
arguments. Contrast a completed failed test with a missing or changed
report. Exercise both stream orders and loss of the log destination.
Place non-executable files before both programs on PATH. Require the
selected executables. Claim a different delivery file from the script
and require rejection before launch; restore the matching order.

Compare the direct and installed CLI with the [job consumer](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-006).
Native doubles exercise the protocol without adding Node as a template
dependency. Separately check a real locked workspace before cutover.
