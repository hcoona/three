# Engineering Harness

Use this private .NET application from the repository root to follow the
[behavior-change workflow](../../../../docs/engineering/engineering-principles.md#default-workflow-for-behavior-changes).
It connects behavior questions to existing project records and native checks.
It does not define product behavior, select CI work or qualify a candidate.

## Start with a behavior or a file

Use the [locked workspace tools](../../../../docs/engineering/workspaces.md).
With the mise environment active:

```sh
app=src/private/app/engineering-harness
dotnet run --project "$app" -- context LA-REQ-011
dotnet run --project "$app" -- context src/public/lib/CircularList/CircularList.cs
dotnet run --project "$app" -- impact origin/main
dotnet run --project "$app" -- verify projection
dotnet run --project "$app" -- verify notifier
```

`context` and `verify` accept a journey name, `LA-REQ-011` or an exact
repository-relative input path (Git spelling). `context` returns JSON with the
question, shared guidance, owning records, model, implementation, observations,
local commands and limits. A path is a starting point, not a statement that
the whole file is covered.

| Journey      | What to look for                                                                                                                                                           | What would be wrong                                                                                                                                                                                                                                                                         |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `recovery`   | [LiteAgensh recovery](../lite-agensh/docs/requirements.md#la-req-011-two-phase-cross-store-cas-and-emergent-peer-integration) after death on either side of the Git commit | Recovery writes the target again or settles against the wrong ancestry. The [Linux replay](../lite-agensh/docs/verification.md#workspace-trace-replay) must reject `replayed_update` but classify `missing_guard` as incomplete. One fast-forward proposal does not cover divergent merges. |
| `overflow`   | [CircularList](../../../public/lib/CircularList/README.md#main-api) after adding 30 to a full `[10, 20]`                                                                   | The callback sees `[10, 20]` instead of `[20, 30]` before reentrant `Clear`. Compare the bounded ring model and the focused callback scenario, not just `Count` after return.                                                                                                               |
| `projection` | [nbgv-python](../../../public/lib/nbgv-python/docs/design/version-3.md#a-projection-checks) on standalone SemVer2 strings                                                  | `1.2.3-1` becomes a post-release instead of being rejected. The opt-in pytest oracle compares Python observations with the default-profile model in TLC, not every producer, plugin or channel.                                                                                             |
| `notifier`   | [Notifier upgrade from 1.0.0](../../../public/app/coding-agent-notifier/README.md#migrating-from-local), interrupted cleanup, retry and full uninstall                     | An old Local command points to a worker without `hook`, a new edit is lost or upgrade discards the Copilot queue. Only full uninstall should clear that queue.                                                                                                                              |

## Review impact independently

`impact <base>` resolves a **local** revision and reports its commit
and the current working-tree delta as JSON. Supply a current `main` baseline;
the tool neither fetches nor establishes trust. For each Git change, including
non-ignored untracked files and both ends of a move, it reports one of:

- `review`: a mapped record, model, observation or control that could change
  what is promised or checked;
- `implementation`: a mapped code path;
- `unmapped`: no pilot mapping. Inspect it; absence of a match is not evidence
  of no impact.

The three groups partition the change events from `git diff --no-renames`
and `git ls-files --others --exclude-standard`. A successful `verify` cannot
remove an event from `review`.

These are file hints, not semantic judgments. Inspect the actual diff against
the reported commit, including embedded contracts in code and changes to the
harness itself. Inspect untracked files separately. Use a trusted build of the
harness for review when available, not just the candidate's routing.

For example, **proposing** to allow notification before overwrite would relax
the callback contract. Show that change separately from an `Add` edit and
from removing the callback-time assertion. Even if the remaining checks pass,
the old FIFO would now be observable. This example grants no such relaxation.

## Run a local witness

`verify` requires the listed inputs and runs only the selected commands in a
trusted checkout, stopping at the first failure. Recovery substitutes a fresh
disposable directory for `{traces}` on Linux and checks the reported passing
cases against the [adopted preset](../workflow-delivery/Repository/verification-presets/dotnet/lite-agensh-verification-v1.json).
For retained traces use the project's [reproduction commands](../lite-agensh/docs/verification.md#reproduce).
The projection test is selected explicitly so ordinary pytest does not require
Java. No command dispatches a workflow or uses a live agent.

`notifier` checks the [installation model](../../../public/app/coding-agent-notifier/docs/models/README.md#installation-and-local-retirement)
and replays one scenario from a fresh TRX directory. The adapter reads only
the selected passing test, not arbitrary test output or a saved report.
Missing observations stop replay as incomplete; a complete but conflicting
snapshot must fail in TLC. Run the project's other scenarios and deliberate
counterexamples separately. This does not start an editor or send a message.

Exit `0` means the requested lookup or comparison completed, or the selected
local checks succeeded. Invalid usage or an unknown selector returns `2`.
Missing inputs, unavailable tools and failed checks return `1`; do not treat
them as passing evidence. [HK](../../../../docs/engineering/hk-execution.md)
owns source conformance and [Workflow Delivery](../workflow-delivery/README.md)
owns CI qualification.
