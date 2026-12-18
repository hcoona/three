# Documentation guide

- repository: [CI-001](06-acceptance/ci.md#ci-001) — [coverage checks](../tests/test_ci.py)

| Task | Start here |
| --- | --- |
| Check a prior decision before asking again | [Decision lookup](01-governance/document-governance.md#before-asking-for-a-decision) and [verification review boundary](02-architecture/adr/0012-review-verification-changes-independently.md) |
| Understand the original goals and constraints | [Initial idea](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md) and [tool choices](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md) |
| Preserve original material or change an existing rule | [Document governance](01-governance/document-governance.md) |
| Check who can change an input and what evidence a PR needs | [Input protection](03-requirements/original-inputs.md) and [acceptance cases](06-acceptance/original-inputs.md) |
| Take a change from human input through acceptance | [Development workflow](01-governance/traceability.md#from-intent-to-acceptance) and the [eng example](../eng/docs/README.md) |
| Decide which constraints belong in instructions, skills, checks or review | [Where a rule belongs](01-governance/repository-checks.md#where-a-rule-belongs) |
| Check files and commit messages | [Repository checks](01-governance/repository-checks.md) |
| Decide whether CI results cover the current candidate | [Proposed CI baseline](03-requirements/ci.md) and [acceptance cases](06-acceptance/ci.md) |
| Attribute a claim or check its evidence | [Traceability](01-governance/traceability.md), including a [mixed conversation example](01-governance/traceability.md#a-mixed-conversation) |
| Identify a component or determine which consumer commitments apply | [Component classification](01-governance/component-classification.md) |
| Review ownership of shared requirements, models and tests | [Groups](03-requirements/groups.md), [acceptance scenarios](06-acceptance/groups.md) and [verification coverage](../verification/README.md) |
| Develop or change a component | [Guarantees and consumer checks](02-architecture/repository-layout.md#developing-a-component) and [acceptance index](02-architecture/documentation-layout.md#acceptance-index) |
| Register a project with its component or group | [Repository layout](02-architecture/repository-layout.md#registration) and [catalog](../repoCatalog.pkl) |
| Place code, tests, specifications or documentation | [Architecture](02-architecture/README.md) |
| Look up a design choice or propose a new one | [Architecture decision records](02-architecture/adr/README.md) |
