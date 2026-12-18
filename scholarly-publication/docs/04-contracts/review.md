# Mechanical review publication

[PRINT-002](../03-requirements/publication.md#print-002) distinguishes
a completed blocking review from an operational failure. The
[observer](../../verification/ReviewOracle.tla) fixes a finding and
fault per attempt. Forgetting them and the observation at rename must
leave an allowed [protocol](../../specs/ReviewPublication.tla) step.

| Boundary | Runtime observation |
| --- | --- |
| Start | The final path is absent; the synthetic publication is stable. |
| Render | Count a completed local browser PDF, not a call site or an entry in the final JSON. The two paths must be distinct. |
| Assess | Fail before building evidence, or complete the decision privately. A changed PDF geometry supplies a real blocking finding. |
| Publish | Inspect the candidate at the single rename: complete evidence and, only on pass, the release index. The destination must still be absent. |
| Abort | An injected fault before either render, at assessment or at rename returns 2. Neither a final directory nor abandoned staging data may remain when cleanup works. |

The seven cases cover successful and blocked publication (exits 0 and
1), both decisions interrupted at rename and three earlier interruptions
on clean input. The remembered offer is what was ready **before** rename,
not a path that may remain after a failed attempt. No branch changes
the publication or grants human approval. This check assumes a fresh
target with exclusive access; it cannot guarantee crash safety or
cleanup when removal itself fails.
