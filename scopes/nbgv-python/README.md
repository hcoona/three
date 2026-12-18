# nbgv-python

The [library and command](library/README.md) own the
[Hatch sample](samples/nbgv-hatch-demo/README.md) as an additional
project. Their manifests are siblings in the [uv workspace](../../pyproject.toml)
so building the library cannot pull in the sample.
The [original library](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/public/lib/nbgv-python)
and [sample](https://github.com/hcoona/three/tree/f6c0c76bfba5959ada275fc7b359405ee0a29e2e/src/sample/nbgv-hatch-demo)
supply the migration baseline.

- [Architecture](docs/02-architecture/overview.md), [3.0 design](docs/05-design/version-3.md)
  and [upgrade guidance](docs/07-operations/migration-3.md). Links to the old release
  infrastructure describe integration constraints there, not a release
  workflow for this checkout.
- [Bounded properties](tests/test_specifications.py) and the
  [implementation comparison](tests/test_projection_oracle.py). The
  comparison covers selected standalone SemVer2 cases, not every
  consumer or runtime.
- [Installed CLI and plugin](docs/06-acceptance/distribution.md) for both distribution formats.
- [Consumer check](tests/test_sample.py) for a real Git commit and the
  local nbgv tool. The test uses a disposable repository so generating
  the sample version does not touch the caller's source tree.

From the root with [the tools installed](../../README.md#local-checks):

```sh
mise exec -- uv run --locked pytest scopes/nbgv-python/tests
mise exec -- uv build --no-sources --package nbgv-python --out-dir ../nbgv-dist
```

Before regenerating dynamic metadata or building the sample, see the
[Git compatibility note](samples/nbgv-hatch-demo/README.md#quickstart).
Normal locked root checks do not install the sample.
