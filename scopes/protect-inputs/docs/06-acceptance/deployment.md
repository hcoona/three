# Hook acceptance

## HOOK-001

Refines [HOOK-001](../03-requirements/deployment.md#hook-001) via [PreToolUse](../../src/protect-inputs/.apm/hooks/originals.json): the authored pre-tool command must be present in each configured deployment.

Predicate: Compare installed event declarations with the required command and matchers; this tests configuration, not host invocation.

[Install the frozen workspace](../../../../repo/tests/test_apm.py) and inspect
each target's pre-tool event, matchers and command. Dropping a target or
routing to another command must fail. The [decision tests](../../../../repo/tests/test_protect_inputs.py)
exercise the command, not a running agent. Verify the actual host separately
using [INPUT-001](../../../../repo/docs/06-acceptance/original-inputs.md#input-001).
