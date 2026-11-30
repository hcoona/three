# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Align application target frameworks to .NET 11

- **Work carrier:** [PR #2110](https://github.com/hcoona/three/pull/2110) and
  linked implementation pull requests.
- **Accepted inputs and scope:** Use the shared .NET 11 target framework for
  repository applications and their supporting projects, retaining Windows
  platform version qualifiers where required. Update affected build, test, and
  packaging configuration and keep ordinary public libraries' existing .NET
  10, .NET 11, and compatibility assets.
- **Permitted effects:** Local implementation and verification, and ordinary
  pull request CI, including Windows build and packaging verification.
- **Exclusions and closure:** Preserve azureauth-unofficial and Nanopass
  targets, both Roslyn generators' .NET Standard 2.0 targets, and unrelated
  test fixture contracts. Exclude live release or publication, credential
  changes, and public library support contract changes. Retire the entry
  after the authorized alignment merges with its validation evidence.

### Qualify multi-runner GitHub Release preparation in Delivery V3

- **Work carrier:** [#2102](https://github.com/hcoona/three/issues/2102)
  and [#2108](https://github.com/hcoona/three/issues/2108), the Delivery V3
  slice of [#1859](https://github.com/hcoona/three/issues/1859).
- **Accepted inputs:** Workflow Delivery V3
  [requirements](../src/private/app/workflow-delivery/docs/requirements.md)
  and [GitHub Release integration](../src/private/app/workflow-delivery/docs/integration/github-release.md).
- **Advancement and outcome:** review and model the release-preparation
  contract before implementing it. Build and qualify the complete original
  archive set from one bound request across Linux x64 and Arm64, Windows x64,
  and macOS x64 and Arm64. Validate with credential-free fixtures and ordinary
  CI, preserving existing GitHub Release and ImageOcclusionEditor behavior.
- **Exclusions and closure:** no product changes, public promotion, product
  release-unit admission, release workflow dispatch, publication, external
  proving, or credential, access, or GitHub Environment changes. Retire this
  entry when the reviewed contracts, model evidence, implementation, and
  fixture and regression verification are accepted on `main`.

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
