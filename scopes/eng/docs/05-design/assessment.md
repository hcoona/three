# Assessment refinement

[AttemptVerdict](../../specs/AttemptVerdict.tla) extends the repository
[CI protocol](../../../../repo/specs/CIProtocol.tla). The CLI consumes
a closed collection. Discovery, collection order and waiting for the
last native answer occur outside this operation. Decoding and checking
its order stutter before the abstract decision.

1. Match the [two inputs](../04-contracts/assessment.md#inputs). The
   admitted plan and verified trace establish required scope. Establish
   messages from confirmed history; compare the work actually dispatched.
   Derive every expected process and suite from the plan and native
   expansions, including separate supervisor exits. A helper contributes
   a build, never a test exit. Require both directions of the comparison.
   On each Node runtime, match the full planned conventional file set
   to the member test lists and the file parts of selected Vitest IDs.
   A file must belong to one member, with both compiler and test steps.
   Count the file once across its cases, not once across the runtimes.
   Keep nonconventional dynamic cases in the case comparison. For
   pytest match each project's sealed discovery modules with the union
   of its physical session modules. Require coverage of the project's
   plan with no modules borrowed from a different environment.
   Compare the nonempty selection of each required logical suite
   (`repository` and `models`, or `python PROJECT`) with its assigned
   phases. Neither surviving assignment keys nor replies define that
   roster. Missing assigned work makes `Know` false even with all
   results present. A missing reply alone leaves a delivery gap,
   not a lost selection, if assignments and module coverage remain intact.
2. Match observations to the selected request and tool. Use the native
   adapters' admitted evidence and reported case identities. Compare
   assignment, delivery, exit and source links, not a second parser for
   TRX, pytest phases, Vitest files or build logs. Check each projected
   case against its selection. Missing, inconclusive, conflicting or
   extra results leave gaps. Keep identifiable failures including on
   unexpected items. Check child findings against the parent projection;
   siblings are not contradictory observations of the parent.
3. Compare the complete declaration inventory and the observed witness
   links. The language adapters locate tests; only bound, selected and
   observed cases or delivery processes can support coverage. Manual
   obligations must survive with their reasons, not automatic approvals.
   For a Python witness, identify the physical assignment for the native
   node. Its session must report both that case and its declared module,
   even when three slots supply the model suite. Expect optional exits
   from the sealed assignments, not from the workers that replied.
   Compare both late starts against each first-wave end on the batch
   clock. Require the [supervisor's grant check](pytest.md#admission-refinement)
   and matching enrollment digest through every session, not a new
   interpretation of live fixtures.
   For Node, match the suite against the selected member on each runtime.
   Require the direct delivery file in the admitted order and the
   corresponding successful exit, or the matching Vitest observations.
   The sealed reporter title must match the witness exactly. A suffix
   of a flattened display name is not evidence of a leaf title.
   For a C# witness, treat each matching (suite, native ID) pair as a
   required item. On the fixed selection, each test target compiling
   that file must have a complete usable source map. Compare all pairs
   for the reported file and method, not one example. Another target
   can legitimately report different methods for the same file. This
   is a set comparison, independent of row order; the [runner](../../../../repo/docs/05-design/ci.md#work-within-one-attempt)
   supplies the identity, not a title parsed during assessment.
4. `Decide` combines the check summaries under the single current
   request. The exact subject, failures and gaps travel together.
   Serialization and output precede the [caller's use](../../../../repo/docs/05-design/assessment.md#using-the-result).
   No evidence collection after closure can silently change the verdict.

The model abstracts identities and evidence references. An incomplete
history, missing plan or lost selection makes the scope unknown. A
missing manual declaration represents a lost reference, not automation
of the manual check. The real tests separately exercise malformed
input and post-seal changes. The finite comparison assumes trusted
native facts, eventual process completion and stable private storage.
