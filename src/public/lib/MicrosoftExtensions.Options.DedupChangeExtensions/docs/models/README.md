# Options callback observations

The [Quick Start](../../README.md#3-subscribe-with-onchangededup) reads the
option inside the callback and, for named options, prints the supplied name.
[NotificationHistory](NotificationHistory.tla) compares which inputs trigger
calls and in what order. Passing the object from registration or the wrong
name can leave both answers unchanged.

[SerialOracle](SerialOracle.tla) projects the `snapshot` candidate onto
**arguments at callback entry**. It generates expectations for a controlled
comparison, not observations of the library or an approved compatibility contract.

## Compare a subscriber with the model

From the repository root, run the [opt-in comparison](../../../../../private/app/engineering-harness/README.md#compare-serial-callbacks-with-the-library)
against the checked-out library:

```sh
dotnet run --project src/private/app/engineering-harness -- verify options-serial
```

The [subscriber](../../../../../private/app/engineering-harness/verification/options/Program.cs)
compares the same rows under both field mappings and both starting values
for the other name. On a difference, inspect the setup, model row and each
subscriber's row. The six policy histories from `verify options` are a separate check.

To generate expectations **without** the library, or keep them for another
subscriber, run the locked TLC directly:

```sh
m=src/public/lib/MicrosoftExtensions.Options.DedupChangeExtensions/docs/models
d=$(mktemp -d)
python eng/scripts/tla.py tlc --timeout-seconds 90 -workers 1 -fp 0 \
  -userFile "$d/expected.txt" -config "$m/SerialOracle.cfg" "$m/SerialOracle.tla"
```

Run the same histories twice with the [example options](../../README.md#1-define-serializable-options).
For `(Endpoint, TimeoutSeconds)`, use `A = ("A", 30)` in both runs.
Use `B = ("B", 30)` in one run and `B = ("A", 60)` in the other.
Comparing only endpoints would miss the second change even on a single `B2`.

1. Start the subscribed name at `A` on object 1. Subscribe once with
   `OnChangeDedup(listener)` for `default` (`Options.DefaultName`) or
   `OnChangeDedup("Secondary", listener)`. Use two objects per history.
   `B2` sets object 2 to `B` and sends it for the subscribed name. A prefix
   selects the other name.
2. Send one notification at a time through a controlled `IOptionsMonitor`.
   Number **all** sends from 1. Wait for return before mutating an object
   or sending again. Expect one call for each change from the last value
   sampled for the subscribed name and none otherwise. Sends for the other
   name leave that sample unchanged, even if they reuse the object.
3. At entry, record the driver's send number, the name for the named
   overload, and both fields of the actual argument. Map the pair back to
   `A` or `B`. Read the arguments directly, not the send or a fresh monitor
   lookup. On a first `B2` for `Secondary`, the controlled monitor already
   returns `B` from `Get("Secondary")` even if the library passes the object
   from registration and the subscriber sees `A`.

| Subscription | Inputs               | Expected entries    |
| ------------ | -------------------- | ------------------- |
| `default`    | `A2, B2, A1`         | `(2, B), (3, A)`    |
| `Secondary`  | `default:B2, B2, B1` | `(2, Secondary, B)` |

Expect one row per `(subscription, inputs)` with no pending calls. Compare
entries in order within each row, not across rows. With two targets and
eight choices per send (name, value, object), zero to three sends give
`2 * (1 + 8 + 64 + 512) = 1170` rows per run. A missing row is incomplete
evidence, not an empty result.

This assumes synchronous, non-overlapping sends and callbacks. It says
nothing about stock monitor instance reuse, later reads of retained objects,
file-write order, eventual delivery or equality for arbitrary option graphs.

### Two subscribers to the same name

Keep the single-subscriber run. Repeat each history on a fresh monitor with
two passive listeners registered for the same name before the first send.
The proposed property is that each sees the same entries as it would alone.
Compare each listener's ordered entries with the **same** model row, not
just with each other: both could miss the same change. TLC still models one
subscription. The caller checks the pair.

For `B2, B1, A1`, both listeners should see `B` at send 1 and `A` at send 3.
Either can run first within each send. Routing both calls for a change to
one listener preserves the total but fails both comparisons. Comparing once
and notifying both can work; updating a shared sample while notifying the
first can suppress the second. This comparison does not cover listeners
that modify the options, throw, reenter or unsubscribe during a send.

## Before the first reload

The model starts **after registration**. To check a replacement, keep a
subscriber built against the baseline with a call such as
`monitor.OnChangeDedup(name: "Secondary", listener: record)`.
The harness rebuilds the caller each time. To keep a binary, use the same
temporary directory and expectations as above in a trusted baseline checkout:

```sh
dotnet build src/private/app/engineering-harness/verification/options/OptionsSubscriber.csproj \
  -c Release --artifacts-path "$d/build" -p:RestoreLockedMode=true \
  -p:EnableUnsafeBinaryFormatterSerialization=true
client="$d/build/bin/OptionsSubscriber/release"
dotnet "$client/OptionsSubscriber.dll" "$d/expected.txt"
```

- Copy the whole client directory and rerun that binary with only the library
  DLL swapped. Replacing the named overload with one that adds an optional
  parameter can cause `MissingMethodException` even when the source still compiles.
- Rebuild the same source against the replacement. Renaming `name` breaks
  `name:` even though the old binary and a positional call still work.

Compare callbacks for each path that runs. A binding or compilation failure
is evidence about that caller, not a history with zero callbacks.
Discard the temporary directory after comparison.

Does registration establish the initial sample in [NotificationHistory](NotificationHistory.tla)?
Have the controlled monitor return `A1` for `Get("Secondary")`. Start the
default (`CurrentValue`) at `A2`, then repeat with `B2`. Keep the sends
and expected rows unchanged.

For a `Secondary` subscriber, a single `A2` should give no call and a single
`B2` should give `(1, Secondary, B)`. Sampling the default by mistake is
invisible when both names start at `A`. When the default starts at `B`,
the same mistake produces a spurious call for `A2` and misses `B2`.
