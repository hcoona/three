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
  descendants can also see it. The chosen target still determines the credential's
  routing and delivery configuration.
- Native payloads target Windows 11 x64, Linux x64 and arm64, and macOS x64 and
  arm64. WSL 2 is an x64 Linux runtime and interop scenario. Each package contains
  its own platform components. The [unofficial Entra CLI](../../../public/app/unofficial-microsoft-entra-authentication-cli/README.md)
  maintains its own platform and authentication contracts.

## Scope selection

Candidate tools are Git HTTPS, Docker, pip, uv, Twine, dotnet, npm, pnpm, and Cargo.
Eligible providers are the unofficial Entra CLI, Azure CLI, gcloud, AWS CLI, and
`gh` for GitHub Git HTTPS. Each admitted journey needs a specific tool, target
service, operation, provider, and runtime environment. These lists supply the
axes for selection. Platform support follows the applicable validation evidence.

GitHub Packages, classic PATs, bridge-owned credential caching, and legacy
compatibility are excluded. Yarn, Maven, Gradle, Helm, ORAS, Go modules, Visual
Studio, `nuget.exe`, RubyGems, SwiftPM, Universal Packages, and system and generic
package formats are later candidates. CI authentication is outside current
product scope and merits reconsideration only after an explicit owner decision
on a concrete use case. Credential-free repository CI can validate the project.

The first [TLA+ models](docs/models/README.md) cover binding selection and the
credential delivery contract. Add the concrete boundary models for each admitted
journey before implementation.

The Windows x64 journeys use the Unofficial Entra CLI for
[Git HTTPS to Azure Repos](docs/git-entra-windows.md) and
[NuGet restore from Azure Artifacts](docs/nuget-entra-windows.md).
