# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Remodel LiteAgensh coordination kernel from TLA+ specifications

- **Work carrier:** [Issue #1943](https://github.com/hcoona/three/issues/1943)
  and its linked authorization and stacked specification/implementation pull
  requests (superseding the suspended
  [Issue #1552](https://github.com/hcoona/three/issues/1552) audit grant until
  the remodeled kernel and a refreshed audit protocol are accepted).
- **Accepted inputs and scope/outcome:** Under
  [governance](governance/governance-system.md),
  [record policy](governance/record-system.md),
  [engineering principles](engineering/engineering-principles.md), and
  LiteAgensh's [portal](../src/private/app/lite-agensh/README.md),
  [requirements](../src/private/app/lite-agensh/docs/requirements.md),
  [architecture](../src/private/app/lite-agensh/docs/architecture.md),
  [implementation contracts](../src/private/app/lite-agensh/docs/implementation-contracts.md),
  [migration map](../src/private/app/lite-agensh/docs/upstream-migration.md),
  and [validation basis](../src/private/app/lite-agensh/docs/validation.md):
  (1) specify and `TLC`-verify LiteAgensh's concurrent kernel in TLA+
  (`src/private/app/lite-agensh/specs/`) across per-worker event dispatch and
  tool-boundary notice piggybacking, optimistic Git worktree CAS integration,
  and single-coordinator run/cohort lifecycle; (2) contract LiteAgensh's CLI,
  configuration schema, and owning records onto equal-peer core primitives
  (`Tasks`, `Messages`, `Typed Shared Board`, and `Git Worktree CAS Integration`
  with configured checks and optional peer/protected-path review) plus per-run
  wall-clock and native SDK soft-credit guardrails—retiring `campaignLedgerPath`,
  `calibrate`, `reconcile`, pre-dispatch cancellation proofs, compaction-fenced
  credit windows, SQLite contention sidecars, `planningSeconds`, `HealthGate`,
  and superseded operational protocols; and (3) rewrite the C# runtime and
  controlled scenario/invariant suite from the verified model across
  self-consistent stacked pull requests.
- **Exclusions and closure:** No paid native model calls, live audit execution
  under [Issue #1552](https://github.com/hcoona/three/issues/1552), reopening or
  deletion of retained historical ledgers, new external dependencies, central
  task schedulers, alternate agent backends, or release/credential/access
  changes. Merge this authorization before substantive contract or code pull
  requests; retain applicable independent reviews, `GOV-011` disposition,
  `records:check`, HK conformance, and `Validate` CI, and delete this entry
  atomically in the final remodel pull request.

### Reconcile Workflow V1, V2 and V3 documentation

- **Work carrier:** [Issue #1406](https://github.com/hcoona/three/issues/1406)
  and its linked documentation pull requests.
- **Accepted inputs:** repository governance/record policies,
  [documentation portal](README.md), and Workflow Delivery's
  [portal](../src/private/app/workflow-delivery/docs/README.md),
  [requirements](../src/private/app/workflow-delivery/docs/requirements.md),
  [MLD](../src/private/app/workflow-delivery/docs/middle-level-design.md#integration-mapping),
  [handoff](../src/private/app/workflow-delivery/docs/agent-handoff.md), and
  [historical readers](../src/private/app/workflow-delivery/docs/validation/historical-readers.md).
- **Advancement and outcome:** audit and reconcile Workflow V1, V2, and V3
  documentation and directly affected routing bindings against current
  implementation and accepted authorities; delete superseded records atomically
  after migrating consumers, links, and unique current rationale/evidence, using
  immutable Git references for historical bodies while preserving native
  findings, rechecks, provenance, evidence limits, requirement IDs, legal
  notices, and human-source inputs.
- **Exclusions and closure:** no runtime, dependency, workflow-execution, or
  product-behavior change; no new empirical experiments, support claims,
  release/proving dispatch, publication, or credential/Environment/access
  change; closed-campaign limits remain unchanged. Retain applicable independent
  reviews and `GOV-011` disposition; close only on an explicit further
  repository-owner request.

### Prepare the Release Plan 2A public NuGet cohort

- **Work carrier:** [Issue #1978](https://github.com/hcoona/three/issues/1978) and
  linked readiness pull requests, retaining [Issue #1679](https://github.com/hcoona/three/issues/1679).
- **Accepted inputs:** repository governance and
  [engineering principles](engineering/engineering-principles.md), root
  `Directory.Packages.props`, `global.json`, and `renovate.json`, the
  [release triage policy](engineering/public-release-triage.md), Workflow
  Delivery's [.NET](../src/private/app/workflow-delivery/docs/integration/dotnet.md)
  and [handoff](../src/private/app/workflow-delivery/docs/agent-handoff.md)
  records, plus unit-owned records linked from #1978.
- **Advancement and outcome:** prepare the nine admitted NuGet libraries: finish
  the scoped outstanding behavior/API repairs and shared target/build work,
  reconcile the seven official NuGet clients as a version-8 cohort, and repair
  SDK 11 compilation/mixed-endpoint execution without coupling the controller's
  target runtime to native MSBuild. Add embedded symbols, bounded release notes,
  metadata/license payloads, consumer presentation, qualification, and a
  credential-free coordinated dry run. Limit Nanopass to the accepted completed
  implementation's package, presentation, and qualification.
- **Permitted external and paid effects:** routine credential-free local/CI only.
- **Exclusions and closure:** no proving, publication dispatch, credential/access
  change, artifact promotion, architecture rewrite, new runtime matrix or release
  unit, or Nanopass implementation/API expansion. Delete after source, package,
  presentation, qualification, and dry-run acceptance; version transition and
  Official dispatch remain owner directed. Retain reviews, `GOV-011`, and `Validate`.

### Design and plan sheet-music recognition

- **Work carrier:** [Issue #686](https://github.com/hcoona/three/issues/686),
  its sub-issues, and their linked design/planning pull requests.
- **Accepted inputs:** repository governance, record, and
  [engineering principles](engineering/engineering-principles.md) authorities,
  [documentation portal](README.md), and accepted records under
  `src/private/app/sheet-music-omr/` (findings in #686 and its sub-issues remain
  unreviewed inputs until checked under `research-evidence-review`).
- **Advancement and permitted effects:** refine the design, workstream
  decomposition, and admitted project records under
  `src/private/app/sheet-music-omr/` (product language and packaging remain
  undecided) for recognizing photographed/scanned piano scores into editable
  notation; permit read-only local inspection of the owner's private
  transcription repository and desk-study archive (model-service processing of
  agent-read content is accepted by the owner, while public records/Issues/PRs
  exclude private paths, piece identities, and score content in favor of
  anonymized batch numbers and aggregate counts) plus Issue/sub-issue creation
  and editing.
- **Exclusions and closure:** no new workstream implementation, runtime
  experiment, external tool/package installation, dataset/model download,
  training, inference, paid compute, external score upload, private-repository
  mutation, or publication/credential/access change without its own accepted
  Wave entry. Close only on an explicit further repository-owner request.
