# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Diagnose named-authority reads from native WSL

- **Work carrier:** [#2443](https://github.com/hcoona/three/issues/2443) and
  [#2320](https://github.com/hcoona/three/issues/2320).
- **Scope:** Resolve the open observations in [#2451](https://github.com/hcoona/three/pull/2451)
  under the [authority diagnostics protocol](../src/public/app/dev-credential-bridge/docs/wsl-verification.md#authority-diagnostics).
- **Owner-approved effects:** On the same Windows 11 x64 host and WSL 2,
  use the existing designated sessions silently with the bundled Visual
  Studio legacy WAM Profile. Permit normal selected-account WAM updates,
  short-lived credentials across interop and local comparison of validated
  tenant metadata. Allow only read-only personal Git discovery on the
  designated Azure Repos origin and work NuGet, npm and pnpm reads of
  locked artifacts from the designated checkout's Azure Artifacts feeds.
- **Exclusions and closure:** Keep private inputs local. Stop on unexpected
  account, UI, destination, disclosure or effects. No credential inspection,
  remote writes, checkout changes, cache reset, interactive sign-in,
  product change or publication. Retire with the independently reviewed
  results or stop disposition.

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
