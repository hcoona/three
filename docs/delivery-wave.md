# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Replace the expiring R2 APT parent

- **Work carrier:** [#1841](https://github.com/hcoona/three/issues/1841).
- **Scope:** Replace the existing Broker's dedicated R2 parent once with an
  equivalent parent without a fixed expiry under the reviewed
  [rotation procedure](../src/private/app/r2-oidc-broker/docs/parent-rotation.md).
- **Permitted effects:** Use local Cloudflare CLI OAuth for the existing private
  account and bucket. Disable and retire the predecessor, issue the replacement,
  verify scoped S3 access with one synthetic key and update only the existing
  Broker bindings, Deployer profile and paired GitHub fingerprint. Permit one
  protected deployment with delegated approval, rollback to the recorded
  baseline and cleanup. Continue the existing ledger from 96/120 provisioning
  and 15/18 probe mutations. Preserve all prior charges, USD 5 ceiling and
  storage limits. Require one active parent at most. Stop on uncertainty.
- **Exclusions and closure:** No paid upgrade, access expansion, source object
  change, DNS or Azure change, extra release, bypass or temporary artifact
  authentication. Retire after verified replacement, old token revocation,
  cleanup and sanitized accounting, or reconciled rollback and owner stop.

### Prepare the nbgv-python 3.0 migration

- **Work carrier:** [#2400](https://github.com/hcoona/three/issues/2400)
  under [Release Plan 3](https://github.com/hcoona/three/issues/2344).
- **Scope:** Design the 3.0 contract and revise the version projection models
  for ordering, explicit mappings, commit identity, promotion and channels.
  Reserve implementation for separate owner-directed work after the shared
  design is accepted on `main`. Those workstreams may refine the models and
  implement selected changes to projection, metadata and templates, Hatch
  build lifecycle and command execution. Include migration guidance,
  affected repository consumers and the corresponding Workflow Delivery
  Python input and installed-artifact checks. Preserve release authority,
  destinations and the static version source of nbgv-python itself.
- **Permitted effects:** Local development, credential-free model, build,
  package and consumer checks, and ordinary PR validation.
- **Exclusions and closure:** No release dispatch, publication, protected
  approvals, access changes or reopening of hosted proving campaigns.
  Retire this entry in the final integration PR once the selected changes,
  migration guidance and local candidate qualification are complete.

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

### Execute W9 high-resolution OMR, zoom-in decoding and model evaluation

- **Work carrier:** [#2281](https://github.com/hcoona/three/issues/2281)–[#2284](https://github.com/hcoona/three/issues/2284)
  and [#1499](https://github.com/hcoona/three/issues/1499), under
  [#686 design and privacy bounds](#design-and-plan-sheet-music-recognition).
- **Accepted inputs and scope:** repository governance,
  [engineering principles](engineering/engineering-principles.md), and
  `src/private/app/sheet-music-omr/` records. Accept W9 updates to
  [`requirements.md`](../src/private/app/sheet-music-omr/docs/requirements.md)
  and [`training-protocol.md`](../src/private/app/sheet-music-omr/docs/training-protocol.md)
  before external fetches or private-input runs; implement W9a–W9d and
  efficiency optimizations, re-crop staged `300 dpi` pages, and train,
  fine-tune (synthetic, `4`-fold `REAL_TRAIN`, full-`TRAIN_DEV` refit), and
  evaluate `zai-org/GLM-OCR`, `lightonai/LightOnOCR-3-4B`, optional
  `Qwen/Qwen3.5-4B` control, and cached W6/W8 checkpoints on local RTX 4090.
  Local synthetic and offline `TRAIN_DEV` runs have no run-count, retry, or
  disk-byte quota (retaining protocol timeouts and run logs); run-count capping
  applies solely to frozen `TEST` to prevent multi-round tuning leakage.
- **Permitted external and private-input effects:** fetch only commit- and
  `SHA-256`-locked permissive weights and metadata for those models under
  [`OMR-REQ-027`](../src/private/app/sheet-music-omr/docs/requirements.md#omr-req-027-clean-permissive-recognizer-and-page-detector-model-stack)
  (`<= 100 GB` `4x` ceiling in `w9-download-ledger.json`, charging
  partial/failed transfers); run offline synthetic and read-only `TRAIN_DEV`
  training/evaluation and—only if beating W8 `formal-5` on W9 `TRAIN_DEV`/`G2`
  gates—at most `1` pre-registered `"W9-pilot-final"` `TEST` pass
  (`pilot_touch_index == 3 / 5` in `w2-touch-log.jsonl` under
  [`OMR-REQ-019`](../src/private/app/sheet-music-omr/docs/requirements.md#omr-req-019-test-set-touch-governance-and-stage-s0-baselines),
  preserving lines `1..8` and touches `4..5 / 5`).
- **Exclusions and closure:** `0` paid/cloud compute, external score uploads,
  new renderer batches, real-data weight publication, release/credential
  changes, or private-repo, prior-venv, or W1–W8 settled ledger mutations
  (except the authorized `w2-touch-log.jsonl` line-9 append). Publish
  privacy-scanned, reviewed results to #2281–#2284, #1499 and #686, update
  portal/handoff, and retire on completion or owner stop.
