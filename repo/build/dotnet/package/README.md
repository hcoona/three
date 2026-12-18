# .NET libraries

Each component owns its project in `src/`, an adjacent `tests/` directory,
and the version, README, changelog and any models for that library. See
[registration](../../../docs/02-architecture/repository-layout.md#registration).
The shared [build](Directory.Build.props), [package inputs](Directory.Packages.props)
and [package metadata](Directory.Build.targets) are **explicit imports**.
Place the forwarding files at each consuming scope (the group for the two
xUnit adapters). No peer automatically gets this profile. Compare effective
compiler inputs and version filters when moving shared sources; successful
compilation alone does not require a glob to have any matches.

The migration baseline is [Three at f6c0c76b](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e).
For each library, compare its former `src/public/lib/<name>` and
`tests/public/lib/<test-project>` with this tree. Keep public package IDs,
consumer dependency floors, supported frameworks and compatibility baselines.
Original release declarations and publishing remain on the old line. Git
heights start over on an orphan branch: these are local verification builds,
not replacement releases.

From the root, run `mise exec -- uv run --locked -m repo.scripts test-dotnet`
for the [native suites](../../../tests/README.md#native-net-suites). Run
`mise exec -- uv run --locked pytest scopes/CircularList/tests`
for one library's package and formal checks. The
[package check](../../../tests/library.py) builds all declared targets, checks
the assembly set, checks shipped README targets against the archive and
compares the shipped documentation and licenses. Each library provides a
`tests/fixtures/Program.cs.in` for an independent .NET 11 consumer.
The shared check resolves the exact local package in a fresh package
directory, compares the installed assembly bytes and runs that consumer.
Run the two xUnit adapters from the [group suite](../../../../scopes/XunitLogging/docs/README.md).
Use the component's `docs/README.md` for other guarantees and limitations.
The native test build alone might only build the referenced target.
