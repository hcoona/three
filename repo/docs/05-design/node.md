# From Node selection to retained evidence

[PLATFORM-006](../03-requirements/engineering-platform.md#platform-006)
applies [CI evidence](../04-contracts/ci.md) to the
[workspace contract](../../tests/README.md#nodejs-workspaces).
The first pytest operation cannot supervise pnpm: a member script,
a compiler listing and a Vitest report have different completion
conditions from a pytest session. Planning does not run any of them.

## Dispatch and closure

The driver fixes the clean commit and runtime roster. Use a different
fresh clone for every runtime and attempt. Use mise's project selection for Node and pnpm.
Require the selected pnpm executable on the member PATH, not an
unrelated shim from the Node directory. Check both versions before
a frozen install and take members from pnpm, excluding the workspace
root. Record each member's ordered commands. Discover Vitest cases
dynamically immediately before the test step; earlier steps may prepare
the project. Do not use results to create a missing selection.

Use the single selected job tool for each [member command](../../../scopes/eng/docs/04-contracts/node.md).
The command binds the subject and inputs and supervises the native
process. Keep the CLI and native exits distinct. Project the verified
output bytes into the existing file, phase-independent case and
delivery checks. Never attribute a discovery exit to a script that
did not start. A decodable, subject-bound receipt can establish a
native exit even if the surrounding response is malformed. Retain
the exit and reject admission. For example, a duplicate envelope status
or diagnostic field cannot erase a unique receipt's exit or its positive
output conflict. A repeated execution key or ambiguous receipt cannot
supply that process. An ambiguous or foreign order cannot
identify that process. Neither an output contradicting its sealed digest nor
a failed foreign-clone report can supply a current case failure.
An absent reply or unusable output digest can leave independent
findings from the fresh runtime-scoped output, but cannot qualify
the command. Only a valid and contradictory digest establishes a
byte mismatch. A compiler listing names effective inputs; Vitest
results use paths in this runtime clone and nested names relative
to the member's tests. A report from a previous clone, even for the
same commit, cannot supply an observation. A current file whose name
makes the case separator ambiguous still supplies file-level failures
and bounded diagnostics, never case credit. The private storage and
native tools are trusted, not authenticated by a hash.

For a [direct delivery witness](../../tests/README.md#nodejs-workspaces),
record the path before dispatch and require the supervisor to check
the exact package script against that order. Bind only a successful
admitted process on every selected runtime. Other scripts still run;
neither a script argument nor a conditional branch proves that the file
ran. This assumes ordinary pnpm and Node execution in the trusted
workspace, not arbitrary command rewriting. For both delivery and
Vitest, identify one selected member whose direct suite contains the
file. Never split at a directory named `tests` in the owner or inside
the suite.

Close every issued step against the original job. Recheck the
selected tool and payload, projected cases and compiler inputs,
not only the presence of a process record. The local caller
uses the same Node closure as CI. Full CI also matches the plan,
including all runtimes and conventional files. Missing, extra,
conflicting, unreadable or misdirected observations leave gaps.
Keep independent current failures and subsequent checks. With no
selected tool or a definite failure to start the supervisor before
sending an order, retain a permanent gap and run available independent
checks only for diagnostics. If successful discovery produced
duplicate IDs, an empty list, an ambiguous file separator or IDs that
cannot cross the UTF-8 boundary, preserve the gap. Keep identifiable cases; never repair
an invalid name into another case. Run the
unfiltered native test script once for diagnostics. This retains
independent failures without issuing an ambiguous order or giving
the observations authority to pass. Never dispatch twice after a lost answer.
An incomplete plan cannot pass or cancel otherwise independent work.

[NodeDelivery](../../specs/NodeDelivery.tla) models two ordered steps
in one attempt. A runtime, member or input mismatch changes the subject.
Preparation and transport stutter until sealing and dispatch. Projecting
the current findings precedes continuation. Closure compares the expected
commands, including unavailable slots. Progress assumes finite selections,
terminating observations and eventual host scheduling. A missing unique
selection, like a missing tool, cannot supply a bound process. A
failed diagnostic run supplies a separate finding alongside that gap.

## Diagnostic projection

[PLATFORM-007](../03-requirements/engineering-platform.md#platform-007)
retains useful native detail without uploading raw logs. A failed
Vitest assertion may have several `failureMessages`; use the first
usable one. For a file-level error use its `message`. Keep the failing
identity even if no safe message exists. Use the test-file frame when
available, not an arbitrary stack path. Report missing, withheld and
shortened detail explicitly. Keep process-only failures distinguishable
from assertion failures. Process text belongs in the job log.

Run in a trusted, secret-free environment. Do not put private values
in test names, fixture data or exceptions. Normalization is bounded
defense in depth, not general detection of sensitive information.
Treat retained strings as data, never terminal commands, markup,
automation inputs or proof of the cause. A fault control demonstrates
the retention mechanism, not the cause of a different incident.

Keep at most 20 distinct detail entries per member command, with an
omission count beyond the budget. Use the first safe, nonempty
headline (up to 512 characters). Omit traces and screen the whole
headline before truncation. Discard oversized messages (over 65,536
characters). Continue to the next message when one is withheld.
If none is usable, distinguish withholding from absence. Remove ANSI
color formatting, replace the member directory by `<member>` and
withhold suspicious text such as credential markers,
URLs and other absolute paths. Keep an exact member test file location
as line and column when found, including anonymous async frames. For longer IDs use a SHA-256 reference
to the full UTF-8 item in the failure set, never a partial identity.

## Reading a report

For local work use `test-node --report PATH` on a clean commit. PATH
must be new and outside the checkout. The shorter invocation prints
diagnostics without creating a permanent file. In full CI keep using
the [single job artifact](ci.md#case-evidence). After cleanup:

- Match `request` to the candidate and attempt, then `nodeSetup` by Node
  version. Compare observed programs, install and membership exits,
  member manifests and command lists, dynamic discovery exits and
  `expansion`. Each version has its own invocation and clone. A failed
  prerequisite probe, installation or membership query has its own
  setup identity. It is not an unexpected member command.
- Look up `nodeExecutions` by `node VERSION MEMBER STEP`. The order
  identifies inputs and the actual member. Check the native receipt
  and `admitted`, then both `exits[LABEL]` and `exits["eng " + LABEL]`.
  A failed native command can still be admitted as evidence. Compare
  `inputs["eng " + LABEL]` to the original build and check every
  selected test against `outcomes`, `failures` and `gaps`.
- For Vitest, `nodeTitles` binds each selected ID to its reporter
  `title` on this runtime. Compare that exact title, not the last
  segment of a name joined with ` > `: a title can contain the same
  separator. Conflicting title observations leave a gap.
- Under the same label, `nodeDiagnostics` records `items` and
  `omitted`. Look for a case (`FILE::NESTED TITLE`), a file or a
  process. `detail` distinguishes `summary`, `shortened`, `withheld`,
  `unavailable` and `job-log`. Do not infer success from absent text.
  Absolute tool and checkout paths are historical identities only.
