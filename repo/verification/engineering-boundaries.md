# Engineering responsibility audit

Use this with [ADR-0014](../docs/02-architecture/adr/0014-engineering-authority.md).
Review **one boundary per decision** and look for other ways to reach
the same decision. A valid index is not evidence that every caller uses
the right implementation. This audit covers the shared engineering paths,
not the semantics of every product or host configuration.

## Decision to observable failure

| Active decision | What to try in a disposable checkout | Remaining boundary |
| --- | --- | --- |
| [0004: packaged tool](../../scopes/eng/docs/06-acceptance/first-version.md#eng-003) | Run two installations of the same version with different rules. Verify the loaded bytes and the answer. | A version is not build identity. Keep native packaging separate from launch. |
| [0005: local tests](../docs/06-acceptance/groups.md#group-004) | Put a collected acceptance test in an intermediate container's `tests/`. Compare its binding with the [verified scope view](../../scopes/eng/docs/04-contracts/scopes.md). | A real test may exercise the right product but have no eligible owner. |
| [0006: toolchains](../docs/01-governance/repository-checks.md#ecosystem-defaults) | Compare the native tool's actual file list, diagnostics and runtime with the expected role; move a [build override](component-layout.md#shared-properties-and-package-versions). | Defaults are not a claim that every imported project uses the default runner. Check each exception and target. |
| [0009: registrations](../docs/06-acceptance/groups.md#group-005) | Drop a helper or edit a registration in place. Check typed export, real lookup and checkout verification separately. | A declared scope is not an observed identity. Cross-revision comparison still needs both valid inventories. |
| [0010: reader selection](../../scopes/eng/docs/04-contracts/execution.md#repository-checks) | Change only reader logic, then only catalog data. Review both; require a new executable only when its effective inputs differ. | [Automatic selection](../docs/05-design/bootstrap.md) covers a bounded build profile, not arbitrary MSBuild logic. |
| [0012: review](../docs/01-governance/repository-checks.md#reviewing-changes-to-checks) | Remove a distinguishing check and its stated requirement together. Compare with the prior promise even if CI is green. | No candidate check supplies independent approval. Review hints do not enforce host permissions. |
| [0013: participation](../docs/06-acceptance/joint-contracts.md#joint-001) | Replace a participant with a group, or register an owner through a second map beneath a contract. | Schema validation cannot resolve native IDs. A participant is not an ancestor suite. |
| [0014: authority](../docs/06-acceptance/engineering-platform.md#platform-001) | Register a second owner query behind the approved Python entry point. Change the reader alone. Change a `Test:` link to a manual-only case. | Command names bound growth, not behavior inside a retained command. Trace the actual call and compare outputs. |

[ADR-0011](../docs/02-architecture/adr/0011-compare-original-inputs-from-a-trusted-revision.md)
is proposed, not another required verifier.

## Callers to inspect

The [runner](../scripts/__main__.py) still serves ten top-level commands.
These are transition obligations, not a template for the public CLI.

| Today | What to keep or move |
| --- | --- |
| `check-acceptance`, `adr-index` | Quick structural checks use [declared paths](../scripts/acceptance.py), not verified membership. The [trace workflow](../../scopes/eng/docs/04-contracts/trace.md) uses their structural readers, not their declared owner approximation. Change a current link to an inactive decision and compare the results. |
| `review-scope` | Surface both sides of moves and changes to decision logic. Never use this path list to select fewer tests. Compare ordinary shared code, a deletion and an explicit secondary reference with [impact](../../scopes/eng/docs/04-contracts/planning.md). |
| `script-policy`, `commit-title`, `protect-inputs` | Keep fast host feedback and the [pre-action boundary](../docs/04-contracts/original-inputs.md#agent-action) even when the reader cannot build. Preserve existing event and exit contracts. |
| [Lifecycle hooks](../docs/04-contracts/agent-feedback.md) | Compare a session edit and a new clean commit with the same starting tree. Verify the [local status](../../scopes/eng/docs/04-contracts/completion.md), host feedback and suppression on continuation. Change the selected attempt without replacing the report. A host exit is not completion. |
| [Local eng task](../docs/04-contracts/bootstrap.md) | A leading `--` forwards the whole request to the selected executable. [Test](../tests/test_bootstrap.py) unknown arguments, stale installations and failures. Do not interpret an eng command in Python. |
| `test-python`, `test-dotnet`, `test-node` | Keep native collection, builds, package/consumer checks and isolated environments. For [pytest](../docs/05-design/pytest.md) cut a session short with a zero exit and try a prior report. Keep the full selection and distinguish each worker exit from the execution command. Substitute a sibling assembly with equal case names during [.NET discovery or execution](../docs/05-design/dotnet.md). |
| `ci` | [eng assess](../../scopes/eng/docs/04-contracts/assessment.md) reconciles the full plan with target selections, observations and process exits. Withhold a confirmed message and compare the [published result](../docs/05-design/assessment.md) with the original request. [Node](../scripts/node.py) owns preparation, discovery and projection. [Member commands](../../scopes/eng/docs/04-contracts/node.md) require an eng receipt. Compare [admission](../scripts/node_execution.py), retained failures and a lost response before retiring more of the driver. |

Trace [hk](../../hk.pkl), the [agent task](../../mise.toml) and the
[workflow](../../.github/workflows/ci.yml) through their actual callees.
In particular, test the configuration a native tool consumes, not only
its presence in Git. For example, vary a build rule with the model
worker's environment. If a [session fixture](../tests/worktrees.py)
builds separately per worker, a passing model comparison can describe
the wrong executable. Check the [single selection and all observations](../docs/05-design/ci.md#case-evidence).
A quick check can pass while a full check cannot start.
Do not make original-input protection depend on a successful catalog read.

## Review at a change boundary

For a new command, changed reader, new owner kind or adapter change, trace
a normal and a rejected request from the user-facing entry point to the
published answer. Which layer can change the answer? Which observations
are unavailable? Which real checkout fails if a decision is ignored?
Use [the same before/after criteria](../docs/01-governance/repository-checks.md#reviewing-changes-to-checks)
on the full diff. Compare selected identities and exits, not just totals.
Keep per-run evidence outside the source tree. A deliberate fault is not
a production defect and a historical pass does not authorize a new rule.
