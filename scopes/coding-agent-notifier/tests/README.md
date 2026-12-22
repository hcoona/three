# Checking Coding Agent Notifier

Use the [repository setup](../../../README.md#local-checks) in a full
standalone Git clone. Use Linux x64, the locked SDK and tools, a NativeAOT
compiler and prerequisites, Node.js, Java and TLC. Run as an ordinary
user with a disposable profile and no account credentials or agent session.
In particular leave `TG_BOT_TOKEN` and `TG_CHAT_ID` unset. The nonparallel
[profile fixture](Hcoona.CodingAgentNotifier.Tests/NotifierProfile.cs) refuses ambient Telegram
overrides and redirects the Linux home during installation and worker tests.
Run from the repository root:

```sh
mise exec -- uv run --locked pytest -q scopes/coding-agent-notifier/tests
mise exec -- uv run --locked -m repo.scripts test-dotnet
```

The [test project](Hcoona.CodingAgentNotifier.Tests/Hcoona.CodingAgentNotifier.Tests.csproj)
uses xUnit v3 through VSTest. When changing runners, compare all case
names, including theory arguments. Check `nativeLocations` in the
[full CI report](../../../repo/docs/05-design/ci.md#work-within-one-attempt)
for the file and method of each [indexed C# witness](../docs/README.md#acceptance-index).
`test-dotnet` alone does not check these bindings.

The [package test](test_notifier_delivery.py) unpacks an unsigned local
tar outside the checkout. It installs into a private home with a
[read-only process substitute](fixtures/gopass.in), loads the installed
extension with a [session substitute](fixtures/sdk.mjs.in) and captures
its launch. The real installed worker receives the validated arguments
without a credential source. Check failure, cancellation and uninstall.
No real credential store, editor, Copilot session or Telegram endpoint
is involved. The native suite also consumes generated events through
a recording transport. See the [acceptance index](../docs/README.md).

## Traces

The [finite searches](test_notifier_models.py) and [focused replays](test_notifier_replay.py)
run in the shared pytest project. No separate harness installation is
needed. The latter build in private storage and run one exact installation
case and both worker ages, separately from the full native suite. Inspect
the [bounds and controls](../verification/README.md) before interpreting
the result. Keep raw TRX files private.

For diagnosis only, set `NOTIFIER_TRX` to one trusted private xUnit
report containing the named cases. Run only the relevant replay if the
report covers a single method:

```sh
mise exec -- uv run --locked pytest -q scopes/coding-agent-notifier/tests/notifier_traces.py::test_recorded_upgrade
mise exec -- uv run --locked pytest -q scopes/coding-agent-notifier/tests/notifier_traces.py::test_recorded_workers
```

Leave `NOTIFIER_AGE_ONLY` unset except to examine a historical age-only
worker report (`1` selects that policy). The old overlapping sends must
still violate safety. Pytest reports failures rather than reproducing the
retired adapter's numeric CLI status. A reader error is incomplete evidence,
not a behavioral counterexample. Never substitute a historical report for
a current run. Live qualification remains [manual](../docs/06-acceptance/distribution.md#package-002).
