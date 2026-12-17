# Documentation layout

Choose the scope that owns the behavior. Put shared policy and system-wide
decisions at the repository root. Keep component requirements, models and
implementation design beside the source. Put a shared protocol at the
common scope of its participants and link to it from each component.

## Directories by purpose

The following paths are relative to the repository, group or component.
Create a directory when it has content. The numbers group documents for
browsing and allow a change to touch several layers together.

| Path | Contents |
| --- | --- |
| `docs/README.md` | Entry points for the scope, including links to inherited rules |
| `docs/00-human-input/` | Original notes and source material with [authorship preserved](../01-governance/document-governance.md#original-input) |
| `docs/01-governance/` | Business decisions, repository policies, engineering rules and operational responsibilities |
| `docs/02-architecture/` | Current boundaries, dependencies, assumptions and system design |
| `docs/02-architecture/adr/` | [Architectural decisions and rationale](adr/README.md) |
| `docs/03-requirements/` | Observable behavior, quality targets, prohibited outcomes and assumptions |
| `docs/04-contracts/` | Interface semantics, compatibility rules and links to native schemas and behavioral specifications |
| `docs/05-design/` | How the implementation represents the model, including atomicity, failure handling and recovery |
| `docs/06-acceptance/` | Acceptance scenarios, expected results and the checks that establish them |
| `docs/07-operations/` | Deployment and recovery procedures, operational observations and incident follow-up |
| `specs/` | Executable behavioral models, properties and refinement relationships |
| `verification/` | Verification mappings, reproducible inputs, counterexamples and baselines |

Keep native API schemas and engineering manifests where their tools consume
them. Link the interface contract to the relevant model actions and properties.
For example, a cancellation contract can name the operation, a model can
describe which concurrent results are allowed, and the implementation
design can identify the transaction that makes the outcome final.

## Components and tests

Keep acceptance criteria in the owner's `docs/06-acceptance/`. A local
[test suite](repository-layout.md#registration) references a criterion
by [stable ID](../01-governance/traceability.md#identifiers-and-references).
When a group promises a shared behavior, keep the criteria and combined
model with the group and link to them from each participant.

## Acceptance index

Use this layout at the repository root and for **every** registered group
and component, regardless of size, audience or age. Projects with the same
owner share that owner's documentation. A product README is for users;
it does not replace the documentation index or acceptance criteria.
Do not invent empty sections, requirements or human input.

In each `docs/README.md`, link the inherited rules and index a concrete
acceptance case for each declared delivery contract. Use a separate line
for each kind. For example, from the engineering tool's index:

```markdown
- app: [ENG-003](06-acceptance/first-version.md#eng-003) — [installed tool](../tests/test_eng_delivery.py)
```

Use `app`, `lib` or `apm` as declared, `group` for a group, `repository`
at the root and `component` for a component without a delivery commitment.
The first link names a unique local `## ID` heading in an acceptance
document. Use uppercase letters, digits and hyphens with a numeric suffix.
The second link points to an actual test file, not a directory. A shared
test may live at an enclosing scope. Where there is **only** a manual
check, use `manual: <reason>` instead of the second link and give the
procedure and expected observations under the ID. This is a review
obligation, not an automated pass or permission to retire an existing check.

The [fast check](../01-governance/repository-checks.md#before-a-commit)
checks structure and references, not test semantics or manual completion.
Keep the success, counterexample, observable result and limitations with
the criterion. Link to the rest of the scope's documents as needed.

**Agent summary of the 2026-12-17 maintainer discussion.** The maintainer
requires one documentation layout for every project and treats bringing
in existing work as development, not a distinct process. The index format
is an engineering implementation of that requirement.

## Template ownership

| Template | Authoritative location | How to reuse it |
| --- | --- | --- |
| Formal record | The repository's shared template for that collection, such as the [ADR template](adr/0000-template.md) | Inherit the template by reference. Create local records from it and document any extra fields in the local guide. |
| Task aid | The authored skill's `templates/` directory | Use the skill's workflow to create working files such as a model or configuration. |
| Generated configuration | The owning generator's inputs, including planned Pkl definitions | Change the input and regenerate the output. |

When a collection grows, use its `README.md` to explain when to create a
record, how to update it and where to find existing records. Keep templates
out of record counts and status checks.

## Sources

- **Derived from** [Initial idea, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1), items 2–3 on organizing formal documents and tracing their sources.
- **Derived from** [Tool choices, Wave 2](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-2) on generated configuration and [Wave 3](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-3) on authored APM skills.
- **Informed by** two final assistant responses in the [workflow export](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_tla-to-csharp-workflow.json). Message `c703d10f-a3e2-52d2-9c2f-6390b17f9144` discusses separate specifications and implementation design in sections 2.1, 8 and 18. Message `9a09e9e8-9c75-5ff8-b220-8851a753db17` proposes organizing by component and keeping task aids with skills in sections 3 and 5.2.
