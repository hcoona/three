# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Align public product versions and CI with consumed inputs

- **Work carriers:** [#2363](https://github.com/hcoona/three/issues/2363) and
  [#2367](https://github.com/hcoona/three/issues/2367) for version ownership
  and inputs. [#2364](https://github.com/hcoona/three/issues/2364),
  [#2365](https://github.com/hcoona/three/issues/2365) and
  [#2366](https://github.com/hcoona/three/issues/2366) cover related CI work.
- **Scope and outcome:** Design, implement and validate an independent version
  line for each public product from its move to public, and a shared internal
  baseline for private projects. Base public version height on the inputs used
  to produce its artifacts. Preserve native build dependencies and existing
  public dependency floors. Scope group restore and release preparation checks
  to their consumers. Allow documentation-only CI when both revisions establish
  that only documentation and record checks apply. Preserve the required
  `Validate` result for the tested candidate under the
  [Workflow Delivery selection contract](../src/private/app/workflow-delivery/docs/design/repository-and-selection.md).
- **Effects and closure:** Permit repository changes, local builds and tests,
  and ordinary governed PR/CI validation. Exclude release dispatch, publication,
  tag mutation, changes to release scope or access, and paid experiments.
  Retire this entry in the final delivery PR once the version and CI outcomes
  above have been implemented and validated, or on an explicit owner stop.

### Provision and verify the first R2 APT release with federated access

- **Work carrier:** [#1841](https://github.com/hcoona/three/issues/1841) and
  [#2299](https://github.com/hcoona/three/issues/2299).
- **Scope:** Provision R2 APT resources in the existing Cloudflare account,
  using the existing Azure session and Key Vault; all three are designated in
  the private, gitignored root `AGENTS.local.md`. Target only the vault's
  owning tenant and subscription.
  Independently distribute the APT public signing identity and verify the first
  specifically owner-instructed `cf-ddns-updater` Official release. Design,
  implement and locally verify a Cloudflare Worker that accepts the protected
  publisher's GitHub OIDC identity and accesses R2 through a bucket binding,
  without R2 API credentials in the publishing path. Before live effects,
  accept an independently reviewed first-release protocol updated for this
  route and its initial consumption ledger on `main`. Preserve any
  previously charged effects in the running ledger. The owner retains
  protected-Environment approval and each release-dispatch decision.
- **Permitted effects and ceilings:** Create at most one dedicated bucket,
  attach `apt.shuaizhang.cc`, add hostname-scoped cache rules, create one
  dedicated signing identity and one Azure federated publisher identity, store
  signing material in the designated Key Vault, and configure one protected
  GitHub Environment and the required non-secret variables. Create at most one
  Worker with provider-managed HTTPS and a binding to the dedicated bucket.
  Authenticate GitHub OIDC requests and authorize the intended protected
  publisher workflow for reads and conditional writes only, never deletions.
  A separate probe identity or interactive operator session may operate on
  only the four synthetic keys, including their cleanup. Use interactive
  Cloudflare account access or other short-lived administration credentials;
  isolate and remove temporary Cloudflare administration authentication
  material created for this work. Do not create or use a durable Cloudflare
  API token or R2 access key. The Worker and publisher must not store R2 API
  credentials.
  Charge at most 40 provisioning mutation attempts including Worker setup,
  vault writes and those variable changes; 18 probe object mutation attempts
  (reserving four for cleanup); one probe-only cache purge; and one Official
  dispatch. Failed,
  partial and ambiguous starts count. Restrict probe effects to four synthetic
  object keys, production writes to one version's three suite packages,
  indexes and signed `InRelease` pointers, and retained bucket data to 250 MiB.
  Retain up to 250 MiB of qualified originals and sanitized evidence in the
  owner's private local archive directory designated in `AGENTS.local.md`.
  Limit incremental provider charges for operator-run provisioning, probes,
  publication and verification plus the first month of storage and on-demand
  Worker hosting to USD 5.
  Public third-party requests may incur additional charges outside that ceiling.
  Record consumed
  limits and conservative reservations in the protocol's running ledger; stop
  on unknown balance, trust, target or outcome. The single dispatch may invoke
  the native publisher once per needed suite, sequentially; conditional retry
  and reconciliation remain permitted within each invocation. A failed or
  unresolved invocation prohibits starting any further suite.
- **Exclusions and closure:** No other Cloudflare account or APT hostname,
  unrelated access changes, real DDNS token or updater-driven DNS change, host
  installation, private-key disclosure beyond the designated vault and signing contexts,
  extra release dispatch, or deletion of the repository or production
  objects. Use the existing `wslc` runtime for disposable client containers;
  do not install or replace a host container runtime. Publish
  sanitized evidence and retire this entry after the bounded first release and
  cleanup are complete, or stop on the owner's instruction.

### Prepare Cloudflare Worker Deployer and R2 OIDC Broker

- **Work carriers:** [#2350](https://github.com/hcoona/three/issues/2350) and
  [#2351](https://github.com/hcoona/three/issues/2351). Apply the accepted
  [models](https://github.com/hcoona/three/pull/2356),
  [HTTP contracts](https://github.com/hcoona/three/pull/2358) and
  [locally verified update path](https://github.com/hcoona/three/pull/2360).
  Refine the models and their cross-project semantic contract to cover the
  Deployer's first Broker deployment from a provisioned Worker with no selected
  version, as well as subsequent updates.
- **Outcome:** Prepare and locally validate bootstrap tooling, provision the
  Broker Worker resource without a selected version and bootstrap the Deployer.
  Verify protected GitHub jobs can activate the first reviewed Broker version
  and a subsequent reviewed update, retaining their receipts. Before live effects,
  merge an independently reviewed hosted protocol and its initial consumption
  ledger; before hosted effects under this first-deployment path, also merge
  independently reviewed protocol and ledger updates covering it. Before
  hosted effects under the Dashboard token path, merge independently reviewed
  protocol and ledger updates covering that path. The owner retains
  Environment approvals.
- **Targets and effects:** Use only the existing Cloudflare account designated
  for R2 APT in the private root `AGENTS.local.md`, the Workers
  `three-r2-oidc-broker` and `three-cloudflare-worker-deployer`, and the
  `r2-oidc-broker-deploy` Environment and repository variable
  `CLOUDFLARE_BROKER_PROFILE_SHA256` in `hcoona/three`. Use the `cf` session
  established by the owner's interactive login for Cloudflare administration
  and an existing authorized repository-admin session for GitHub settings.
  For token creation only, the owner may instead make one final submission in
  the Dashboard for a Broker-scoped Individual Workers Editor account token.
  Permit configuration of those Workers and settings, at most one intentionally
  created Broker-scoped Individual Workers Editor account token across both
  paths, at most one such token held by the Deployer after its scope is verified,
  and up to ten protected deployment-workflow attempts, counting each dispatch
  or rerun. Remove temporary credential copies created for this work; retain
  the owner's session and the Deployer token. Permit operator recovery of those
  resources without fencing independent in-flight requests.
- **Bounds:** At most 60 Cloudflare mutation attempts outside that Dashboard
  submission and 20 GitHub settings mutation attempts; failed and ambiguous
  attempts count. The Dashboard submission's background requests and their
  possible retries are not covered by the 60-attempt ceiling, so no total
  Cloudflare mutation-attempt ceiling is claimed. The number of tokens created
  by that submission cannot be guaranteed. Count the owner's submission even
  on failure or an unknown outcome; do not submit the Dashboard form again.
  Stop and hand an unknown or duplicate token outcome to the owner. Use Workers
  Free without plan upgrades or new separately billed products. Account for
  existing workloads and the new Workers' traffic against the shared request
  allowance; stop if headroom is unknown or insufficient or existing workloads
  are threatened, or before an action expected to incur incremental charges.
  Retain only sanitized evidence omitting credentials, bearer tokens, private
  account identifiers and paths, and raw sensitive diagnostics. Stop on
  unknown target, authority, remaining allowance or ambiguous effect until
  reconciled.
- **Exclusions and closure:** No credential-exchange implementation or R2
  credential issuance, APT integration, release dispatch, unrelated resources
  or access changes, or deletion of pre-existing resources. This grant does
  not change the separate R2 APT publisher's credential restrictions or
  allowances. Retire it after owner acceptance of hosted evidence or an
  explicit stop.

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
