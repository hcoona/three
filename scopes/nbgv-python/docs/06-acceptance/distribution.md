# Distribution checks

The [manifest](../../library/pyproject.toml) provides two independent
entry points. Run `mise exec -- uv run --locked pytest scopes/nbgv-python/tests`.
Use the [actual artifacts](../../tests/test_distribution.py); do not
substitute the editable installation or the sample for either distribution.

## NBGV-001

Refines [NBGV-001](../03-requirements/distribution.md#nbgv-001) via [NbgvVersionSource](../../library/src/nbgv_python/hatch_plugin.py): the installed Hatch version source selects the public version from the tool's data and preserves release ordering.

TLA+: [Project](../../specs/VersionProjectionV3.tla) → [OrderLaw](../../verification/VersionProjectionV3.cfg)

Build a wheel directly and another from the source archive outside Git.
Each must retain the type marker and load as a Hatch plugin in a fresh
consumer without a workspace import. For a public beta at height one
expect `1.2.3b1`. Removing the plugin registration must fail even if
the [source tests](../../tests/test_hatch_plugin.py) still pass.

## NBGV-002

Refines [NBGV-002](../03-requirements/distribution.md#nbgv-002) via [main](../../library/src/nbgv_python/cli.py): the installed launcher forwards the command from the consumer project, not the wrapper's source checkout.

TLA+: [Outcome](../../specs/CommandExecution.tla) → [MechanismUniformityLaw](../../verification/CommandExecution.cfg)

Before installing Hatchling into either consumer, run the installed
`nbgv-python get-version --format json` against the same fixture. Require
success and SemVer2 `1.2.3-beta.1`. A typo in the console entry point
must fail even if [calling main directly](../../tests/test_cli.py) works.
This is not approval to publish a version.
