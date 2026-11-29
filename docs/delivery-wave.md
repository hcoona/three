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

### Complete the Release Plan 2A GitHub release records

- **Work carrier:** [Issue #1807](https://github.com/hcoona/three/issues/1807)
  under [Issue #1978](https://github.com/hcoona/three/issues/1978).
- **Accepted inputs and outcome:** use the nine verified stable NuGet versions
  and their actual publication commit `3879700a8d0e1e8ec1ac9b64971915036637190a`.
  Use that commit's version declarations for tag names and changelogs for
  release notes. Each tag must resolve to that exact commit. Each corresponding
  public stable GitHub Release links to the verified NuGet package.
- **Permitted external effects:** create at most nine missing Git tags and nine
  matching GitHub Releases. Check existing state before each write, retain
  matching records, and stop on conflicting or uncertain state.
- **Exclusions and closure:** no NuGet uploads, GitHub Release asset uploads,
  workflow dispatch, permission changes, or workflow or contract redesign.
  Verify all nine tag targets and Releases, record evidence in #1807, and retire
  this entry. Retain applicable reviews, `GOV-011`, and `Validate`.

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

### Implement carry-decoupled OMR decoding, #1986 contracts and W7 TRAIN_DEV evaluation

- **Carrier and scope:** [#1499](https://github.com/hcoona/three/issues/1499)
  (W7) and [#1986](https://github.com/hcoona/three/issues/1986), under
  [#686 design and privacy bounds](#design-and-plan-sheet-music-recognition).
  Implement carry-decoupled blind segment decoding, blind page/system-windowed
  second-reader alignment (`Qwen/Qwen3.5-2B` + `MonkeyOCRv2-S`), `#1986`
  whole-edition rebinding and `w2-touch-log.jsonl` single-authority lease
  recovery, `#2004` `REAL_TRAIN` `training_voices=True` slicing, and offline
  `TRAIN_DEV`-only evaluation on the local WSL2 RTX 4090 (`24 GiB`).
- **Protocol and runtime bounds:** accept
  [`OMR-REQ-032`](../src/private/app/sheet-music-omr/docs/requirements.md#omr-req-032-segment-decoding-whole-edition-rebinding-and-lease-recovery)
  and the
  [W7 `TRAIN_DEV` protocol](../src/private/app/sheet-music-omr/docs/training-protocol.md#w7-carry-decoupled-segment-decoding-second-reader-alignment-and-train_dev-protocol)
  on `main` before any private-input run (non-private fixture tests remain
  quota-free). Isolate every Linux private-input worker offline with `unshare -rn`,
  preserve all prior ledgers read-only, and charge **every** private `TRAIN_DEV`
  start (including debug, failed, or aborted starts) in
  `DOWNLOADS/w7-traindev-run-ledger.jsonl` within at most `15` starts
  (`300 s`/system-crop heartbeat) and a `20 GB` (`20,000,000,000`-byte) hard
  `RUNS/w7-*` disk cap (`<= 1 GB` reserved write allowance per run, including
  scratch and output).
- **Exclusions and closure:** `0` `TEST` reads or touches (`2 / 3` pilot touches
  preserved; `TRAIN_DEV` results do not authorize `TEST`), `0` downloads, `0`
  GPU training, `0` paid/cloud compute, `0` external score uploads, `0`
  private-input mutations, and `0` live-workflow repository or release/credential
  changes. Merge tested code; publish `scan-public-report`-clean, independently
  reviewed `TRAIN_DEV` results to #1499, #1986 and #686, close #1986 on
  verification, update portal/handoff, and delete this entry on completion or stop.
