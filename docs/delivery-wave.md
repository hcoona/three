# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Verify the Windows Entra CLI and Dev Credential Bridge account journeys

- **Work carrier:** [#2349](https://github.com/hcoona/three/issues/2349) under
  [#2344](https://github.com/hcoona/three/issues/2344), with
  [#2346](https://github.com/hcoona/three/issues/2346) and
  [#2348](https://github.com/hcoona/three/issues/2348).
- **Accepted inputs and scope:** Verify the pinned Windows x64 candidate pair
  with the bundled opt-in profile and the owner's two designated Azure Repos
  targets. Follow the [account verification protocol](../src/public/app/dev-credential-bridge/docs/windows-buddy-account-verification.md).
- **Permitted effects:** On the designated Windows 11 x64 host from its WSL
  operator tooling, use only the selected work and personal identities through
  native WAM, ordinary selected-account session updates, read-only Git requests
  to the designated targets, and one retained shallow clone to the designated
  vacant personal destination, including necessary parent directories.
  Keep private inputs local and retain sanitized evidence. Interactive account
  operations require the owner's attendance.
- **Exclusions and closure:** No remote writes, private feeds, broad account or
  host-state changes, modifications to the work checkout, release dispatch, or
  live Buddy admission. Retire after the protocol disposition is recorded.

### Run native WSL Dev Credential Bridge with the Windows Entra CLI

- **Work carrier:** [#2320](https://github.com/hcoona/three/issues/2320).
- **Scope:** Model, implement and validate the native WSL 2 x64 Bridge
  adapters for Git, NuGet, Python keyring and npm/pnpm with the existing
  Windows x64 Entra CLI protocol. Include local setup and synthetic tests.
- **Owner-approved effects:** Under the [WSL verification protocol](../src/public/app/dev-credential-bridge/docs/wsl-verification.md),
  allow the designated Windows 11 WAM session to issue short-lived credentials
  silently to those local WSL processes via interop pipes, with ordinary
  selected-account session updates. Permit read-only access to the two
  designated Azure Repos origins and, for the work role only, the designated
  checkout's Azure Artifacts sources and locked package downloads. Trust
  only the selected local tools and their required child processes.
- **Exclusions and closure:** Stop on unexpected identity, interaction,
  destination, exposure or effects. Keep private inputs local, use temporary
  configuration and caches, and retain sanitized outcomes only. No remote
  writes, live publishing, persistent setup changes, native Linux provider
  or release scope change. Retire with implementation and reviewed outcomes
  or a recorded decision to stop.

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
