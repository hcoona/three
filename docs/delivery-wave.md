# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Deliver native xUnit v3 test logging

- **Work carrier:** [#2037](https://github.com/hcoona/three/issues/2037) and its
  linked implementation and release pull requests.
- **Accepted inputs:** the package split in #2037, the existing
  [xUnit v2 logging contract](../src/public/lib/MicrosoftExtensions.Logging.Xunit/README.md),
  and the [Delivery V3 NuGet product recipe](../src/private/app/workflow-delivery/docs/integration/dotnet.md#concrete-nuget-release-integration).
- **Advancement and permitted effects:** implement `MicrosoftExtensions.Logging.Xunit.V3`
  for the native xUnit v3 helper. Share logging behavior while preserving the
  existing v2 package identity, public API, target frameworks, and output.
  Qualify both packages with isolated NuGet consumers and admit the companion
  for its first Official release through the existing nuget.org recipe.
  Allow credential-free local validation and ordinary pull request CI.
- **Exclusions and closure:** each release dispatch requires a separate explicit
  owner instruction, and live publication requires the existing Environment
  approval. Exclude credential, access, or release mechanism changes. Retire
  after the companion's first Official release and consumer acceptance are verified.

### Prepare cf-ddns-updater APT delivery through Cloudsmith

- Use [#1486](https://github.com/hcoona/three/issues/1486) and its sub-issues as
  the work carrier. The [updater requirements](../src/public/app/cf-ddns-updater/docs/requirements.md)
  and [Delivery V3 release requirements](../src/private/app/workflow-delivery/docs/requirements.md#release-delivery)
  govern the preparation. Treat OIDC access after the Cloudsmith trial as a planning assumption.
- Qualify `amd64` packages for Debian 13 and Ubuntu 24.04 and 26.04 LTS, including
  the systemd lifecycle, migration, and user documentation. Implement and qualify
  the Official Cloudsmith APT destination in Delivery V3 for this release unit.
  Allow credential-free local and governed CI validation.
- Establish one protected GitHub Environment in `hcoona/three` and one dedicated
  Cloudsmith service account with `Write` access scoped to `hcoona/one`. Configure
  one OIDC provider binding that identity to the reviewed release workflow on
  `main` and its Environment. Under an accepted protocol and explicit owner
  dispatch and Environment approval, permit up to two hosted identity-check
  attempts, counting failed and aborted starts, with zero package uploads.
- Exclude package publication, live release dispatches, production installs,
  and changes to billing, signing keys, OSS registration, or unrelated access.
  Retire after package and release preparation are accepted on `main` and the
  owner has reviewed the OIDC verification result.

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

### Execute W8 CUDA-accelerated OMR flywheel, RL and gated TEST evaluation

- **Carrier and scope:** [#1500](https://github.com/hcoona/three/issues/1500)
  (W8) and [#1499](https://github.com/hcoona/three/issues/1499) (W7), under
  [#686 design and privacy bounds](#design-and-plan-sheet-music-recognition).
  Provision the isolated CUDA-accelerated W8 GPU runtime, execute the W8
  flywheel, silver-gating, and verifiable-RL `TRAIN_DEV` evaluations, and (if
  passing the protocol's `TRAIN_DEV` improvement gate) execute one
  pre-registered `"W8-pilot-final"` `TEST` pass on local RTX 4090 (`24 GiB`).
- **Bounds:** accept
  [`OMR-REQ-033`](../src/private/app/sheet-music-omr/docs/requirements.md#omr-req-033-w8-cuda-flywheel-silver-gating-grpo-and-single-test-pass)
  and the
  [W8 GPU protocol](../src/private/app/sheet-music-omr/docs/training-protocol.md#w8-cuda-flywheel-learning-curve-silver-gating-and-grpo-protocol)
  before execution; enforce `w8-download-ledger.json` (`<= 5 GB`),
  `w8-run-ledger.jsonl` (`<= 5` `setup_venv` at `1,800 s`, `<= 40`
  `train_gpu_w8` at `4.0 h`, `<= 35` offline `unshare -rn` `eval_traindev_w8`
  at `300 s`/system-crop, `<= 1` pre-registered `pilot_test` `"W8-pilot-final"`
  pass at `pilot_touch_index == 2` preserving touch `3 / 3`), `RUNS/w8-*`
  `<= 60 GB` (`<= 2 GB`/run), and read-only W1–W7 ledgers (`w2-touch-log.jsonl`
  lines `1..7` bit-identical).
- **Exclusions and closure:** `0` paid/cloud compute, external score uploads,
  private-input or `w6-gpu-venv` mutations, weight publication, or
  live-workflow/release/credential changes. Publish `scan-public-report`-clean,
  independently reviewed results to #1500, #1499 and #686, update
  portal/handoff, and delete this entry on completion or stop.

### Implement the WebHDFS file provider 2.0.0 contract

- **Work carrier:** [Issue #2049](https://github.com/hcoona/three/issues/2049)
  and its implementation pull request.
- **Accepted inputs:** The [provider-semantics design and models](../src/public/lib/WebHdfs.Extensions.FileProviders/docs/design/provider-semantics.md)
  and the existing [package contract](../src/public/lib/WebHdfs.Extensions.FileProviders/README.md)
  as the migration baseline.
- **Advancement and permitted effects:** Implement the 2.0.0 read-only contract
  for rooted path handling, immutable file and directory metadata, WebHDFS and
  HttpFS response mapping, live streams, polling, and provider ownership. Align
  the owning records, compatibility and version metadata, and use local
  fixtures and ordinary pull request validation to exercise the new behavior.
- **Exclusions and closure:** No credentialed or live cluster experiments,
  supported target framework or distribution scope changes, release workflow
  dispatches, or publication. Retire this entry in the implementation pull
  request once the contract, migration guidance, and validation are ready to
  merge.
