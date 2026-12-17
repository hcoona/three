# Distribution checks

The [manifest](../../library/pyproject.toml) provides two independent
entry points. Run `mise exec -- uv run --locked pytest nbgv-python/tests`.
Use the [actual artifacts](../../tests/test_distribution.py); do not
substitute the editable installation or the sample for either distribution.

## NBGV-001

Build a wheel directly and another from the source archive outside Git.
Each must retain the type marker and load as a Hatch plugin in a fresh
consumer without a workspace import. For a public beta at height one
expect `1.2.3b1`. Removing the plugin registration must fail even if
the [source tests](../../tests/test_hatch_plugin.py) still pass.

## NBGV-002

Before installing Hatchling into either consumer, run the installed
`nbgv-python get-version --format json` against the same fixture. Require
success and SemVer2 `1.2.3-beta.1`. A typo in the console entry point
must fail even if [calling main directly](../../tests/test_cli.py) works.
This is not approval to publish a version.
