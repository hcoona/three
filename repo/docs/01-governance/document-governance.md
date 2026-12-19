# Document governance

Use the [documentation layout](../02-architecture/documentation-layout.md)
to find the owner of a document. Use [traceability](traceability.md) to
record the basis for a claim and the evidence that supports it.

## Authority

| Material | What a reader can rely on |
| --- | --- |
| Original input | What a particular author said, in the context in which they said it. A question records an open issue. |
| Proposal or research | Options, analysis and supporting evidence to consider during review. |
| Decision record | The choice, its scope, the reasons for it and its disposition. An accepted decision governs within that scope. |
| Current specification or rule | The requirements, contracts and constraints that apply to work today, including business, repository, engineering and operating rules. |
| Verification evidence | The result of a particular check for the inputs and assumptions it covered. |

### Original input

Preserve source material in `00-human-input/` with its authorship intact.
[Initial idea, Wave 3](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-3)
explicitly calls out the mixed authorship of the workflow export.
A conversation export can contain requests, suggestions, progress messages
and decisions. Attribute each claim to its message. A human endorsement
applies to the points it covers. Keep qualifications and later corrections
with the claim when deriving a rule. When a human adopts an agent proposal,
preserve the proposal's authorship and cite the human decision separately.

Treat the collection as append-only. Limit in-place corrections to wording
and typos that preserve meaning. Record a changed requirement as new input
and update the documents that depend on it.

Only humans create or edit original content. Humans and agents may
[move an original intact](../03-requirements/original-inputs.md#input-005).
Agents may read originals, check them and, when asked to commit, submit
the selected content. Write interpretations and suggested corrections
in derived documents.
The [protection requirements](../03-requirements/original-inputs.md) cover
agent hooks and independent AI review. See the [active checks](repository-checks.md#agent-write-checks)
for what runs today.

### Scope and inheritance

Repository rules apply to all [engineering scopes](../02-architecture/engineering-scopes.md).
Follow enclosing scopes for inherited rules, not the participants of a
joint contract. Document local additions or permitted variations beside
the affected scope. Link a variation to the parent rule and the decision
that permits it. When two applicable sources conflict, preserve both
references and identify the unresolved choice for the owner to decide.

## Before asking for a decision

Look up the decision **before choosing an approach**, not only before
asking. Start from the change in the [guide](../README.md), then follow
the owning rule, its sources and the applicable [ADR index](../02-architecture/adr/README.md).
In a trusted checkout, [`eng trace <path>`](../../../scopes/eng/docs/04-contracts/trace.md)
lists enclosing guides, active decisions and explicit references.
Check linked verification notes and the actual guard. An implementation
technique may be there rather than in an ADR title.
Check the scope, status and any accepted successor. A dated maintainer
decision takes precedence over an earlier agent suggestion. After a
handoff, carry forward the decision and its locator, not just an open task.

Apply a settled decision and cite it. Report missing implementation,
verification or independent review separately. Reopen only for an explicit
request, conflicting authority or new evidence that changes a premise.
Name the prior decision, the changed premise and the remaining choice.
For example, [changing criteria with a checker](../02-architecture/adr/0012-review-verification-changes-independently.md)
requires review, not a new decision about how to police the checker.

## Maintaining decisions and current rules

Maintain each current rule in one guide, contract or specification for its
scope. Other documents can give a short summary and link to that section.
Keep the choice and its rationale in the decision record.

Write for the current checkout. Readers should need the source material
only to check intent, rationale or evidence. Leave superseded instructions
and change summaries in Git history. Keep migration notes and workarounds
only while a supported case depends on them.

Identify the owner and scope of a proposed change. Label interpretations
and [record the basis for the choice](traceability.md#recording-the-basis-for-a-decision).
For consequential choices, include tradeoffs and a way to check the outcome.
Use the [ADR process](../02-architecture/adr/README.md) for architectural decisions.

| Decision status | Meaning | Next status |
| --- | --- | --- |
| Proposed | Under discussion | Accepted or Rejected |
| Accepted | Adopted for the recorded scope | Deprecated or Superseded |
| Rejected | Considered and declined, with reasons | Final |
| Deprecated | Retired without a replacement | Final |
| Superseded | Replaced by a linked, accepted decision | Final |

On acceptance, update the current rule and link it to the decision. Correct
typos and maintain links and status in place. Propose a new record for a
material change. The earlier decision stays in force until the replacement
is accepted. Then mark it `Superseded`, link both records and update the
rule and index together.

Track adoption, implementation and verification separately. A team can
accept a rule before tooling exists to enforce it. When behavior changes,
[reassess the evidence](traceability.md#following-a-change) independently
of the decision's status.

### Constraints for accepted decisions

For each architectural decision, identify the affected operation, what
must not happen and [where to prevent or detect it](repository-checks.md#where-a-rule-belongs).
Make the constraint findable from the current task, not just from its
history. Link to a check that distinguishes a good case from a violation.
Reuse an existing boundary or test. Where judgment remains, specify who
reviews what observation and what would count as a failure. A missing
automated guard is a gap, not a completed review.

On acceptance, connect the local [index](../02-architecture/adr/README.md#writing-a-record)
to the current rule and an [acceptance case](../06-acceptance/development.md#dev-002).
When replacing a decision or changing terminology, account for the old
constraints individually: retain them, identify their replacements or
cite the authority retiring them. An omitted sentence is not a repeal.

## Templates and automation

Keep authoring prompts with the [template](../02-architecture/documentation-layout.md#template-ownership).
When a rule needs enforcement, [choose the appropriate mechanism](repository-checks.md#where-a-rule-belongs)
for each part of the rule.

Follow the [engineering authority decision](../02-architecture/adr/0014-engineering-authority.md).
Keep ownership decisions in the [engineering CLI](../../../scopes/eng/docs/README.md#intent-and-constraints).
An existing [repository script](repository-checks.md#repository-scripts)
may check declaration shape, not establish a competing ownership answer.
Changes to acceptance criteria, assumptions or verification strength
should call out their effect on existing guarantees.

## Sources

- **Derived from** [Initial idea, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1), items 2–4 on formal documents, mappings and protection of human inputs, and the [maintainer's clarification](../03-requirements/original-inputs.md#intent-and-constraints) on who may write originals.
- **Derived from** [Tool choices, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-1) on shared local and CI checks and [Wave 3](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md#2026-12-14-wave-3) on managed skills.
- **Informed by** the [workflow discussion](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_tla-to-csharp-workflow.json), final assistant response `9a09e9e8-9c75-5ff8-b220-8851a753db17`, sections 1, 2 and 9 on rule placement and independent review.
