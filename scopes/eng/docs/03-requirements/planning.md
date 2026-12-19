# Planning a change

Basis: [Planning and execution](../../../../repo/docs/02-architecture/engineering-platform.md#cutover), [comparing revisions](../../../../repo/docs/03-requirements/groups.md#comparing-revisions) and [full coverage](../../../../repo/docs/03-requirements/ci.md#ci-001).

## ENG-009

An agent reviewing a change needs to see both locations of a move,
which scopes and promises to inspect, and why. A file lookup alone
cannot expose the members of a group using shared code, an interaction
with another participant, or a deleted path. Use the verified ownership
and [trace](trace.md#eng-008) of the stable checkout. Distinguish a
changed file, an explicit link, a potential consumer and an inherited
rule. None implies that a particular build actually used that file.

Include nonignored working additions as well as tracked changes from the
requested commit. Require a complete comparison of paths. Do not run old
code implicitly. Claim changes in registration only with two complete
verified inventories; compare components by ID. Missing historical
ownership must be visible, not an inference that everything was added.

Plan the whole automated baseline and retain manual obligations even
when nothing changed. Distinguish a native discovery request from a
known selection or an execution result. Do not infer a narrower plan
from the explanation. Withhold the answer if required inputs fail.
See [contract](../04-contracts/planning.md) and [acceptance](../06-acceptance/planning.md#eng-009).
