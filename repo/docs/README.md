# Documentation guide

| Task | Start here |
| --- | --- |
| Run eng without an installation | [Checkout task](04-contracts/bootstrap.md) and [troubleshooting](07-operations/bootstrap.md) |
| Add an engineering capability or change a runner | [Who decides what](02-architecture/engineering-platform.md#where-to-add-behavior), [CLI design](../../scopes/eng/docs/02-architecture/platform.md) and [audit cases](../verification/engineering-boundaries.md) |
| Explain a change and plan full verification | [Impact and planning](../../scopes/eng/docs/04-contracts/planning.md) and [native expansion](05-design/planning.md) |
| Find decisions and promises for a file or check the full chain | [Trace queries](../../scopes/eng/docs/04-contracts/trace.md) and [what CI actually verified](05-design/ci.md#case-evidence) |
| Apply an architectural decision | [Active rules and checks](02-architecture/adr/README.md#index) and [how to carry a constraint forward](01-governance/document-governance.md#constraints-for-accepted-decisions) |
| Add or move a .NET project or change a build default | [MSBuild imports and override boundaries](02-architecture/repository-layout.md#msbuild-imports) |
| Check a prior decision before asking again | [Decision lookup](01-governance/document-governance.md#before-asking-for-a-decision) and [verification review boundary](02-architecture/adr/0012-review-verification-changes-independently.md) |
| Understand the original goals and constraints | [Initial idea](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md) and [tool choices](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_02_initial-tools-choices.md) |
| Preserve original material or change an existing rule | [Document governance](01-governance/document-governance.md) |
| Check who can change an input and what evidence a PR needs | [Input protection](03-requirements/original-inputs.md) and [acceptance cases](06-acceptance/original-inputs.md) |
| Take a change from human input through acceptance | [Development workflow](01-governance/traceability.md#from-intent-to-acceptance) and the [eng example](../../scopes/eng/docs/README.md) |
| Decide which constraints belong in instructions, skills, checks or review | [Where a rule belongs](01-governance/repository-checks.md#where-a-rule-belongs) |
| Check files and commit messages | [Repository checks](01-governance/repository-checks.md) |
| Decide whether CI results cover the current candidate | [Proposed CI baseline](03-requirements/ci.md) and [acceptance cases](06-acceptance/ci.md) |
| Attribute a claim or check its evidence | [Traceability](01-governance/traceability.md), including a [mixed conversation example](01-governance/traceability.md#a-mixed-conversation) |
| Add, locate or move a scope | [Physical layout](02-architecture/repository-layout.md#physical-layout), [decision](02-architecture/adr/0015-use-recursive-scope-slots.md) and [cutover checks](06-acceptance/layout.md#layout-001) |
| Identify a guarantee's owner, its enclosing scopes and related parties | [Engineering scopes](02-architecture/engineering-scopes.md) and [verified navigation](../../scopes/eng/docs/04-contracts/scopes.md#navigation) |
| Identify a component or determine which consumer commitments apply | [Component classification](01-governance/component-classification.md) |
| Define a joint guarantee without taking ownership of participants | [Joint contracts](03-requirements/joint-contracts.md#joint-001) and [registration](02-architecture/repository-layout.md#registration) |
| Review ownership of shared requirements, models and tests | [Groups](03-requirements/groups.md), [acceptance scenarios](06-acceptance/groups.md) and [verification coverage](../verification/README.md) |
| Develop or change a component | [Guarantees and consumer checks](02-architecture/repository-layout.md#developing-a-component) and [acceptance index](02-architecture/documentation-layout.md#acceptance-index) |
| Register a project with its owner | [Repository layout](02-architecture/repository-layout.md#registration) and [catalog](../repoCatalog.pkl) |
| Check a pytest worker's completion | [Execution and evidence](05-design/pytest.md) and [attempt records](05-design/ci.md#case-evidence) |
| Inspect a pnpm step or failed Vitest assertion | [Node execution and diagnostics](05-design/node.md) |
| Check actual RSpec execution, not just discovery | [Ruby evidence](05-design/ruby.md) and [native prerequisites](../tests/README.md#ruby-gems) |
| Match a .NET test result to its inner build | [Target selection and handoff](05-design/dotnet.md) |
| Check outstanding work before an agent stops | [Local status](../../scopes/eng/docs/04-contracts/completion.md) and [lifecycle events](04-contracts/agent-feedback.md) |
| Decide whether one full job passed | [Automated assessment](05-design/assessment.md) and [the evidence order](../../scopes/eng/docs/04-contracts/assessment.md) |
| Place code, tests, specifications or documentation | [Architecture](02-architecture/README.md) |
| Look up a design choice or propose a new one | [Architecture decision records](02-architecture/adr/README.md) |

## Repository guarantees

- repository: [CI-001](06-acceptance/ci.md#ci-001) — [test_missing_test_root_with_two_passing_suites](../tests/test_ci.py)
- repository: [CI-002](06-acceptance/ci.md#ci-002) — [test_attempt_evidence_is_fresh](../tests/test_ci.py)
- repository: [CI-003](06-acceptance/ci.md#ci-003) — [test_coverage](../tests/test_ci.py)
- repository: [DEV-001](06-acceptance/development.md#dev-001) — [test_incomplete_guarantee](../tests/test_acceptance.py)
- repository: [DEV-002](06-acceptance/development.md#dev-002) — [test_decision_constraints](../tests/test_scripts.py)
- repository: [GROUP-001](06-acceptance/groups.md#group-001) — [test_component_and_group_registrations](../tests/test_catalog.py)
- repository: [GROUP-002](06-acceptance/groups.md#group-002) — manual: follow the participants and shared property
- repository: [GROUP-003](06-acceptance/groups.md#group-003) — manual: compare the guarantee with the actual participants
- repository: [GROUP-004](06-acceptance/groups.md#group-004) — [test_nested_owner_inside_suite_expands_pytest_collection](../tests/test_component_layout.py)
- repository: [GROUP-005](06-acceptance/groups.md#group-005) — [test_component_and_group_registrations](../tests/test_catalog.py)
- repository: [INPUT-001](06-acceptance/original-inputs.md#input-001) — [test_whole_codex_patch](../tests/test_protect_inputs.py)
- repository: [INPUT-002](06-acceptance/original-inputs.md#input-002) — manual: inspect original content on both sides of the full diff
- repository: [INPUT-003](06-acceptance/original-inputs.md#input-003) — manual: independent review and any necessary maintainer confirmation
- repository: [INPUT-004](06-acceptance/original-inputs.md#input-004) — manual: confirm the live revision pair before relying on a review
- repository: [INPUT-005](06-acceptance/original-inputs.md#input-005) — [test_preserve_selection_and_reject_overwrite](../tests/test_protect_inputs.py)
- repository: [JOINT-001](06-acceptance/joint-contracts.md#joint-001) — [test_joint_contract_registration](../tests/test_catalog.py)
- repository: [LAYOUT-001](06-acceptance/layout.md#layout-001) — [test_checkout_layout](../tests/test_layout.py)
- repository: [PLATFORM-001](06-acceptance/engineering-platform.md#platform-001) — [test_script_command_boundary](../tests/test_scripts.py)
- repository: [PLATFORM-002](06-acceptance/engineering-platform.md#platform-002) — [test_checkout_bootstrap](../tests/test_bootstrap.py)
- repository: [PLATFORM-003](06-acceptance/engineering-platform.md#platform-003) — [test_trace_evidence](../tests/test_trace_evidence.py)
- repository: [PLATFORM-004](06-acceptance/engineering-platform.md#platform-004) — [test_plan_oracle](../tests/test_selection.py)
- repository: [PLATFORM-005](06-acceptance/engineering-platform.md#platform-005) — [test_receipt_oracle](../tests/test_worker_handoff.py)
- repository: [PLATFORM-006](06-acceptance/engineering-platform.md#platform-006) — [test_node_delivery_oracle](../tests/test_node_delivery.py)
- repository: [PLATFORM-007](06-acceptance/engineering-platform.md#platform-007) — [test_diagnostic_projection](../tests/test_node_delivery.py)
- repository: [PLATFORM-008](06-acceptance/engineering-platform.md#platform-008) — [test_dotnet_delivery_oracle](../tests/test_dotnet_delivery.py)
- repository: [PLATFORM-009](06-acceptance/engineering-platform.md#platform-009) — [test_handoff_oracle](../tests/test_assessment_handoff.py)
- repository: [PLATFORM-010](06-acceptance/engineering-platform.md#platform-010) — [test_model_assignment](../tests/test_model_assignment.py)
- repository: [PLATFORM-011](06-acceptance/engineering-platform.md#platform-011) — [test_feedback_oracle](../tests/test_agent_feedback.py)
- repository: [PLATFORM-012](06-acceptance/engineering-platform.md#platform-012) — [test_configuration_binding](../tests/test_tlc_inputs.py)
- repository: [PLATFORM-013](06-acceptance/engineering-platform.md#platform-013) — [test_window_oracle](../tests/test_native_window.py)
- repository: [PLATFORM-014](06-acceptance/engineering-platform.md#platform-014) — [test_ruby_delivery](../tests/test_ruby.py)
- repository: [RELOAD-001](06-acceptance/reload.md#reload-001) — [test_watched_options](../tests/test_reload.py)
