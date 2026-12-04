# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Install and smoke-test the unofficial Entra CLI on the owner's host

- **Work carrier:** This authorization PR and its protocol and evidence PRs.
- **Scope and inputs:** the accepted project records and a separately accepted,
  independently reviewed host protocol. Build the Windows x64 portable package
  from merged commit `a9b3fcb3e3d5627de40fe70bcac8d6c00268aa95`; install one
  verified copy on the owner-designated Windows x64 host in a new versioned
  directory beside the existing installation. Verify startup, version, help,
  and a malformed request without an account or credential.
- **Effects and limits:** at most one persistent installation and one bounded
  smoke-test sequence, with failed starts counted by the protocol. The new
  directory is retained for the owner; the prior installation remains intact.
- **Exclusions and closure:** no authentication, account or broker state access,
  interactive prompts, publication, registry or PATH changes, or modification
  of the existing installation. Close after the sanitized evidence is recorded.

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
