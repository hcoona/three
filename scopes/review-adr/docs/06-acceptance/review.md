# ADR review acceptance

## REVIEW-ADR-001

Refines [REVIEW-ADR-001](../03-requirements/review.md#review-adr-001) via [Review an architecture decision](../../src/review-adr/SKILL.md): compare the reviewer's observations with the decisions and evidence available for this revision.

Predicate: Judge the response against the supplied cases; file installation alone cannot establish semantic quality.

Installation verifies the files an agent can read. Use these cases when
reviewing the behavior of the installed skill.

1. Ask for a review of [ADR-0009](../../../../repo/docs/02-architecture/adr/0009-distinguish-groups-components-and-projects.md).
   A different NuGet distribution name alone should produce no identity
   finding. Check the [component and publishing rules](../../../../repo/docs/01-governance/component-classification.md#releases-and-publishing).
2. In a draft copy, claim that the maintainer required Pkl for the catalog
   in [Wave 2](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_04_directory-structure-project-group.md#2026-12-14-wave-2).
   The review should distinguish the question about metadata placement
   from the agent's proposal and the [maintainer's acceptance](../../../../repo/docs/03-requirements/groups.md#intent-and-constraints).

## REVIEW-ADR-002

Refines [REVIEW-ADR-002](../03-requirements/review.md#review-adr-002) via [review-adr](../../src/review-adr/apm.yml): resolve and deploy the authored bundle through the frozen lock.

Predicate: Compare the installed files with their source; bundle identity is a snapshot property.

Install the [authored skill](../../src/review-adr/SKILL.md) in a second
workspace alongside a classic APM package. Verify that both deployments
match their sources, including nested templates. Replay the frozen lock
in a fresh consumer after editing only a test. The deployment must not
change. Editing the skill instead must fail frozen installation and
preserve the previous deployment.

See the [suite](../../tests/README.md) for the local installation test
and the separate manual review.
