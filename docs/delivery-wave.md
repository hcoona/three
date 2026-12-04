# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Install and smoke-test the unofficial Entra CLI on the owner's host

- **Work carrier:** [PR #2285](https://github.com/hcoona/three/pull/2285)
  and its protocol and evidence PRs.
- **Scope and inputs:** the accepted project records and a separately accepted,
  independently reviewed host protocol. Use the owner-approved Windows x64
  development package from CI run `47421499161` attempt `1` for merged commit
  `a9b3fcb3e3d5627de40fe70bcac8d6c00268aa95`, after verifying its retained
  preparation record and SHA-256
  `bb019673926089ced7e9149b9b8c73c2358427b0989b68de200fbf0505e9fa74`. Replace
  the existing installation on the
  owner-designated Windows x64 host, retaining a recoverable backup. Verify
  startup, version, help and a malformed request.
- **Owner risk decision and limits:** permit one bounded installation sequence
  and at most one non-interactive authentication attempt using the owner's
  existing work account, including normal broker/session/cache updates and
  bounded read-only observation of CLI-owned windows. Count failed starts;
  never capture account identifiers or tokens in public evidence.
- **Exclusions and closure:** no interactive sign-in, consent or account changes,
  resource calls, publication, registry or PATH changes, or cache clearing.
  Stop on unexpected prompts or state changes; close after sanitized evidence.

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
