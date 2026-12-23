# Hook acceptance

## HOOK-001

Refines [HOOK-001](../03-requirements/deployment.md#hook-001) via [PreToolUse](../../src/protect-inputs/.apm/hooks/originals.json): the authored pre-tool command must be present in each configured deployment.

Predicate: Compare the installed pre-tool declarations with each client's command form, matchers and five-second timeout. Installation does not establish host invocation.

[Install the frozen workspace](../../../../repo/tests/test_apm.py) and inspect
each target's pre-tool event. A fresh lock can faithfully reproduce a
wrong declaration. Reject a missing target, a different handler or
command, a changed timeout, or a lost tool such as Copilot's
`str_replace_editor`. The [decision tests](../../../../repo/tests/test_protect_inputs.py)
distinguish its edits from views. Matching a tool does not mean its
arguments are understood; PowerShell remains outside the shell check.
Verify the actual host separately using [INPUT-001](../../../../repo/docs/06-acceptance/original-inputs.md#input-001).
