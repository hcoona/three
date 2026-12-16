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
dotnet run --project "$app" -- verify options
```

`context` and `verify` accept a journey name, `LA-REQ-011` or an exact
repository-relative input path (Git spelling). `context` returns JSON with the
question, shared guidance, owning records, model, implementation, observations,
local commands and limits. A path is a starting point, not a statement that
the whole file is covered.

`verify <path>` runs only the default `journey`. When several journeys list
that input, `context <path>` and the single `impact` entry also list the
other IDs in `additionalJourneys`. For the [Options source](../../../public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/OptionsDedupChangeExtensions.cs),
the default is `options` (model only). Use `context options-serial` to inspect
the [subscriber comparison](#compare-serial-callbacks-with-the-library) and
`verify options-serial` to run it.

| Journey      | What to look for                                                                                                                                                           | What would be wrong                                                                                                                                                                                                                                                                         |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `recovery`   | [LiteAgensh recovery](../lite-agensh/docs/requirements.md#la-req-011-two-phase-cross-store-cas-and-emergent-peer-integration) after death on either side of the Git commit | Recovery writes the target again or settles against the wrong ancestry. The [Linux replay](../lite-agensh/docs/verification.md#workspace-trace-replay) must reject `replayed_update` but classify `missing_guard` as incomplete. One fast-forward proposal does not cover divergent merges. |
| `overflow`   | [CircularList](../../../public/lib/CircularList/README.md#main-api) after adding 30 to a full `[10, 20]`                                                                   | The callback sees `[10, 20]` instead of `[20, 30]` before reentrant `Clear`. Compare the bounded ring model and the focused callback scenario, not just `Count` after return.                                                                                                               |
| `projection` | [nbgv-python](../../../public/lib/nbgv-python/docs/design/version-3.md#a-projection-checks) on standalone SemVer2 strings                                                  | `1.2.3-1` becomes a post-release instead of being rejected. The opt-in pytest oracle compares Python observations with the default-profile model in TLC, not every producer, plugin or channel.                                                                                             |
| `notifier`   | [Notifier upgrade from 1.0.0](../../../public/app/coding-agent-notifier/README.md#migrating-from-local), interrupted cleanup, retry and full uninstall                     | An old Local command points to a worker without `hook`, a new edit is lost or upgrade discards the Copilot queue. Only full uninstall should clear that queue.                                                                                                                              |
| `options`    | [Options changes](../../../public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/README.md#3-subscribe-with-onchangededup) before selecting a replacement           | Counting callbacks hides both a missed change offset by a duplicate and a reversal of the same two calls.                                                                                                                                                                                   |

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
harness itself. Inspect untracked files separately.

### Compare behavior and checks (optional)

Before reading the candidate's results, use `context` from a clean checkout
of the pinned `main` commit. From the owning contract, identify a forbidden
outcome and **when** it would be visible. Use that build for `impact <sha>`
in the candidate checkout. The SHA pins the Git comparison, not the mappings:
those come from the running build. `verify` runs against files in the current
checkout.

If only a [mapping](Journeys.cs) changes, `impact` lists the edited control,
not the unchanged input. Compare `context <journey>` from the pin and a
trusted candidate. For a removed input, compare `context <path>` too and
check whether the journey still uses that file.

For example, [SerialOracle](../../../public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models/SerialOracle.tla)
extends [NotificationHistory](../../../public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models/NotificationHistory.tla).
Omitting `NotificationHistory.tla` from `options-serial` removes the
`additionalJourneys` link for that path, but TLC still reads both modules.
Now exclude `Sample("Secondary", "A", 2)` from `Samples`. The default check
still sees all [six policy histories](#compare-candidate-notification-histories).
`verify options-serial` reports incomplete evidence: seven choices per send
give only 800 of the [1,170 expected histories](../../../public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models/README.md#compare-a-subscriber-with-the-model).

For trusted changes, run `verify` in a disposable copy of the pin first.
Apply only the implementation change and run again. Then apply the proposed
check changes and repeat. Hold the scenario inputs and implementation fixed
across the two runs (for example, compare product DLL hashes). Inspect the
first rejection and its cause, not just the exit code.

1. **What did the implementation do?** [Notifier](../../../public/app/coding-agent-notifier/docs/functional-requirements.md#fr-002-user-level-artifact-and-delivery-configuration-installation)
   must not replace the worker while a Local hook still needs it. Suppose
   the scenario stops checking worker identity at the Server write and
   after failure. [Replay](../../../public/app/coding-agent-notifier/docs/models/README.md#replaying-the-upgrade)
   still catches a replacement that persists. Restoring the worker before
   returning failure can match all four snapshots but still violate the
   accepted assertion **at the write**.
2. **What can the checks still detect?** Run both sets on the same known
   bad implementation, even for a checks-only change. For `overflow`, roll
   back `[20, 30]` to `[10, 20]` when the subscriber throws. Checking only
   the count misses what the FIFO assertion catches. Both pass on the
   unchanged library; the [ring model](../../../public/lib/CircularList/docs/validation.md)
   excludes subscriber exceptions.

Report missing or incompatible observations as a gap, not a pass or a
counterexample. Matching results on selected cases do not prove equivalence.
**Allowing** notification before overwrite would change the contract, not
just a check. Show such proposals separately for [owner disposition](../../../../docs/engineering/engineering-principles.md#default-workflow-for-behavior-changes).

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

To inspect an assertion or trace after `verify` deletes its temporary files,
rerun the `dotnet build` command from `context notifier` with `{traces}` set
to a fresh directory and `TG_BOT_TOKEN` and `TG_CHAT_ID` unset. Treat that
TRX as a new observation, not the original run.

### Compare candidate notification histories

`verify options` checks a [model](../../../public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models/NotificationHistory.tla),
not the library. Read each row as subscription, inputs, policy, callback
entry indices, exact membership and increasing order. One active subscription
starts at `A1` (value A on object 1). Only inputs for another name carry
a prefix, such as `default:B2` for a Secondary subscriber. For up to three
admissions, each change of value for that name should account for one pending
or entered callback. Entry order is a separate proposed property.

- Default `A2, B2, A1`: comparing observed values calls for `2, 3`. Identity
  gives `1, 3` instead. Allowing overlapping entries admits both `2, 3` and
  `3, 2` without changing membership.
- Default `B2`, then Secondary `B2, B1`: Secondary should see `2` alone.
  Sharing comparison state across names loses that call.

The check compares the listed inputs before and after TLC and requires exactly
these six histories with no pending calls, independent of row order. It never
reads a previous run. Re-run it after edits. A missing observation is incomplete,
not a counterexample. A different result needs investigation even if TLC
succeeded. Matching the controls exposes the alternatives; it does not choose
a definition of value, approve a contract or prove eventual delivery, file-write
ordering or behavior during subscription changes.

### Compare serial callbacks with the library

`verify options-serial` runs the [serial comparison](../../../public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models/README.md)
in a trusted checkout. It generates fresh expectations with TLC, then rebuilds
and runs a [subscriber](verification/options/Program.cs) against the local
library. It checks each history with one listener and again with
[two on the same name](../../../public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models/README.md#two-subscribers-to-the-same-name).
It compares each listener's entries without prescribing who goes first.
The legacy formatter opt-in applies to the disposable subscriber process
using only the two-field example, not the harness itself.

Use `options-serial` or the exact path of `SerialOracle.tla`, `SerialOracle.cfg`
or the model README. Shared inputs such as the library source still select
the model-only `options` check. Its `Current` receipt says nothing about
the subscriber; `options-serial` does not use `--state`.

## Check for missing evidence before a decision

For `options` and `notifier`, opt in with one new, trusted directory outside
the checkout per task. Use the same build and directory for every check in
that task. `advise` reads the last result; it never runs the checks. For
example, run these commands from the repository root with synthetic input:

```sh
app=src/private/app/engineering-harness
dotnet build "$app" -c Release
harness=$app/bin/Release/net11.0/EngineeringHarness.dll
state=$(mktemp -d)
dotnet "$harness" advise options --state "$state"
printf '%s\n' '{"sessionId":"synthetic","timestamp":0,"cwd":".","prompt":"continue"}' |
  dotnet "$harness" copilot-prompt options --state "$state"
