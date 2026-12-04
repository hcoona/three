# Current Delivery Wave

Current bounded work grants accepted on `main`. See
[work authorization](governance/record-system.md#work-authorization-and-concurrency)
for when a grant is needed and how it ends.

## Authorized Advancements

### Replace the credential provider's official AzureAuth dependency

- **Work carrier:** [PR #2292](https://github.com/hcoona/three/pull/2292)
  and its linked modeling and delivery PRs.
- **Accepted inputs:** the [credential provider records](../src/private/app/azureauth-credprovider/docs/project-breakdown.md),
  the [unofficial Entra CLI records](../src/public/app/unofficial-microsoft-entra-authentication-cli/docs/README.md),
  and shared [engineering principles](engineering/engineering-principles.md).
- **Advancement and permitted effects:** use layered TLA+ specifications for
  delegated authentication, broker failure and lifecycle behavior, and host-tool
  boundaries including Python keyring. Check the relevant refinements before
  implementing each increment of the cutover to the unofficial Entra CLI on
  Windows x64, WSL 2, and native Linux x64, including Linux browser sign-in,
  headless sign-in, and later silent reuse. Extend the CLI and internal packaging
  as needed. Keep host-tool adapters in the credential provider and retain explicit
  Azure Pipelines token handling. Remove official AzureAuth invocation, installation
  requirements, workarounds, and superseded configuration. Permit
  credential-free local and CI validation and internal build artifacts.
- **Exclusions and closure:** real sign-in, host installation, external account
  or client-registration changes, and publication require separate authorization.
  Retain explicit Client Profile selection and the existing evidence gates for
  platform support and release. Remove this entry with the accepted cutover once
  the replacement journeys pass their applicable gates and the official runtime
  dependency is gone.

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
