# Command results

[ENG-001 and ENG-002](../03-requirements/first-version.md#command-outcomes)
share one result format. The [workflow discussion](../README.md#intent-and-constraints)
informs the choice of structured diagnostics. The examples below are
expected results for acceptance tests.

## Process boundary

For an ordinary recognized invocation, write exactly one UTF-8 JSON object to
stdout, including on a reported failure. Keep progress, logs and child
process output off stdout. A caller needs a complete result and a
matching process exit. A missing or malformed document, a failed
launch or an inconsistent exit cannot establish success.

| `status` | Exit | Meaning |
| --- | --- | --- |
| `ok` | 0 | The command supplied a complete local answer or passed all requested verification checks. |
| `failed` | 1 | The available evidence establishes a rejection, such as an unowned ordinary file or a duplicate Component ID. |
| `incomplete` | 1 | A required observation or part of the requested answer is unavailable. Include any established findings. |

Always include a `diagnostics` array. Use an empty array on success.
Each other result needs at least one diagnostic. Only a lookup with
an established answer includes `context`. Omit unavailable optional
fields. Use repository-relative paths with `/` separators and actual
spelling, with `.` for the root. The two owner-relative project fields
are described below.

## Context

For `eng context scopes/review-adr/tests/test_install.py` in the
[reference checkout](../06-acceptance/first-version.md#eng-001), expect
the test's owner, direct test directory and applicable guidance.

```json
{
  "status": "ok",
  "context": {
    "path": "scopes/review-adr/tests/test_install.py",
    "role": "owned",
    "owner": {
      "kind": "component",
      "root": "scopes/review-adr",
      "id": "review-adr",
      "primaryProject": "src/review-adr/apm.yml"
    },
    "tests": "scopes/review-adr/tests",
    "guidance": ["AGENTS.md", "scopes/review-adr/tests/README.md"]
  },
  "diagnostics": []
}
```

- `path` is the resolved query. When `role` is `owned`, include the
  [typed owner](../../../../repo/docs/01-governance/traceability.md#identifiers-and-references).
  A component has a root, Component ID and owner-relative primary
  project. A group has `kind` set to `group` and its root is the Group Path.
  A joint contract has `kind` set to `joint-contract`, its root and the
  `participants` array of canonical Component IDs in declaration order.
  Neither a group nor a joint contract has an `id` or `primaryProject`.
- For a registered project file, also include `context.project` with
  the owner-relative `path` and Boolean `primary`. Querying the source
  manifest above gives `{"path":"src/review-adr/apm.yml","primary":true}`.
  For group and joint contract projects, `primary` is always false.
- Supply `tests` only for a usable local test root. List applicable
  [guidance](../03-requirements/first-version.md#guidance) in order,
  with the suite README last when applicable. A gap in either can
  leave a known owner in an `incomplete` result. Identify the affected
  path. Missing optional files alone cause no gap.
- A confirmed `configuration` or `deployment` role supplies `path`, `role`
  and `guidance` without ownership fields. After catalog evaluation,
  these roles depend on local evidence. They require no Component ID.
- An ordinary unowned path, confirmed missing path or prohibited route
  gives `failed` without context. If the route itself cannot be read,
  return `incomplete` without context. A competing identity hidden by
  a read failure also makes ownership incomplete. Never borrow the
  parent's answer.
- If the owner's primary is conclusively malformed, an ordinary source
  lookup fails with `missing-identity`. The declaration supplies no ID.
  Inspecting that declaration itself, either directly or during
  verification, remains `incomplete` with `invalid-declaration`.

## Verification

[Layout verification](layout.md) adds placement checks and requests
the verified view. A catalog-only verification does not check placement.

`eng verify catalog` reports the checkout verdict without a context
object. Only [explicitly requested scope evidence](scopes.md) adds a
`scopes` field on success. An incomplete check takes precedence over definite findings.
For example, a scan can find an unregistered client before failing
to enumerate another directory.

```json
{
  "status": "incomplete",
  "diagnostics": [
    {
      "code": "unregistered-project",
      "path": "Client/package.json",
      "message": "The named package has no registration."
    },
    {
      "code": "incomplete-scan",
      "path": "Orders/Restricted",
      "message": "The directory could not be enumerated."
    }
  ]
}
```

A [failed evaluation](catalog-evaluation.md#evaluation-result) prevents
all commands from using the export. A [scan gap](checkout-access.md#completeness)
affects only verification. An unresolved file makes the verdict
incomplete even after a complete scan. Test the [paired results](../06-acceptance/first-version.md#command-results).

## Trace

[`verify trace` and `trace <path>`](trace.md) add `trace` only after
complete success. They share the process boundary above, not the local
lookup's partial-result rule. The [trace diagnostics](trace.md#publication)
are in addition to those below.

[Impact and planning](planning.md) reuse that boundary. A successful
`impact` returns `impact`; a successful `plan` adds `plan` and full
`trace`. Only the clean snapshot operation returns `snapshot`. See
[request diagnostics](planning.md#requests).

## Execution

[Pytest](pytest.md) returns a batch receipt even when one worker
fails or leaves a gap. A bad order (`invalid-execution`) and unavailable
prerequisites (`execution-unavailable`) provide no receipt. A failed
worker gives `pytest-failed`; missing or inconsistent worker evidence
gives `pytest-incomplete`. With both, retain both diagnostics and use
`incomplete`. Native identity fields include absolute observations for
comparison by the same job, not paths to open in a subsequent run.

[Node commands](node.md) use `nodeExecution`, not the pytest
`execution` batch. An invalid order or an unavailable prerequisite
has the same pre-dispatch behavior. Use `node-failed` for a failed
script and `node-incomplete` for missing process or output evidence.
Check both the operation and the native exit.

[.NET test targets](dotnet.md) use `dotnetExecution`. An invalid order
or unavailable prerequisite cannot supply a receipt. A failed native
test process gives `dotnet-failed`; missing process or output evidence
gives `dotnet-incomplete`. Preserve both when applicable.

[Ruby suites](ruby.md) use `rubyExecution`. Keep `ruby-failed` for a
nonzero RSpec exit alongside `ruby-incomplete` for lost delivery evidence.
The receipt identifies the two outputs; it is not the assessment.

For Node, .NET and Ruby the supervisor [reserves](../../src/ProcessRunner.cs)
the step's `*.started` file exclusively before launch. Write the
lowercase SHA-256 of the exact stdin bytes as ASCII without a newline.
The [caller](../../../../repo/scripts/process_receipt.py) must distinguish
a refusal from a lost reply. An explicit pre-dispatch refusal supplies
no native results, even if a marker and a plausible report are present.
Without an identifiable receipt, only a matching reservation can tie
fresh output to this order for diagnostics. It cannot establish launch,
an exit or a pass. Never retry a sent order. This assumes private,
stable storage, unique invocations and trusted processes, not protection
from a writer imitating the supervisor.

## Assessment

For [assess](assessment.md) use `assessment`, not an execution receipt.
Include `checks-failed` for failures and `evidence-incomplete` for
gaps, retaining both as applicable. Only a complete automated pass is
`ok`. Invalid input (`invalid-assessment`) or an unavailable operation
(`assessment-unavailable`) supplies no usable decision.

## Completion feedback

[Agent status](completion.md#reading-the-answer) uses this format.
Only `eng agent hook start` and `eng agent hook stop` adapt to the
[host response contract](../../../../repo/docs/04-contracts/agent-feedback.md#event-interface).
Their exit 0 denotes a handled event even if the host is asked to
continue. It is never a verification result.

## Diagnostics

Use `code` and `path` for programmatic handling. Use `message` for the
specific observation, expected condition and cause when known. Include
`relatedPaths` for competing declarations and name the typed owners in
the explanation. For a rejected argument outside the checkout, identify
the failing segment in the message. For a missing registration target,
use the full registered path in `path` and include a missing ancestor in
`relatedPaths` when it prevented resolution. Omit `path` when there is no valid
repository location. Consumers need no particular ordering of findings.

| Condition | Codes |
| --- | --- |
| Worktree, evaluator or scan could not supply the inputs | `checkout-unavailable`, `catalog-evaluation`, `incomplete-scan` |
| Filesystem observation | `missing-path`, `prohibited-path`, `read-failed` |
| Declaration or deployment evidence | `invalid-declaration`, `unsupported-format`, `unresolved-evidence` |
| Identity and boundaries | `no-owner`, `missing-identity`, `identity-conflict`, `root-conflict`, `invalid-membership`, `invalid-participant`, `invalid-layout` |
| Registration and placement | `unregistered-project`, `registration-conflict`, `misplaced-project` |
| Local test root or guidance cannot be supplied reliably | `test-root-unavailable`, `guidance-unavailable` |
