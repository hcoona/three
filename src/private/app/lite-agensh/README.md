# LiteAgensh

LiteAgensh runs a team of equal coding peers against one goal on one machine.
Each peer has its own Git worktree and Copilot conversation. Peers claim work,
exchange messages, review concrete Git heads and request integration through
nine MCP tools. The coordinator owns the shared native host, integration ref,
verification commands and one WAL SQLite database per run.

The organization model comes from [_Agensh: Scaling Organizational Intelligence
to 1,024 Agents_](https://arxiv.org/html/2609.26781v1) and the
[upstream project](https://github.com/microsoft/Agensh/tree/2dae4e14a653da48549fd9aa093f834841475d6c).
[Third-party attribution](THIRD-PARTY-NOTICES.txt) accompanies the executable.

## Run locally

Build the [project](LiteAgensh.csproj) with the repository's .NET SDK. Put the
goal in Markdown and supply a [YAML configuration](examples/run.yaml) with an
Git checkout and a new run directory outside it. Relative paths are
resolved from the YAML file. The example creates a separate demo repository and
state directory as siblings of this checkout. An operator who starts the demo
uses their authenticated Copilot account and the configured allowance. Local
verification uses the controlled test provider.

```shell
dotnet build src/private/app/lite-agensh/LiteAgensh.csproj
dotnet run --project src/private/app/lite-agensh -- init --config src/private/app/lite-agensh/examples/run.yaml
dotnet run --project src/private/app/lite-agensh -- preflight --state ../lite-agensh-demo-run
dotnet run --project src/private/app/lite-agensh -- run --state ../lite-agensh-demo-run
```

From another terminal, use `status` to inspect a run, `tool` to participate
as the owner and `pause` to request a stop. Use `run` to continue a paused
cohort within its original deadline. `finalize` checks the labeled integration
commit and returns a durable verdict. Keep the commit you want to retain
before using `cleanup` to retire the run-owned worktrees, refs and state.

## Design and verification

| Question                                                          | Source                                                                                                  |
| ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| What behavior do the peers and operator observe?                  | [Requirements](docs/requirements.md) and [atomic TLA+ specification](specs/AtomicOrganization.tla)      |
| Which component owns a transition, and where does it commit?      | [Architecture](docs/architecture.md) and [coordination models](specs/)                                  |
| What can CLI, SDK, MCP, Git and SQLite callers rely on?           | [Implementation contracts](docs/implementation-contracts.md) and [YAML schema](schemas/run.schema.json) |
| How do I rerun the proofs, model checks and controlled scenarios? | [Verification](docs/verification.md) and [validation basis](docs/validation.md)                         |
| Where did the abstractions and SDK constraints come from?         | [Provenance](docs/upstream-migration.md)                                                                |

The v2 executable uses a dedicated v2 state directory. Historical operational
evidence for v1 is retained in [Git history](https://github.com/hcoona/three/tree/a83cd1da436d8df55f1290706c1c86b7f363a1a3/src/private/app/lite-agensh/docs).
The paid [32-peer audit](https://github.com/hcoona/three/issues/1552) remains
suspended until a refreshed operational protocol and an explicit new
[Delivery Wave grant](../../../../docs/delivery-wave.md) are accepted.
