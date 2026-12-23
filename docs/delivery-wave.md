# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Release Entra CLI 1.0.0 on GitHub and WinGet

- **Work carrier:** [Issue #2523](https://github.com/hcoona/three/issues/2523).
- **Accepted inputs and scope:** Apply the Entra CLI [release gates](../src/public/app/unofficial-microsoft-entra-authentication-cli/docs/validation/strategy.md#release-gates)
  and [GitHub Release integration](../src/private/app/workflow-delivery/docs/integration/github-release.md).
  Complete the first manual WinGet listing of the [published Windows 11 x64 ZIP](../src/public/app/unofficial-microsoft-entra-authentication-cli/docs/validation/first-release-disposition.md#exact-replacement-subject)
  for `entra-auth-unofficial` 1.0.0, with its unchanged opt-in Visual Studio
  Profile and Protocol 1. Preserve the release disposition and original
  observation limits; no Microsoft endorsement or new support evidence implied.
- **Permitted effects:** Keep the [qualification protocol's cumulative limits](../src/public/app/unofficial-microsoft-entra-authentication-cli/docs/validation/first-release-qualification.md#sequential-execution).
  The release, SDK PATH repair, administrator window, validator retry and
  [local cycle](https://github.com/hcoona/three/issues/2523#issuecomment-7818828339)
  are spent. After independent review and protocol acceptance on `main`, the
  owner allows one non-elevated repair of the designated user's PATH: remove
  only the unique literal entry for the deleted WinGet local 1.0.0 install
  directory. Verify removal, unchanged registry value type, and exact text
  and order of all surviving entries by readback. Stop on ambiguity, drift,
  concurrent change or uncertain outcome. Disclose the uninstall limitation;
  do not report manual cleanup as automatic removal. After the applicable
  gates and separate owner instruction, allow one manual community manifest
  PR for that asset and the remaining community install, launch and removal
  on the same host. Preserve verified byte binding, hash and malware checks,
  technical and storefront controls and sanitized-only retention.
- **Exclusions and closure:** No implicit Profile, other registrations or
  targets, account/tenant setup or consent changes, cache clearing, further
  elevation, security policy changes, replacement of published bytes, or WinGet
  automation. Retire after both destinations and scoped validation evidence
  are verified and recorded, or on owner stop.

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
  label visibility checks and matched development comparisons. Permit a
  separate fresh intake and repartition of the staged PDMX archive under
  independently reviewed protocols accepted on `main` before that run.
- **Permitted effects:** for fresh intake only, allow an isolated exclusion
  check against the pinned exclusion manifest and non-notation work
  identities from the existing local batch status, read-only. Require
  per-item rights and exclusion checks before using fresh PDMX, staged W6
  permissive sources or local public-domain Mutopia editions. Limit local
  IMSLP scans to aggregate appearance statistics. Treat notation as data
  only. Use installed, isolated MuseScore and Verovio in fresh private run
  directories. Limit training and evaluation to the W9 local workstation,
  cached Qwen3.5-2B, synthetic data and fold-isolated, read-only `TRAIN_DEV`.
  Stop on uncertain provenance, isolation failure or split leakage.
- **Exclusions and closure:** no other `TEST` access (including scores,
  images, predictions or evaluation), acquisition, installation,
  paid or cloud work, uploads, publication of scores or weights, private
  repository writes or changes to settled ledgers. Preserve W9 limits.
  Retire on reviewed aggregate disposition in #2283 or owner stop.

### Extend W9c development to local CPU and Azure ML A100 Spot

- **Work carrier:** [#2283](https://github.com/hcoona/three/issues/2283) under
  [#686](#design-and-plan-sheet-music-recognition). Keep the original local
  RTX 4090 grants and limits unchanged. This separate route grants no pilot.
- **Accepted inputs and scope:** Extend the [OMR records](../src/private/app/sheet-music-omr/README.md#records-and-authority)
  for development with the pinned Qwen3.5-2B. Require independently reviewed
  requirements and protocols on `main` before any extended execution. Allow
  offline preparation, diagnostics, fitting and evaluation on the owner's
  local CPU, including fold-isolated read-only `TRAIN_DEV`. Keep private
  scores, real-adapted weights, source admission and rendering local.
- **Permitted effects:** Use the owner's existing Entra session for the
  designated personal OMR Azure ML workspace and its job storage. Allow
  scoped read-only preflight and cost checks, no-data checks and synthetic-only
  jobs on one serverless A100 Spot node at a time. Permit upload of minimal
  rights-cleared, hash-bound inputs, pinned runtime image use, private result
  retrieval and cancellation and cleanup of this work's jobs and assets.
  Precharge each billable effect in one durable ledger. Limit this Azure
  extension to **USD 100 all-in and 24 GPU-hours**, including failures,
  preemptions and retries. Stop new work on either limit or uncertain cost,
  balance, identity, provenance, isolation, job status or split integrity.
- **Exclusions and closure:** No on-demand fallback, infrastructure, quota or
  access changes, new corpora or models, `TEST`, releases, archive access via
  Azure ML or changes to prior ledgers. Retire after reconciliation, cleanup
  and reviewed disposition in #2283 or on owner stop; retain all charges.

### Retain four private OMR reproducibility snapshots

- **Work carrier:** [#2283](https://github.com/hcoona/three/issues/2283) under
  [#686 privacy bounds](#design-and-plan-sheet-music-recognition).
- **Accepted inputs and scope:** separate from [local qualification](#qualify-local-synthetic-piano-scores-for-w9c),
  keep the W9c data-preparation and matched-comparison snapshots for owner
  recovery, the completed metronome work (one interim snapshot) and one
  workstation migration snapshot through OMR-97Q. Require a private,
  rights-checked allowlist manifest for each snapshot.
  Keep project decisions on GitHub and public records free of private details.
- **Permitted effects:** use existing owner sessions in the personal domain
  only. Append reproduction instructions, code, sanitized receipts and version
  references to the designated private Azure DevOps Git repository (LFS for
  binaries). Create only new version-pinned packages of approved synthetic
  data, synthetic-only adapters and reproduction inputs in the designated
  private Azure Blob container using Entra authentication. For the interim
  snapshot, limit Blob content to first-party synthetic fitting inputs and
  exclude all weights from both stores. For migration, exclude all weights
  from both stores and limit Blob to first-party synthetic fitting inputs,
  OMR source changes, recipes and sanitized numerical checks. Carry the upload
  charges forward in private Git; no reset or parallel spending. Allow metadata
  checks of both destinations. Keep the existing cumulative ledger and 16 GiB
  upload limit across both stores and all four snapshots, including prior
  charges. Log payload before each write, including retries and partial transfers. Check
  destination state before retrying. Stop on uncertain balance, rights,
  privacy, identity, destination or integrity.
- **Exclusions and closure:** no real scores, predictions, real-trained weights,
  test material, settled ledgers, session logs, secrets, public releases,
  access changes, cloud compute, destructive writes or cross-domain copies.
  Keep local evidence through remote verification and, for migration, until
  owner confirmation of recovery on the new machine. Retire after all four
  snapshots are verified or on owner stop.

### Restore one workstation's OMR archive access

- **Work carrier:** [#2283](https://github.com/hcoona/three/issues/2283) under
  [#686](#design-and-plan-sheet-music-recognition). Apply the owner's pinned
  migration and archive operations guides and the [snapshot boundaries](#retain-four-private-omr-reproducibility-snapshots).
  Require independent review of the operation before live effects.
- **Access diagnostic:** Before confirming the permitted route, allow one
  additional authenticated, bodyless `HEAD` from that workstation to the
  exact pinned migration version with the owner's existing silent personal
  session. No redirects, retries, fallback, listings, ranges or access
  changes for this check. Stop there on any outcome. Keep only sanitized
  private evidence. Other Blob data-plane checks and recovery still require
  a verified route; this exception renews no prior allowance.
- **Permitted effects:** With existing silent sessions, check the designated
  workstation's public IPv4 egress independently and verify coverage in the
  designated read-only inventory. Keep inventory data in its source domain.
  Inspect the personal archive's network settings and access. Allow a reviewed
  private runbook and validation change for public IPv4 CIDRs, and at most
  one added rule for that egress: one address or a wholly verified subnet
  of at most 256 addresses. Use only the owner's private infrastructure
  repository and archive pipeline on the approved main revision, including
  the owner's expressly delegated environment approval after an exact
  preview. Respect required independent approvals. Allow one deployment
  and one matching rollback through the same gates. Reconcile run IDs
  before acting; stop on ambiguity, drift or any unrelated effect.
- **Verification and closure:** Allow one verification-tool update under
  the existing private Git upload limit and continuous accounting. Verify
  metadata before one pinned migration package read (at most 32 MiB) and
  offline integrity check in fresh private storage. No broader access, new
  roles, keys, bypasses, unpinned reads, training, `TEST`, publication or new
  snapshots. Preserve originals until owner confirmation. Retire after
  verified disposition or owner stop.

### Replace BinaryFormatter in options change deduplication

- **Work carrier:** [#1793](https://github.com/hcoona/three/issues/1793)
  under [#2465](https://github.com/hcoona/three/issues/2465).
- **Accepted inputs and scope:** Apply the [behavior-change workflow](engineering/engineering-principles.md#default-workflow-for-behavior-changes)
  to the [existing `OnChangeDedup` contract](../src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/README.md).
  Specify, implement and verify a replacement without `BinaryFormatter` or
  its runtime opt-ins. Cover observable equality and reload ordering for
  default and named options, caller migration and Native AOT compatibility
  on modern .NET. Limit [engineering harness](../src/private/app/engineering-harness/README.md)
  changes to this journey.
- **Permitted effects:** Credential-free local and ordinary CI checks using
  repository inputs and disposable consumer projects.
- **Exclusions and closure:** No target framework changes, publication or
  new CI gate. This grant does not approve a public API or compatibility
  change. Retire on reviewed delivery of the replacement, migration guidance
  and implementation evidence with explicit owner disposition of contract
  changes, or owner stop.
