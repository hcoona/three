# ADR-0014 — Centralize engineering policy interpretation in eng

## Status

Accepted

The maintainer accepted the [division of responsibilities](#human-inputs)
on 2026-12-18. This decision sets direction, not a claim of completed
migration or approval of a particular command spelling.

## Scope

The repository, the `eng` component, native tool adapters and callers.
This does not choose a new physical layout.

## Sources

### Human inputs

Agent summary of the 2026-12-18 engineering CLI review. The maintainer
agreed to a unified engineering CLI using native tools for native work.
They asked for a systematic review of drift and
a designed CLI rather than a port of the scripts. Renaming was permitted
if needed, not requested as an end in itself.

### Prior decisions and constraints

[ADR-0004](0004-package-eng-as-a-dotnet-tool.md) keeps a governed C#
.NET tool. [ADR-0010](0010-evolve-the-catalog-and-eng-together.md)
binds the reader to the checkout. [ADR-0012](0012-review-verification-changes-independently.md)
keeps approval separate. [ADR-0013](0013-separate-joint-contracts-from-groups.md)
separates participation from ownership. Retain the [single script
convention](../../01-governance/repository-checks.md#repository-scripts)
where scripting remains necessary.

### Agent proposals and research

The agent proposed a modular CLI, a minimal bootstrap and staged replacement. The
[responsibility audit](../../../verification/engineering-boundaries.md)
compares actual calls and distinguishing faults. Interface and module
names are design choices.

## Context

An entry point restriction prevents another script runner, not a second
owner resolver behind the existing runner. A passing test can even come
from a directory no owner recognizes as a suite.

## Decision drivers

Keep one meaning for a scope or verdict, work from a clean checkout,
retain native discovery and make failures explainable to agents and people.

## Options considered

- Keep extending the Python CLI: cheap locally, but each new owner kind
  needs two readers to agree.
- Put every tool inside `eng`: removes some handoffs but duplicates
  native discovery, adds startup cost and makes self-repair difficult.
- Separate policy, adjudication and execution: requires explicit evidence
  at the seams but makes each responsibility testable and replaceable.

## Decision

The repository owns its policies and acceptance criteria. The governed
`eng` component is the destination for the engineering decisions that
interpret them. Hosts trigger and retain evidence; bootstrap selects
or builds a matching executable; native tools supply observations.
None of these roles can independently grant a broader pass or approval.

Keep one CLI and internal modules until a separate consumer contract
justifies another component. Do not add new engineering commands to
the transitional Python surface. Replace one capability at a time with
[observable parity](../engineering-platform.md#cutover).

## Consequences

Existing script entry points remain usable during the transition. At
adoption the CI driver owned the run verdict. The [current assessment
boundary](../../05-design/assessment.md) assigns it to `eng assess`.
The replacement must not depend on an `eng` that only the replacement
can build. Keep the name `eng` for compatibility with installations and
callers.

## Confirmation

[PLATFORM-001](../../06-acceptance/engineering-platform.md#platform-001)
checks the script surface, review triggers and an actual consumer of
verified ownership. Review changes inside an existing command for
implicit policy, duplicate rules and reduced coverage. Test the wrong
owner and the failed-build case, not merely a working invocation.

## Related artifacts

[CLI architecture](../../../../scopes/eng/docs/02-architecture/platform.md),
[execution contract](../../../../scopes/eng/docs/04-contracts/execution.md)
and [decision constraints](../../01-governance/document-governance.md#constraints-for-accepted-decisions).

## Supersession

No predecessor or successor. The initial two-command scope was a first
delivery, not a permanent ban on new use cases. The packaging, identity,
checkout and independent review decisions remain in force.
