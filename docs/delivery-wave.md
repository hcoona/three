# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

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
- **Exclusions and closure:** exclude classic PATs, bridge-owned credential caching,
  GitHub Packages, and legacy compatibility. CI authentication requires a new
  owner scope decision based on a concrete need. Real sign-in, host installation,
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
