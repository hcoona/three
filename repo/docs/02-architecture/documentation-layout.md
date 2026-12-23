# Documentation layout

Choose the scope that owns the behavior. Put shared policy and system-wide
decisions in `repo/docs/`. Keep component requirements, models and
implementation design beside the source. Put a shared protocol with its owner.
For a [joint contract](../03-requirements/joint-contracts.md#joint-001)
this is a separate scope, not an ancestor of its participants. Link to
the protocol from each participating component.

## Directories by purpose

The following paths are relative to the [asset directory](repository-layout.md#physical-layout):
`repo/` for the repository or the scope root for a group, joint contract or component.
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

Use this layout under `repo/` and for **every** registered group,
component and joint contract, regardless of size, audience or age. Projects with the same
owner share that owner's documentation. A product README is for users;
it does not replace the documentation index or acceptance criteria.
Do not invent empty sections, requirements or human input.

The owner declares a guarantee with an exact `## ID` heading in a Markdown
file directly under `docs/03-requirements/`. Give that file a `Basis:`
line with a descriptive source link before its first guarantee. Include
the author or decision, relevant passage and any limits in the text.
Use a local source, a recorded decision or a pinned external record.
An inherited contract is not a substitute for human approval of new intent.

Keep each `Basis:` declaration on one line. Every inline source link
on these lines before the first ID counts. Start with a link. Use plain
bracketed labels, destinations without parentheses or whitespace and
an optional double-quoted title. Do not use additional square brackets
for prose or reference-style links. The first locator remains
the representative basis; the qualified trace includes them all.
Use the same inline link form for additional local files in the
explanation on a `Refines` line. They supply reverse references, not
replacement implementations or proof of a dependency.

For each ID use the same heading in `docs/06-acceptance/` and one route
in `docs/README.md`. Index every declared delivery kind. Use `group` for a
group, `joint-contract` for a joint contract, `repository` at the root or
`component` for a component with no declared kind.
IDs are uppercase words and digits separated by hyphens, ending in a
number. They are local to one owner. Here is an example index entry:

```markdown
- app: [ENG-001](06-acceptance/first-version.md#eng-001) — [test_guidance_oracle](../tests/test_eng_cli.py)
```

Use the representative test name and file, not a suite directory or
a count. A shared test can belong to an enclosing registered scope or the
repository's own suite. An intermediate directory alone does not qualify.
Check the [verified scope view](../../../scopes/eng/docs/04-contracts/scopes.md). For Vitest
use the case title, for a package delivery script use `test:delivery`.
For [RSpec](../../tests/README.md#ruby-gems) use a leaf description unique
within its `*_spec.rb` file.
For a genuinely manual observation use `manual: <reason>` instead of the
second link. Supply the procedure and expected result in the acceptance
case. This cannot retire an automated obligation without review.

Inside the acceptance section link the requirement, name the concrete
symbol or procedural step, and explain the correspondence. Name the
model operator and the property in its verification configuration:

```markdown
## ENG-001

Refines [ENG-001](../03-requirements/first-version.md#eng-001) via [ReadLocal](../../src/Checkout.cs): ancestor visits yield ordered instruction paths.
TLA+: [Lookup](../../specs/ContextPaths.tla) → [InheritedGuidance](../../verification/GuidanceOracle.cfg)
```

Keep each mapping on one line. For a [non-temporal guarantee](../01-governance/traceability.md#what-is-required)
replace the TLA+ line with `Predicate:` and the specific relation and
reason. Keep assumptions, boundary cases and links to richer contracts
and refinements alongside the mapping. These are representative links,
not an assertion that one example exhausts a requirement.

In a trusted checkout use [`eng verify trace`](../../../scopes/eng/docs/04-contracts/trace.md)
to check the full graph. For a file, `eng trace <path>` reports direct
obligations, explicit reverse references and accepted constraints on
the verified parent chain. Use
`mise exec -- uv run --locked -m repo.scripts check-acceptance --json`
for the structural declarations alone. The quick check reads local files and simple
name references, not remote content or compiled symbol tables. The
[CI check](../05-design/ci.md#case-evidence) adds run identities. Neither
check decides whether two linked operations actually mean the same thing.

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
