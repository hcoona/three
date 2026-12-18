# Dev Credential Bridge

Dev Credential Bridge is a fresh-install successor to the AzureAuth credential
provider for local development and local publishing. It gives tools credentials
for operator-authorized targets using separately installed authentication providers.
The [Delivery Wave](../../../../docs/delivery-wave.md) owns advancement and effects.

## Product boundary

- Tool adapters handle host protocols and configuration. The bridge selects an
  explicit target binding and delivers the credential form that the tool and
  target service require. The same host can have multiple authorized accounts.
- A binding names the target, authorized operation, provider, and account or
  profile. Request context can select a binding within the operator's configured
  set. Missing or ambiguous authorization yields no credential. A failed provider
  call ends the request.
- The caller controls permission to interact. Missing permission is treated as
  prohibited. Providers own sign-in, session refresh, and reusable state. The
  bridge holds credential material only long enough to validate and deliver it.
- Local command wrapping supports tools that consume process credentials. The
  credential goes into the explicitly launched process environment, whose inheriting
  descendants can also see it. The binding scopes the credential to the chosen
  registry. The tool's own configuration determines its destination.
- Native payloads target Windows 11 x64, Linux x64 and arm64, and macOS x64 and
  arm64. WSL 2 is an x64 Linux runtime and interop scenario. Each package contains
  its own platform components. The [unofficial Entra CLI](../unofficial-microsoft-entra-authentication-cli/README.md)
  maintains its own platform and authentication contracts.

## Delivery phases

1. **Replace the legacy provider.** Start with the Windows x64 Git and NuGet
   paths. Complete local NuGet publishing, Python package install and upload,
   and npm and pnpm workflows launched through the script wrapper. Cut over
   the selected workflows to the Unofficial Entra CLI and remove the old
   provider and its official AzureAuth dependency
   from active build, packaging and workspace configuration.
2. **Extend the Bridge.** Add providers, tools and platform support as concrete
   local workflows are selected. Azure Repos through Azure CLI, GitHub Git
   over HTTPS, Docker and Cargo are candidates.

Cutover acceptance requires a clean package and setup for the selected local
environment, recorded validation of the workflows it replaces, and no
runtime reference to official AzureAuth in those workflows.

## Tool and provider matrix

**Merged** means the adapter is in the repository. The linked journey describes
what has been verified. **Candidate** requires selection and validation. Empty
cells have no planned route.

| Tool and operation               | Unofficial Entra CLI        | Azure CLI                   | gcloud                        | AWS CLI                  | gh CLI                 |
| -------------------------------- | --------------------------- | --------------------------- | ----------------------------- | ------------------------ | ---------------------- |
| Git HTTPS                        | Azure Repos · merged        | Azure Repos · candidate     |                               |                          | GitHub Git · candidate |
| dotnet restore                   | Azure Artifacts · merged    |                             |                               | CodeArtifact · candidate |                        |
| dotnet nuget push                | Azure Artifacts · merged    |                             |                               | CodeArtifact · candidate |                        |
| pip and uv install               | Azure Artifacts · merged    |                             | Artifact Registry · candidate | CodeArtifact · candidate |                        |
| Twine upload                     | Azure Artifacts · merged    |                             | Artifact Registry · candidate | CodeArtifact · candidate |                        |
| npm and pnpm install and publish | Azure Artifacts · merged    |                             | Artifact Registry · candidate | CodeArtifact · candidate |                        |
| Docker pull and push             | ACR · candidate             | ACR · candidate             | Artifact Registry · candidate | ECR · candidate          |                        |
| Cargo download and publish       | Azure Artifacts · candidate | Azure Artifacts · candidate |                               | CodeArtifact · candidate |                        |

Each selected journey specifies the service, operation, provider and runtime
environment. ACR accepts an ACR-scoped Entra token as input to registry
authentication. Azure Artifacts documents a bearer token path for Cargo. Both
services have candidate routes through either Entra provider.
[ACR authentication](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-disable-authentication-as-arm)
and [Azure Artifacts Cargo authentication](https://learn.microsoft.com/en-us/azure/devops/artifacts/troubleshooting#troubleshoot-cargo).

| Platform            | Runtime environments                 | Delivery status                                                                                         |
| ------------------- | ------------------------------------ | ------------------------------------------------------------------------------------------------------- |
| Windows 11 x64      | Native desktop                       | Phase 1 complete. Selected private Git, NuGet, pip and npm reads passed on the Windows host.            |
| Linux x64 and arm64 | Native desktop and headless          | Candidate native payloads.                                                                              |
| WSL 2 x64           | Desktop and headless Linux workflows | [Buddy bundle installation](docs/wsl-bundle.md) or [build from source](docs/wsl-entra.md), silent only. |
| macOS x64 and arm64 | Native desktop                       | Candidate native payloads.                                                                              |

The publishing paths, uv and pnpm were exercised with synthetic Windows
receivers. The journey guides record the operations and credentials observed
in each case.

GitHub Packages, classic PATs, bridge-owned credential caching, and legacy
compatibility are excluded. Yarn, Maven, Gradle, Helm, ORAS, Go modules, Visual
Studio, `nuget.exe`, RubyGems, SwiftPM, Universal Packages, and system and generic
package formats are later candidates. CI authentication is outside current
product scope and merits reconsideration only after an explicit owner decision
on a concrete use case. Credential-free repository CI can validate the project.

All four Entra adapters accept a [tenant selector](docs/windows-bundle.md#tenant-selection)
in each binding. Keep the exact resource GUID when a particular tenant is required.

The first [TLA+ models](docs/models/README.md) cover binding selection and the
credential delivery contract. Add the concrete boundary models for each admitted
journey before implementation.

Current source builds publish all four adapters with Native AOT. For a new
bundle, follow the [Windows](docs/windows-bundle.md#nuget) or
[WSL](docs/wsl-bundle.md#client-configuration) migration instructions. The
older managed plugin uses different discovery settings; follow the README
inside the archive matching your installation.

The [first Buddy release](https://github.com/hcoona/three/releases/tag/buddy/dev-credential-bridge/v1.0.0-beta.265)
provides a [Windows x64 ZIP](docs/windows-bundle.md) and a
[WSL 2 x64 tarball](docs/wsl-bundle.md). The [changelog](CHANGELOG.md)
describes the transition from the internal layout. The Windows bundle
contains the native adapters for these Unofficial Entra CLI journeys.

- [Git HTTPS to Azure Repos](docs/git-entra-windows.md)
- [NuGet source authentication](docs/nuget-entra-windows.md)
- [pip, uv and Twine with Azure Artifacts](docs/python-entra-windows.md)
- [npm and pnpm scripts with Azure Artifacts](docs/npm-entra-windows.md)
