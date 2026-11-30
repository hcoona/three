# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Recover partial portable GitHub Releases from qualified originals

- **Work carrier:** [#2132](https://github.com/hcoona/three/pull/2132) and its
  linked implementation PR.
- **Accepted inputs:** the [GitHub Release integration](../src/private/app/workflow-delivery/docs/integration/github-release.md)
  and [Release recovery requirements](../src/private/app/workflow-delivery/docs/requirements.md#observation-retry-and-recovery).
- **Advancement:** allow a fresh owner dispatch for the admitted portable
  NativeAOT recipe to recover a partial GitHub Release from one intact,
  retained Release preparation bound to the original target and artifact
  digests. Update the requirements, protocol model, workflow and validation.
  Require a fresh observation and current Environment approval for writes.
- **Effects and closure:** allow local and ordinary PR CI validation. Exclude
  live or dry-run Release dispatches, publication, Environment approval,
  access changes and external proving under this grant. Close after the
  recovery contract and implementation merge with validation.

### Promote and release cf-ddns-updater as portable archives

- **Work carrier:** [#1859](https://github.com/hcoona/three/issues/1859) and its
  linked product issues and pull requests.
- **Accepted inputs:** the
  product requirements routed by the [application portal](README.md#applications)
  and the [Delivery V3 portable NativeAOT contract](../src/private/app/workflow-delivery/docs/integration/github-release.md#portable-nativeaot-preparation).
- **Advancement:** audit the public scope, then move the cleared product, tests,
  and owning records to the public namespace. Admit the product to the existing
  recipe and prepare its Official 1.0.0 portable release with versioning,
  consumer documentation, licenses and notices. Retain product runtime and
  deployment support for `linux-x64` and `win-x64`. Distribute
  `linux-arm64`, `osx-arm64`, and `osx-x64` as build-only archives with
  standard recipe qualification. Both Linux archives carry systemd examples.
- **Effects and closure:** allow credential-free local and governed CI
  validation. Each release dispatch requires a separate explicit owner
  instruction. Official publication also requires existing Environment
  approval. Exclude .deb/APT, live Cloudflare access, production deployment,
  credential or access changes, and new paid or external proving campaigns.
  Retire after the first release is verified and the next prerelease is accepted.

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
