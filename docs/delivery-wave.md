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
  and [validation basis](../src/private/app/lite-agensh/docs/validation.md),
  replace the v1 executable, configuration and tests together with the v2
  equal-peer runtime. Derive the implementation from the TLA+ organization,
  causal stream, Git integration and epoch/scope protocols. Check finite
  configurations with TLC, prove refinement obligations with TLAPS, and
  check the C# implementations of concrete transitions with PAL-CS and
  Pulse/F*. Compile those same implementations into the ordinary .NET
  executable. Record the scope and assumptions of each proof.
- **Permitted effects:** Routine local and CI builds, model checking, proofs
  and controlled scenarios. The verification toolchain may use pinned public
  TLAPS, PAL-CS and F*/Pulse tools and their build prerequisites, including
  the C# annotations required for the verified components. Restrict the
  proof engines and their prerequisites to verification and build time.
- **Exclusions and closure:** No paid native model calls, live audit execution
  under [Issue #1552](https://github.com/hcoona/three/issues/1552), reopening or
  deletion of retained historical ledgers, other new external dependencies, central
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

### Complete Official NuGet publication with GitHub Release anchors

- **Work carrier:** [Issue #2065](https://github.com/hcoona/three/issues/2065)
  and its linked authorization and implementation pull requests.
- **Accepted inputs and scope/outcome:** Under the
  [Workflow Delivery v3 handoff](../src/private/app/workflow-delivery/docs/agent-handoff.md),
  define and implement Git tag and GitHub Release completion for eligible
  Official NuGet publications. Bind both to the selected publication commit,
  preserve NuGet verification, and specify ordering, permissions, assets,
  Latest behavior, conflict handling, and recovery after partial success.
- **Permitted effects:** Routine local and PR CI validation using controlled
  fixtures for normal completion, already-satisfied completion, partial
  failure and recovery, and conflicts. Scope workflow token permissions for
  future owner-governed runs to the jobs that need them.
- **Exclusions and closure:** No release workflow dispatch, live proving,
  package publication, live tag or release mutation, or credential,
  Environment, or repository access changes during this work. Preserve
  existing package and destination eligibility. Retire this grant in the
  final implementation PR after the applicable reviews and validation pass.
