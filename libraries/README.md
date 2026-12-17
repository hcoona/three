# .NET libraries

Each component owns its project in `src/`, an adjacent `tests/` directory,
and the version, README, changelog and any models for that library. See
[registration](../docs/02-architecture/repository-layout.md#registration).
The shared [build](Directory.Build.props), [package inputs](Directory.Packages.props)
and [package metadata](Directory.Build.targets) apply to this subtree only.

The migration baseline is [Three at f6c0c76b](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e).
For each library, compare its former `src/public/lib/<name>` and
`tests/public/lib/<test-project>` with this tree. Keep public package IDs,
consumer dependency floors, supported frameworks and compatibility baselines.
Original release declarations and publishing remain on the old line. Git
heights start over on an orphan branch: these are local verification builds,
not replacement releases.

From the root, run `mise exec -- uv run --locked -m scripts test-dotnet`
for the [native suites](../tests/README.md#native-net-suites). Run
`mise exec -- uv run --locked pytest libraries/CircularList/tests`
for one library's package and formal checks. The
[package check](../tests/library.py) builds all declared targets, checks
the assembly set and compares the shipped documentation and licenses.
The native test build alone might only build the referenced target.
