# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Rename the unofficial authentication CLI

- **Work carrier:** [PR #2277](https://github.com/hcoona/three/pull/2277)
  and its implementation PR.
- **Accepted inputs and scope:** repository governance and the existing
  `azureauth-unofficial` project records. Rename the product's public display
  name to **Unofficial Microsoft Entra Authentication CLI**, move its source
  and test directories to `unofficial-microsoft-entra-authentication-cli`, and
  update references and record bindings. Describe the project as inspired by
  <https://aka.ms/azureauth>, retaining its unofficial status and provenance.
- **Exclusions and closure:** retain the existing command, package, release
  unit and tag identities; no release, publication, credential or access changes.
  Remove this entry in the implementation PR when the rename is complete.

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
