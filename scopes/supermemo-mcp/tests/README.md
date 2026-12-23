# SuperMemo development checks

From the root, run
`mise exec -- uv run --locked pytest scopes/supermemo-mcp/tests`.
Use the locked workspace and TLC. The shared environment needs psutil
for controlled inputs, not a server. The [delivery check](test_delivery.py)
prepares the complete locked package dependencies and installs the wheel
in a separate temporary environment. A cold cache can require the public
wheels. No editable checkout import is allowed in that consumer.

[Behavior checks](test_supermemo.py) use synthetic rows, menu handles
and local native-call substitutes. Compare the console output of the
source diagnostic with fresh [TLC observations](../verification/README.md).
Do not inspect the actual process table, mouse, desktop, clipboard or
collections. [Windows qualification](../docs/06-acceptance/diagnostics.md#sm-005)
is separate.
