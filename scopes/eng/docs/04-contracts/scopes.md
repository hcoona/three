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

No registration can claim the repository asset root `repo`, its suite
`repo/tests/` or a descendant of that suite (compare segments ignoring
case). The projection
also observes that directory, requiring a usable suite or confirmed
absence, and rejects owners under the former root-level `tests/`.
A plain catalog pass is not evidence that a view was available.

| Field | Meaning |
| --- | --- |
| `owner` | The [typed identity](command-results.md#context) used by context. Repository assets also resolve locally to `{"kind":"repository","root":"."}` for repository obligations. |
| `assetRoot` | Physical base for the owner's assets. The repository uses `repo`; all other scopes use `owner.root`. |
| `tests` | The existing direct suite, relative to the checkout. Omit when absent. It is not inherited. |
| `eligibleTests` | Existing suite roots on the registered ancestor chain including self, nearest first, then the repository suite if present. Always an array. |

Compare full path segments and preserve actual spelling. Use `owner.root`
to join a declaration in the **same** checkout. The guarantee stays with
its declaring owner even when a shared suite supplies its check. Do not
reinterpret component IDs, participation, delivery kinds or directory
names as membership. The order of scope rows has no semantic meaning.

For a catalog-only example, with an ordinary container `Area`, a group `Area/Store`
and its member at `Area/Store/App`, all with test directories, the
member's eligible roots are `Area/Store/App/tests`, `Area/Store/tests`
and `repo/tests` if the repository has that directory. `Area/tests` is not a
scope's suite. This example deliberately fails the separate [layout check](layout.md).
No root in this list implies that a runner discovered,
compiled or ran a particular file. Do not cache the view across requests.

## Navigation

[ENG-006](../03-requirements/scopes.md#eng-006) adds fields to each row,
not to the `owner` identity or to the responses of the default commands.

| Field | Meaning |
| --- | --- |
| `parentRoot` | Root of the nearest enclosing scope. Omitted only for the repository. Use `.` for a top-level scope's parent. |
| `directGroup` | Group Path of a member component. Omit for standalone components and all other kinds. |
| `projects` | Always an array. Each entry has the same owner-relative `path` and Boolean `primary` as a [project lookup](command-results.md#context). Only direct registrations, including the primary. Empty for the repository. |
| `contracts` | Only for components: the declared map of delivery kind to audience, including `{}` when none are declared. Do not default missing values. |

Index by `owner.root` in this result. To list children filter by
`parentRoot`; to list direct members filter by `directGroup`. Resolve
`owner.participants` by component ID, never by root. Project order is
not significant. A nested member can have a component parent and a
different direct group. No physical container or helper adds a row.
A row locates a scope, not every file at or below that path.
