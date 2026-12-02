# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Upgrade AzureAuth Unofficial Windows Native AOT to .NET 11

- **Work carrier:** [#2112](https://github.com/hcoona/three/issues/2112) and its
  implementation pull request.
- **Accepted inputs:** The existing [Windows authentication design](../src/public/app/azureauth-unofficial/docs/designs/windows-ado-authentication.md),
  [build requirements](../src/public/app/azureauth-unofficial/docs/product/requirements/quality-build-and-validation.md),
  and [validation strategy](../src/public/app/azureauth-unofficial/docs/validation/strategy.md).
- **Advancement and permitted effects:** Adopt .NET 11 for the `win-x64` Native
  AOT CLI. Align its project and scenario targets, public dependency lock files,
  Windows package preparation, and owning records. Preserve the CLI protocol,
  authentication dependencies, distribution channels, and existing support
  posture. Use ordinary pull request validation and the existing build evidence.
- **Exclusions and closure:** No new real-account or broker experiments, release
  workflow dispatches, publication, or new support claim. Retire this entry in
  the implementation pull request once the migration and owning records are
  ready to merge.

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
