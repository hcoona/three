# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Rename Coding Agent Notifier

- **Work carrier:** [PR #2304](https://github.com/hcoona/three/pull/2304)
  and its linked implementation PR.
- **Accepted inputs and outcome:** Rename the existing VS Code Copilot Telegram
  Hook product to Coding Agent Notifier, including its project, CLI artifacts,
  documentation and release identity. Keep the existing Copilot and Telegram
  integration functional while allowing future agent and delivery integrations.
- **Permitted effects:** Credential-free local development, tests, and ordinary
  CI validation. No live publication or host installation is authorized.
- **Exclusions and closure:** Existing installations and credentials need no
  migration or compatibility path. Additional agent or delivery integrations
  are outside this grant. Close when the rename is delivered and validated.

### Rebuild the credential provider as Dev Credential Bridge

- **Work carrier:** [PR #2294](https://github.com/hcoona/three/pull/2294)
  and its linked modeling and delivery PRs.
- **Accepted inputs:** the [credential provider records](../src/private/app/azureauth-credprovider/docs/project-breakdown.md),
  the [unofficial Entra CLI records](../src/public/app/unofficial-microsoft-entra-authentication-cli/docs/README.md),
  shared [engineering principles](engineering/engineering-principles.md), and the
  [prior cutover authorization](https://github.com/hcoona/three/pull/2292).
- **Advancement and permitted effects:** design a fresh-install rewrite for local
  development and local publishing. Model each project separately in layered
  TLA+. Check the refinements before implementing each owner-selected journey.
  Target Windows 11 x64, Linux x64/arm64 including x64 WSL 2, and macOS x64/arm64
  with per-OS payloads. Use explicit multi-account bindings and downstream sign-in
  with caller-controlled interaction. Replace official AzureAuth with eligible
  unofficial Entra CLI, Azure CLI, gcloud, AWS CLI, and gh integrations. Extend
  the Entra CLI for admitted journeys within its scope. Permit credential-free
  local and CI tests and internal build artifacts.
- **Read-only acceptance:** Use the owner-confirmed private repository and
  checkout, and the selected private feed, with the existing Windows work session.
  The Git allocation is the original start plus one owner-approved diagnostic
  follow-up to the same remote and checkout. The NuGet allocation remains one
  isolated restore. Use the
  [read-only acceptance protocol](../src/private/app/dev-credential-bridge/docs/windows-cutover-read-only-acceptance.md).
- **Exclusions and closure:** exclude classic PATs, bridge-owned credential caching,
  GitHub Packages, and legacy compatibility. CI authentication requires a new
  owner scope decision based on a concrete need. Other live sign-in, host installation,
  external account or client-registration changes, and publication require separate
  authorization. Retain explicit Client Profile selection and evidence gates. Close
  after the admitted local journeys pass their gates and official AzureAuth is gone.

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
