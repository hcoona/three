# PhiFailureDetector acceptance

## PHI-001

Refines [PHI-001](../03-requirements/package.md#phi-001) via [Evaluate](../../src/PhiAccrualFailureDetector.cs): AcquireSnapshot must return a coherent sample between invocation and return, even if a writer advances the clock.

TLA+: [Capture](../../specs/PhiSnapshotHistory.tla) → [LegalSnapshot](../../verification/PhiSnapshotHistory.cfg)

Use the packaged detector. A snapshot must reflect a single legal observation, not a mixture of state and clock values from different operations.

From the repository root with [mise](https://mise.jdx.dev/) configured:

```sh
mise exec -- uv run --locked pytest scopes/PhiFailureDetector/tests
mise exec -- uv run --locked -m repo.scripts test-dotnet
```

[Acceptance tests](../../tests/test_contract.py) check the package, Z3 arithmetic
and the finite TLC configurations. The [snapshot model](../../specs/PhiSnapshotHistory.tla)
checks that each returned snapshot matches a legal state between invocation
and return. It models monitoring, elapsed time and sample count for one
reader. Both negative configurations (split state/clock capture and
retained samples across reset) must violate `LegalSnapshot`.
Compare the model with the
[implementation scenarios](../../tests/PhiFailureDetector.UnitTest/PhiAccrualFailureDetectorScenarioTests.cs);
a passing model alone does not validate the runtime.

The [arithmetic obligations](../../specs/arithmetic.py) and
[lifecycle model](../../specs/PhiAccrualFailureDetector.tla) are separate checks.
