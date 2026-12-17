# Traceability

Record enough information for a reader to follow a rule back to its basis
and forward to the implementation and checks that depend on it.

## Identifiers and references

Use the owning system's stable identifier when one exists. Link to the file
and relevant heading for navigation. Choose the narrowest useful locator.

| Target | Locator |
| --- | --- |
| Human note | Relative link to the file and Wave, plus the item or specific statement |
| Conversation | File, message `id`, `role` and relevant section or passage. Include `channel` when it distinguishes progress from a final response. |
| Decision | Owning scope and local record number, with a link to the record |
| Group | Group Path, the group's repository-relative root in the [catalog](../../repoCatalog.pkl) at the revision under review |
| Component | [Component ID](component-classification.md#component-identity) from the primary project |
| Project | Owner type and identifier (Component ID or Group Path), plus the [Project Path](../02-architecture/repository-layout.md#registration) relative to that owner at this revision |
| Requirement, interface, model or test | Owning scope, stable requirement ID, operation, model action, property or test name as applicable |
| Verification run | Check identifier, run or artifact reference and the inputs covered |

Keep the owner type explicit. Consider group `Checkout` and a component
with ID `Checkout` under `Checkout/Worker/`. Both can register
`tests/Unit.csproj`. Those references locate two different files.

Qualify a local ID with its scope when crossing boundaries. For example, the
repository and a component may each have an `ADR-0001`. Link to the intended
record and name its owner. Keep identifiers stable across title changes.
Update incoming links when moving a document.

## Recording the basis for a decision

Use ordinary Markdown links with the relationship made explicit in the text.

| Relationship | What it establishes |
| --- | --- |
| Derived from | The source requirement or constraint and the part that applies. |
| Informed by | An idea, alternative, analysis or external reference considered. |
| Accepted by | Who adopted which choice, when, and where the decision was recorded. |
| Supersedes | The earlier decision replaced by this one under the [decision lifecycle](document-governance.md#maintaining-decisions-and-current-rules). |

For a decision made outside the repository, link the review when available.
Otherwise provide a dated, attributed summary with the scope of the decision
and identify it as a summary. Keep a request to explore an option open
until the owner records a decision.

### A mixed conversation

In the [workflow export](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_tla-to-csharp-workflow.json),
user message `7b5e3696-310a-4b7a-a526-459c86504b36` asks for end-to-end
development from requirements and constraints. Final assistant response
`c703d10f-a3e2-52d2-9c2f-6390b17f9144` proposes stable references in
section 13. Cite [Initial idea, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1),
item 2, for the requirement to trace documents to human inputs. Cite the
assistant for the proposed technique.

## From intent to acceptance

The [initial idea](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1)
calls for end-to-end development, including for `eng`. The following
sequence draws on sections 3–5 and 19 of the [assistant response](#a-mixed-conversation).
The layers describe work on one change. They do not prescribe a document
per layer or a repository-wide sequence of milestones.

| Layer | Question to answer for this change |
| --- | --- |
| L0 · Intent and constraints | What did the owner ask for or decide? Which suggestions and questions remain open? |
| L1 · Requirements | What can a user observe? Give each guarantee an ID, assumptions, acceptance cases and a verification method. Include failures and prohibited outcomes. |
| L2 · System behavior | Treat the system as a black box. Which outcomes and transitions are allowed? Check the properties against examples and counterexamples before choosing internals. |
| L3–L5 · Architecture and refinement | Which modules provide each guarantee? How do their contracts and interactions preserve it, including under failure? |
| L6–L8 · Design, implementation and verification | How does the code realize the verified behavior? Which checks relate the running implementation back to the requirements? |
| L9 · Operation and feedback | What happened in use? Which assumptions, requirements and checks need another pass? |

Choose verification to fit the guarantee. For example, use TLA+ to check
the ordering of concurrent events and retries, and properties over input
and output pairs for a deterministic mapping. A counterexample can change
an earlier requirement. Keep unresolved choices visible when checking
the parts that are already understood.

## Following a change

Start from the requirement or decision. Follow links to the current rule,
engineering contract, behavioral property, implementation design, code and
checks that apply. A change can span several components or models. Reuse
links discoverable from native tools and maintain explicit mappings for
relationships that require judgment.

For each important guarantee, identify how a reviewer can determine whether
it holds. Record assumptions and observable acceptance criteria. Keep the
verification method in the specification or decision and the result with
the run. For a manual review, identify the reviewed revision and observations.
For automated checks, capture the relevant source, configuration, dependencies,
model inputs and toolchain versions or their digests.

The [eng coverage map](../../eng/docs/README.md#current-work) links each
guarantee to an implementation, a regression test and acceptance cases.
Check the [test limits](../../eng/tests/README.md) before relying on a run. For
[original inputs](../../verification/README.md#original-input-protection),
follow the action to a hook test and the submitted change to a review
of the actual diff. A passing hook test cannot establish attribution.

When an input changes, reassess the evidence and rerun affected checks
before claiming coverage. Distinguish failures, skips and inconclusive
results. Keep reproducible cases and useful counterexamples with the
responsible owner.
