# Hook acceptance

## HOOK-001

[Install the frozen workspace](../../../tests/test_apm.py) and inspect
each target's pre-tool event, matchers and command. Dropping a target or
routing to another command must fail. The [decision tests](../../../tests/test_protect_inputs.py)
exercise the command, not a running agent. Verify the actual host separately
using [INPUT-001](../../../docs/06-acceptance/original-inputs.md#input-001).