dotnet "$harness" verify options --state "$state"
dotnet "$harness" advise options --state "$state"
```

- **Incomplete:** no complete result, including a failed tool, missing
  observation, interrupted retry or unreadable receipt.
- **Stale:** the build or inputs differ from those checked. Recheck them.
- **Contrary:** investigate an unexpected Options history or a TLC deadlock,
  safety or liveness violation. A tool failure alone is not a counterexample.
- **Current:** the selected check matched. Show the actual distinguishing
  result and its limits. This does not establish sufficient evidence or
  approve a solution.

`verify --state` clears that journey's previous receipt **before** checking.
It records only a match or conflict and a SHA-256 fingerprint of the harness
module identity, journey, listed input bytes and `eng/scripts/tla.py`. A change
between the start and end snapshots invalidates the run. This assumes one
writer, stable files during reads and trusted disposable state, not an audit
log. It cannot detect edits reverted between snapshots, unlisted dependencies
or tampering. Plain `verify` neither reads nor updates receipts. Discard the
task directory after use.

### Copilot CLI prompt adapter (synthetic pilot)

The adapter targets the camelCase `userPromptSubmitted` event described in
`copilot help hooks` (1.0.126). This example is **not installed**. The two
placeholders stand for the paths in `harness` and `state` above.

```json
{
    "version": 1,
    "hooks": {
        "userPromptSubmitted": [
            {
                "type": "command",
                "command": "dotnet \"<harness>\" copilot-prompt options --state \"<state>\""
            }
        ]
    }
}
```

Use a leading `[decision]` or `[implement]` to signal a transition. A bare
`continue` (case insensitive) or `\u7ee7\u7eed` in JSON also signals a resume.
Other prompts, malformed events and signals with current evidence return `{}`.
For a signal with non-current evidence, only `additionalContext` is returned;
the prompt, session ID and event paths are neither stored nor echoed. There
is no permission decision. Questions about intent or authority can proceed.

The same resume could precede an API choice or just formatting. The latter
gets a spurious reminder; an unmarked request to choose a comparer gets none.
The adapter cannot see an unannounced transition inside a turn. Synthetic
stdin/stdout checks do not establish live hook delivery or agent compliance.

The [advisory model](docs/models/Advisory.tla) compares receipts with up to
two attempts across both journeys and two input snapshots. It checks the
signals, not natural-language intent.

```sh
model=src/private/app/engineering-harness/docs/models/Advisory
python eng/scripts/tla.py tlc --timeout-seconds 90 -workers 1 -fp 0 -config "$model.cfg" "$model.tla"
```

In disposable copies of the [configuration](docs/models/Advisory.cfg), set
`Fault` to `keepPrevious`, `ignoreEdit` or `everyPrompt` instead of `none`.
Each should violate `Check`.

### What can you tell at the point of action?

If you opted into `--state`, run `advise` with the same task directory
**immediately before** asking the owner to choose a solution or starting to
implement it. Compare the question and limits it prints with the actual
choice. Show the distinguishing result, not just `Current`. A later match
cannot establish what was available at an unannounced action. Clarifying
intent or asking for permission need not wait.

The [handoff model](docs/models/Handoff.tla) compares two possible actions
on the same trace of checks and input changes. `Sufficient` asks whether
identical observations always agree on the need to flag a gap or conflict.
With `View = "atUse"`, a read at the action works **given** a known purpose
and a relevant check. Neither is inferred from the receipt. The model uses
one journey at a time, up to two attempts with stable inputs and one snapshot
change. Action positions are hypothetical, not observed agent events.

```sh
model=src/private/app/engineering-harness/docs/models/Handoff
python eng/scripts/tla.py tlc --timeout-seconds 90 -workers 1 -fp 0 -config "$model.cfg" "$model.tla"
```

Change only `View` in disposable copies of the [configuration](docs/models/Handoff.cfg).
Each alternative should violate `Sufficient`:

- `late`: asking before or after the first match leaves the same final receipt.
- `early`: declare implementation with a match, change an input, then recheck.
  Starting before the change or while stale looks identical at both ends.
- `question`: a clarification and a solution choice can follow the same prompt.
  A reminder for both is noise for one; silence misses the other.
- `write`: formatting and moving worker replacement ahead of cleanup can touch
  the same Notifier installer path. `impact` reports the path, not the intent.
- `scope`: even with the right action label, a current Options result can
  distinguish callback entry orders but says nothing about file-write order.

## Exit status

Exit `0` means the requested lookup, comparison or advisory completed, or the
selected local checks succeeded. An advisory exits `0` even when it warns.
Invalid usage or an unknown selector returns `2`.
Missing inputs, unavailable tools and failed checks return `1`; do not treat
them as passing evidence. [HK](../../../../docs/engineering/hk-execution.md)
owns source conformance and [Workflow Delivery](../workflow-delivery/README.md)
owns CI qualification.
