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
