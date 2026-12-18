# Diagnosing missed or duplicate reloads

Start with [RELOAD-001](../06-acceptance/reload.md#reload-001). This is
a local reproduction, not an instruction to operate a cluster or load a
real configuration. Only the temporary consumer enables the options
package's [legacy formatter](../../../scopes/MicrosoftExtensions.Options.DedupChangeExtensions/README.md).
Use its fixed, trusted settings only.

1. Find the failed plan in the pytest log: first and second writes,
   second-write boundary and injected outage. Check the candidate, suite
   exit and `subtests` in the [attempt report](../05-design/ci.md#case-evidence).
   Counts cannot identify a wrong order. The subtest's `system` label
   distinguishes a forbidden service step, an incomplete schedule and
   a monitor still behind at the fence. Even `caught up` can accompany
   a component-order mismatch.
2. To keep fresh diagnostics, run
   `mise exec -- uv run --locked pytest -vv -o tmp_path_retention_policy=all repo/tests/test_reload.py::test_watched_options`.
   Compare `expected.txt` and `observed.jsonl` by plan in the test's
   temporary directory. Use `system/edges.txt` for the independent
   [service view](../05-design/reload.md#replay-in-both-directions).
   Check the first difference, not just the total.
3. If an update vanished, compare the successor's `arm` with `open`
   and the second `write`. A late baseline can hide the update. If a
   callback is extra, compare the sampled value with the last one. Two
   `sample` events but only one `notify` can be correct.
4. A schedule that never reaches a cut is incomplete, not a successful
   empty history. Check polling and the captured transport response before
   changing timeouts. If the observation falls outside the
   [bounds](../04-contracts/reload.md), revisit those assumptions and
   preserve the distinguishing input before accepting a changed contract.
