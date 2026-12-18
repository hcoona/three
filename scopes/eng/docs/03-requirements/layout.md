# Placement and repository context

Basis: [Physical placement](../../../../repo/docs/03-requirements/layout.md#layout-001) and [scope navigation](scopes.md#eng-006).

## ENG-007

An agent can locate repository engineering assets through the same
local lookup used for registered scopes. Keep the identity of the
repository independent of storage. Neither a child slot nor a directory
outside known areas creates an owner. Do not register an arbitrary
project, reinterpret a configuration or follow a link to assign a file.

A reviewer can request placement verification over the catalog and
the candidate path inventory, including explicit project registrations
that Git does not list. Check both directions. Even a synchronized
move and registration edit can violate the child-slot rule. Only a
complete successful check can publish a verified view. A catalog check
alone is not a layout check. Preserve local lookup without a Git scan.
