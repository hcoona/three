# Lifecycle declaration

## STOP-001

Refines [STOP-001](../03-requirements/deployment.md#stop-001) via [Stop](../../src/agent-completion/.apm/hooks/feedback.json): deploy the start and stop commands with their native event names and timeouts.
Predicate: for a fixed lock and toolchain compare the complete event configuration in a fresh installation; invocation order and continuation are separate [host checks](../../../../repo/docs/06-acceptance/engineering-platform.md#platform-011).

Inspect [all configured targets](../../../../repo/tests/test_apm.py).
An omitted event, a second copy, different timeout or command, or a
lost pre-write check must fail. Exercise the commands as a consumer;
follow the [review procedure](../../../../repo/verification/README.md#agent-completion).
