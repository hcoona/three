# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Preserve source listings in hexo-renderer-asciidoc 4.x

- **Work carrier:** [#2404](https://github.com/hcoona/three/issues/2404) and
  [#549](https://github.com/hcoona/three/issues/549), following the
  [#2343 assessment](https://github.com/hcoona/three/issues/2343).
- **Scope:** Implement and verify focused fixes in `hexo-renderer-asciidoc`
  for template literals in highlighted post listings and lost indentation.
  Define and test the supported mapping of listing metadata and inline
  formatting, retaining numbered callout text. Document authoring limits
  and preserve the existing async interface and Hexo tag defaults.
- **Permitted effects:** Local builds, credential-free tests with synthetic
  inputs, local package validation and ordinary PR validation.
- **Exclusions and closure:** No changes to include resolution, trust,
  global brace encoding or post ingestion. No new hooks, AST highlighter,
  release dispatch or publication. Retire this entry in the final delivery
  PR for both issues.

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

### Extend Coding Agent Notifier to the VS Code Copilot harness

- **Work carriers:** [#2185](https://github.com/hcoona/three/issues/2185)
  and [#2186](https://github.com/hcoona/three/issues/2186).
- **Accepted inputs and scope:** Use the [notifier requirements](../src/public/app/coding-agent-notifier/docs/functional-requirements.md)
  and root notification intent to design, implement and verify user-level
  integration with the default VS Code Copilot harness on Windows and WSL.
  Preserve standalone CLI behavior and avoid duplicate delivery. Plan Local
  retirement and support migration of project-owned registrations while
  preserving unrelated settings and a usable path for existing users.
- **Permitted effects:** Public source inspection, local development and
  credential-free verification using isolated temporary homes, synthetic
  sessions, local substitutes for external services and ordinary PR checks.
- **Exclusions and closure:** No real accounts, private transcripts, external
  notifications, paid inference, persistent host changes, releases or new
  harnesses beyond the editor transition. Keep unsupported paths unavailable
  and retain Local while the replacement or removal milestone is unverified.
  Retire the entry when the integration and migration work merges or the
  owner ends the workstream.

### Implement local signing for the R2 APT Broker

- **Work carrier:** [#2350](https://github.com/hcoona/three/issues/2350) and
  [design PR #2387](https://github.com/hcoona/three/pull/2387).
- **Accepted inputs and scope:** Implement and verify the selected
  [local signing design](https://github.com/hcoona/three/blob/13a27298363fb760fbbb8886a6b1850658833af5/src/private/app/r2-oidc-broker/docs/adr/0002-local-apt-signing.md)
  for the existing Broker. Keep the protected GitHub publisher, exact
  `GetObject` and `PutObject` scope, one designated bucket and separate
  Deployer identity. Retain the publisher's temporary S3 credential interface.
- **Permitted effects:** Local implementation, credential-free verification
  with synthetic inputs and ordinary PR validation. Prepare the operating
  procedure for local-signing acceptance. Carry all consumed effects and
  reservations forward from the first-release ledger.
- **Exclusions and closure:** No live issuance or R2 probes, credential or
  configuration mutations, deployment, publication or release dispatch under
  this entry. The hosted exchange remains stopped at its failed authorization
  control. A separately accepted operational grant and reviewed procedure are
  required before resuming live exchange. Retire this entry after merging the
  locally verified implementation.

### Provision and verify the first R2 APT release with federated access

- **Work carrier:** [#1841](https://github.com/hcoona/three/issues/1841),
  [#2299](https://github.com/hcoona/three/issues/2299) and
  [#2350](https://github.com/hcoona/three/issues/2350).
- **Scope:** Provision R2 APT resources in the existing Cloudflare account,
  using the existing Azure session and Key Vault; all three are designated in
  the private, gitignored root `AGENTS.local.md`. Target only the vault's
  owning tenant and subscription.
  Independently distribute the APT public signing identity and verify the first
  specifically owner-instructed `cf-ddns-updater` Official release. Implement
  the deployed R2 OIDC Broker's exchange for the protected publisher job and
  integrate the publisher's direct S3 access with the resulting temporary
  credentials. Before effects under the local signing route, accept the independently
  reviewed protocol and mirrored ledger amendments on `main` and reconcile
  the running ledger without resetting any charge. The owner retains approval
  of the protected Broker deployment and APT publisher Environments and the
  Official release-dispatch decision.
- **Permitted effects and ceilings:** Create at most one dedicated bucket,
  attach `apt.shuaizhang.cc`, add hostname-scoped cache rules, create one
  dedicated signing identity and one Azure federated publisher identity, store
  signing material in the designated Key Vault, and configure one protected
  publisher GitHub Environment and its required non-secret variables. Use the
  existing Broker and protected Deployer to activate the reviewed exchange
  revision. Update only the existing Deployer profile and matching GitHub
  fingerprint needed to bind the Broker configuration and secret, preserving
  the Deployer's credential, deployment identity, target and approval policy.
  Revoke the previous unbound R2 parent token and issue one replacement
  limited to the same bucket. Bind only its S3 secret key to the Broker for
  [local signing](../src/private/app/r2-oidc-broker/docs/adr/0002-local-apt-signing.md).
  Permit one exchange attempt per Official dispatch with exactly
  `GetObject` and `PutObject`. Verify those rights, expiry and conditional writes
  on synthetic keys before activating production exchange. Confine probe
  and cleanup sessions to the four synthetic keys. Use interactive or short-lived Cloudflare administration access, remove
  temporary administration material, and retain only the approved R2 parent
  and the existing scoped Deployer credential. The workflow receives only
  the temporary child credentials at run time.
  Charge at most 80 provisioning mutation attempts including vault writes,
  Broker and Deployer setup, deployment upload and activation, credential
  issuance and settings changes; 18 probe object mutation attempts
  (reserving four for cleanup); one probe-only cache purge; and one Official
  dispatch. Failed, partial and ambiguous starts count. Restrict probe effects to four synthetic
  object keys, production writes to one version's three suite packages,
  indexes and signed `InRelease` pointers, and retained bucket data to 250 MiB.
  Retain up to 250 MiB of qualified originals and sanitized evidence in the
  owner's private local archive directory designated in `AGENTS.local.md`.
  Limit incremental provider charges for operator-run provisioning, probes,
  publication and verification plus the first month of storage and on-demand
  Worker hosting to USD 5.
  Public third-party requests may incur additional charges outside that ceiling.
  Record consumption and conservative reservations in the protocol's running ledger; stop
  on unknown balance, trust, target or outcome. The single dispatch may invoke
  the native publisher once per needed suite, sequentially; conditional retry
  and reconciliation remain permitted within each invocation. A failed or
  unresolved invocation prohibits starting any further suite.
- **Exclusions and closure:** No other Cloudflare account or APT hostname,
  unrelated access changes, broader credential presets, hosted signing or
  other credential issuers, new Workers, real DDNS tokens or updater-driven
  DNS changes, host package installation, private-key disclosure beyond the designated vault and
  signing contexts, extra release dispatch, or deletion of production objects.
  Verify fresh installs in three disposable amd64 containers through the
  existing host `wslc` runtime. Publish sanitized evidence and retire this entry
  after the bounded first release and cleanup, or stop on the owner's instruction.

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
