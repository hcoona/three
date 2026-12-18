# When a command can answer

Suppose the Pkl evaluator writes a valid
document and then exits unsuccessfully. Publishing a result as soon as
the document parses could signal success for a failed evaluation.

[CommandProtocol](../../specs/CommandProtocol.tla) composes the
[shared responsibilities](ownership.md#shared-responsibilities) for
ENG-001 and ENG-002. It starts with a recognized invocation after
[executable and checkout selection](../04-contracts/execution.md#repository-checks).
One invocation uses one stable checkout. The same installed tool can
start another invocation with different data.

## Evidence needed for a reply

Each step records a completed observation, including any failure.
Within a row the observations can finish in any order. The model
records one completion at a time, even when operations overlap.

| Phase | Required observations | Handoff |
| --- | --- | --- |
| Evaluate the catalog | End of the [document stream](../04-contracts/catalog-evaluation.md#evaluation-result) and evaluator exit | Accept both together. On rejection, skip inspection and return `incomplete`. |
| Context after acceptance | [Identity evidence](../04-contracts/project-inspection.md#classification-and-identity) and the [requested path](../04-contracts/checkout-access.md#checkout-and-path) with its local evidence | Check the route and any [deployment record](../03-requirements/first-version.md#copies-and-fixtures) before assigning an owner. For a project, check its exact registration and test placement. Configuration and deployed copies need no Component ID. |
| Verification after acceptance | Identity evidence, [candidate inventory](../04-contracts/checkout-access.md#candidate-inventory) and [directory evidence](../04-contracts/checkout-access.md#directory-evidence) | Combine registration and test placement findings with directory and identity checks. Retain established findings even if a scan gap makes the verdict incomplete. |

For example, an additional project under `Orders/Extra/` can become a
test project without moving. Its registration still matches. Both
commands must apply the [placement check](../06-acceptance/first-version.md#test-locations)
to the declaration. A lookup of an ordinary file beside it needs no
inventory and keeps its owner.

When verification requests [scope evidence](../04-contracts/scopes.md),
include the explicit repository suite in directory observations. Project
the verified result at publication, not as individual owners are read.
Neither the local query nor the default verification needs this extra input.

## Mapping to a single result

The [refinement check](../../verification/README.md#command-protocol)
identifies the invocation by its fixed scenario (`request`) and observes
the sequence of [result and exit pairs](../04-contracts/command-results.md#process-boundary)
in `published`. It hides the internal observations (`data`) and the
completed steps (`received`).

| Action | Effect visible to the caller |
| --- | --- |
| `Init` | One request, with no result yet. |
| `Collect` | None. Completing a step leaves the request and output unchanged. |
| `Publish` | The single abstract `Commit` step. All required observations are complete and the response agrees with the expected outcome for this request. |
| `Finished` | None. The response stays final. |

Each collection completes one step. Only an accepted export
introduces a second finite set of steps. With weak fairness of `Next`,
a continuously enabled advance eventually occurs. The model assumes
external operations eventually succeed or return a failure. It gives
no time bound for a hung child. Publishing a pair models a logical
outcome. The [process checks](../06-acceptance/first-version.md#command-results)
must still exercise stream handling and the actual exit.

Sections 6.3 and 7 of final assistant response
`c703d10f-a3e2-52d2-9c2f-6390b17f9144` in the
[workflow export](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_tla-to-csharp-workflow.json)
informed this mapping and the choice of failure cases.
