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

Build the [project](src/LiteAgensh.csproj) with the repository's .NET SDK. Put the
goal in Markdown and supply a [YAML configuration](examples/run.yaml) with a
Git checkout and a new run directory outside it. Relative paths are
resolved from the YAML file. The example creates a separate demo repository and
state directory as siblings of this checkout. An operator who starts the demo
uses their authenticated Copilot account and the configured allowance. The [offline checks](docs/06-acceptance/verification.md) use controlled peers.
Review the goal and trusted native permissions before using the real CLI.

```shell
dotnet build scopes/lite-agensh/src/LiteAgensh.csproj -p:RestoreLockedMode=true
dotnet run --project scopes/lite-agensh/src -- init --config scopes/lite-agensh/examples/run.yaml
dotnet run --project scopes/lite-agensh/src -- preflight --state ../lite-agensh-demo-run
dotnet run --project scopes/lite-agensh/src -- run --state ../lite-agensh-demo-run
```

On Linux, use the same stable, writable absolute temporary directory
for the controller and helpers. Keep procfs available for [long or
non-normalized paths](docs/04-contracts/runtime.md#local-pipes).

From another terminal, use `status` to inspect a run, `tool` to participate
as the owner and `pause` to request a stop. Use `run` to continue a paused
cohort within its original deadline. `finalize` checks the labeled integration
commit and returns a durable verdict. Keep the commit you want to retain
before using `cleanup` to retire the run-owned worktrees, refs and state.

## Design and verification

Use the [engineering guide](docs/README.md) for the runtime contracts,
models, proofs and controlled reproductions. The v2 executable needs its
own v2 state directory. [Older operational evidence](https://github.com/hcoona/three/tree/a83cd1da436d8df55f1290706c1c86b7f363a1a3/src/private/app/lite-agensh/docs)
is not a v2 audit. The paid [32-peer audit](https://github.com/hcoona/three/issues/1552)
remains suspended pending a refreshed protocol and explicit new
authorization. Neither repository validation nor this example grants it.
