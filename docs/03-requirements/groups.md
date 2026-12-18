# Groups

Basis: [Group requirements](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_04_directory-structure-project-group.md#2026-12-14-wave-1) and the membership decisions below.

A group gives related components a scope in which to state and
verify shared behavior. A reviewer should be able to identify whose
promise is under test even if the implementation moves between components.

The [acceptance scenarios](../06-acceptance/groups.md) describe
observable outcomes. The [verification guide](../../verification/README.md)
distinguishes model coverage, tool experiments and remaining checks.

## Intent and constraints

[Directory structure, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_04_directory-structure-project-group.md#2026-12-14-wave-1),
paragraphs 2–4, describes groups spanning delivery categories, overlapping
test coverage and shared specifications. [Wave 2](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_04_directory-structure-project-group.md#2026-12-14-wave-2)
asks whether metadata can change independently of paths.

Agent summary of maintainer decisions, 2026-12-15 and 2026-12-16.
The maintainer proposed a flat tree with at most one direct group per
component and accepted the agent's [owner-local tests](../02-architecture/adr/0005-keep-tests-with-their-owner.md)
and [catalog design](../02-architecture/adr/0009-distinguish-groups-components-and-projects.md). These
include registration of helpers and test projects, independent test
selection, reserved test trees and consistent membership for nested
components.

## GROUP-001

A component may stand alone or have one direct group. A reviewer can find
the group from the component and its members from the group, even across
different uses and audiences. Competing direct memberships need
resolution. A dependency, shared test or joint release confers no membership.

Changing membership alone preserves [Component IDs](../01-governance/component-classification.md#component-identity)
and leaves [release and publishing](../01-governance/component-classification.md#releases-and-publishing)
decisions independent. Check the [membership scenarios](../06-acceptance/groups.md#group-001)
in both directions.

## GROUP-002

A group can own a shared requirement, its acceptance criteria and a
combined TLA+ specification. A reader can follow the requirement to the
participating components, the property being checked and its evidence.
Each participant can refer back to the same requirement. The group
needs no executable or package of its own.

The participants in a particular interaction may be direct members,
components elsewhere in the repository or external dependencies.
Participation does not grant membership. A group may own only a joint
contract, with no direct members or native projects. Review the
[shared guarantee](../06-acceptance/groups.md#group-002) by tracing one
scenario across the participants.

**Agent summary of the 2026-12-18 layout discussion.** The maintainer
agreed to allow contract-only groups without requiring participants to
be direct members. This does not change the single direct group limit
or decide the physical layout.

## GROUP-003

For each test suite, distinguish who owns the requirement under test
from which components the suite exercises. One owner can have several
test projects. Each can exercise several components, and
several tests can exercise the same component.

A group can own a suite for a shared requirement. A component's own
integration test can still involve other components. Compare
[tests with identical participants](../06-acceptance/groups.md#group-003)
to check that ownership follows the guarantee.

## GROUP-004

Given a stable checkout, a reviewer can find the owner of a requirement,
model, verification input or test at any supported depth. Asking for a
scope's own artifacts excludes those of its children. An invalid child
declaration must never cause its tests to be attributed to an ancestor.
The test root returned for an owner must resolve back to that owner.
No component or group may start at or below another owner's direct
`tests/` directory. Test projects and helpers can still belong
to that owner through [their registrations](#discovery).

A nested component keeps its own identity and support commitments. It shares its
parent's direct group, if any. Changing a support commitment leaves
ownership and paths intact. A build or package must not pick up tests
or child implementations solely because of nesting.
Check [nested ownership and isolation](../06-acceptance/groups.md#group-004)
by varying one boundary at a time.

## GROUP-005

### Discovery

Each authored project has exactly one registration and one owner.
Each component has one primary project that supplies its [Component ID](../01-governance/component-classification.md#component-identity).
It can own any number of additional projects. A group can own projects
for its [local suites](#group-003) without a primary project.

Registering a helper or test preserves group membership and Component
IDs. Changing which tests run requires no catalog edit when
the paths, owner and primary project stay the same. A helper gaining an
independent contract changes ownership even if its files stay in place.

Check projects against [registrations](../02-architecture/repository-layout.md#registration)
in both directions, including nested projects. Missing or competing
registrations, a missing file, ownership inconsistent with the local
scope, competing roots and duplicate Component IDs prevent verification.
Neither a parent registration nor a reference from another build
registers a helper or test.

Configuration alone, fixture templates and verified deployments add
no projects. A project can also configure a workspace. Review ambiguous
uses and changes to independent contracts with the maintainer. See the
[CLI discovery cases](../../eng/docs/06-acceptance/first-version.md#discovery).

### Support commitments

Identify the audience separately for each supported use. Changing one
commitment leaves the component's identity, membership, paths and other
commitments intact. A check requiring an undeclared audience must expose
the gap. A missing value grants no private or public classification.
Component selection alone cannot identify individual build inputs.

### Comparing revisions

Compare two complete, valid inventories of components by
Component ID. A change to helper or test registrations can require review
even when the IDs stay the same. Changing only the path, group or audience
must not report a removal. Surface IDs that disappear, including those
of children whose files remain under a parent. Report an inconclusive
comparison if either inventory cannot be established. A single checkout
cannot prove that a registration was removed.

Check the [acceptance cases](../06-acceptance/groups.md#group-005).
The [catalog model](../../verification/README.md#catalog-review)
covers commitments and comparisons after discovery.

## Decisions still open

- Is a hierarchy of groups needed? If so, an ancestor would be reachable
  through the direct group. The current scenarios need only one level.
- If one test project contains suites for different owners, what determines
  its placement? Each project still needs one owner.
