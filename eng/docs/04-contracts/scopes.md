# Verified scope view

`eng verify catalog --include-scopes` opts into [ENG-005](../03-requirements/scopes.md#eng-005).
Use the [same process contract](command-results.md#process-boundary) and
the same checkout as the request. Plain `verify catalog` still returns
only diagnostics and status. A local `context` query never requests
verification. Neither path implicitly selects an executable.

On success return `scopes` with one row per registered scope and one
explicit repository row. Require a complete JSON document **and** exit
zero. On a failed or incomplete check, retain diagnostics but omit
`scopes`, never publish an empty or partial inventory instead. An
unrecognized option is a usage error, not a reason to try an older tool.

The projection adds one boundary check: the repository's direct `tests/`
must be observable or confirmed absent, and no registration can claim
that location or a descendant (compare segments ignoring case). Plain
verification does not check that extra boundary. A default pass is not
evidence that a view was available.

| Field | Meaning |
| --- | --- |
| `owner` | The [typed identity](command-results.md#context) used by context. Only this view adds `{"kind":"repository","root":"."}` for repository obligations. |
| `tests` | The existing direct suite, relative to the checkout. Omit when absent. It is not inherited. |
| `eligibleTests` | Existing suite roots on the registered ancestor chain including self, nearest first, then the repository suite if present. Always an array. |

Compare full path segments and preserve actual spelling. Use `owner.root`
to join a declaration in the **same** checkout. The guarantee stays with
its declaring owner even when a shared suite supplies its check. Do not
reinterpret component IDs, participation, delivery kinds or directory
names as membership. The order of scope rows has no semantic meaning.

For example, with an ordinary container `Area`, a group `Area/Store`
and its member at `Area/Store/App`, all with test directories, the
member's eligible roots are `Area/Store/App/tests`, `Area/Store/tests`
and `tests` if the repository has that directory. `Area/tests` is not a
scope's suite. No root in this list implies that a runner discovered,
compiled or ran a particular file. Do not cache the view across requests.
