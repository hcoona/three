# Verified scopes

Basis: [Single engineering authority](../../../../repo/docs/02-architecture/adr/0014-engineering-authority.md#decision) and [test ownership](../../../../repo/docs/02-architecture/adr/0005-keep-tests-with-their-owner.md#decision).

## ENG-005

A consumer of [catalog verification](first-version.md#eng-002) needs
to know which suites can supply evidence for each scope without
reimplementing membership, path or identity rules. On explicit request
provide the [verified scope view](../04-contracts/scopes.md) from that
same inspection, once and only on successful verification. A partial
inventory cannot yield an apparently complete list. Keep the original
lookup and verification responses unchanged without the option.

A registered owner can use its existing direct suite or one belonging
to an enclosing registered scope. The repository's own direct suite is
available to all. No intermediate directory, sibling, participant or
dependency creates a shared suite. Returning the repository's explicit
row does not make it a fallback owner for arbitrary files. An eligible
suite is neither a selected test nor a passing result.

## ENG-006

A caller of the verified view must be able to navigate the
[scope tree](../../../../repo/docs/02-architecture/engineering-scopes.md#common-operations)
in both directions without inferring membership, projects or commitments
from physical paths. There is one repository root. Every other verified
scope has one immediate parent. A component can have a different
[direct group](../../../../repo/docs/03-requirements/groups.md#group-001).
Participant references never introduce parents or members.

List each registered project once with its own scope, local Project Path
and primary role. Preserve each component's [declared uses and audiences](../../../../repo/docs/03-requirements/groups.md#support-commitments),
including the absence of a declaration. A scope must not acquire any of
these from a child or a participant. Keep the publication and failure
boundary of [ENG-005](#eng-005). This is a navigation contract for one
stable checkout, not a decision about changing its layout.
