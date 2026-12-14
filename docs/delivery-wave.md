# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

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
  new renderer batches under this entry, real-data weight publication,
  release/credential changes, or private-repo, prior-venv, or W1–W8 settled ledger mutations
  (except the authorized `w2-touch-log.jsonl` line-9 append). Publish
  privacy-scanned, reviewed results to #2281–#2284, #1499 and #686, update
  portal/handoff, and retire on completion or owner stop.

### Qualify local synthetic piano scores for W9c

- **Work carrier:** [#2283](https://github.com/hcoona/three/issues/2283) under
  [#686 design and privacy bounds](#design-and-plan-sheet-music-recognition).
- **Accepted inputs and scope:** extend the OMR
  [synthetic](../src/private/app/sheet-music-omr/docs/synthetic-protocol.md) and
  [training](../src/private/app/sheet-music-omr/docs/training-protocol.md)
  protocols. Require their independent review and acceptance on `main` before
  running this extension. Implement offline paired rendering, augmentation,
  label visibility checks and matched development comparisons.
- **Permitted effects:** after per-item rights and work exclusion checks,
  use read-only staged W6 permissive sources and locally held public-domain
  Mutopia editions. Limit locally held IMSLP scans to aggregate appearance
  statistics. Treat notation as data only. Use installed, isolated MuseScore
  and Verovio for new batches in fresh private run directories. Limit training
  and evaluation to the W9 local workstation, cached Qwen3.5-2B, synthetic
  data and fold-isolated, read-only `TRAIN_DEV` under W9 safeguards. Stop on
  uncertain provenance, isolation failure or split leakage.
- **Exclusions and closure:** no `TEST` access, acquisition, installation,
  paid or cloud work, uploads, publication of scores or weights, private
  repository writes or changes to settled ledgers. Preserve W9 limits.
  Retire on reviewed aggregate disposition in #2283 or owner stop.

### Pilot a private engineering harness and formal development workflow

- **Work carrier:** [#2465](https://github.com/hcoona/three/issues/2465).
- **Accepted inputs and scope:** Use the [record system](governance/record-system.md),
  [engineering principles](engineering/engineering-principles.md) and the
  pilot projects' accepted contracts. Make formal specification and verification
  the default for behavior changes in shared guidance, choosing methods by
  property. Implement one .NET 11 application under
  `src/private/app/engineering-harness/` to locate the governing context,
  explain change impact and run applicable checks. Limit adoption to LiteAgensh
  workspace recovery, CircularList overflow and nbgv-python version projection.
- **Permitted effects:** Credential-free local and ordinary CI checks using
  repository inputs and disposable test state. Keep Workflow Delivery responsible
  for candidate qualification. Show changes to commitments or verification
  obligations separately for independent review and owner disposition.
- **Exclusions and closure:** No product retirement, public contract changes,
  new merge gates, paid sessions, private data, live service experiments,
  access changes or publication. Retire on delivery of the reviewed workflow,
  application and three pilot journeys, or on owner stop.
