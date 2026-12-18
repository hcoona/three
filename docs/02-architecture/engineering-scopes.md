# Engineering scopes

A scope is where a promise is made, documented and checked. Start a
change by asking **who would have to explain a violation**. Neither the
project that implements it nor the number of consumers decides this.

## Common operations

Start at the repository. Visit the children of a scope, follow enclosing
scopes for inherited rules, or inspect **only** the current scope's
obligations. Each operation works for all four kinds. A leaf has no
children. A scope with no executable can still make a guarantee.

Use the same [documentation and evidence layout](documentation-layout.md)
relative to each owner. The owner qualifies local requirement and
decision numbers. A local suite belongs to its owner; a shared check can
supply evidence to another scope without transferring the guarantee.
An absent suite is not a request to search child directories.

| Scope | Identity | What distinguishes it | Native declarations today |
| --- | --- | --- | --- |
| Repository | One root in the selected checkout | Owns repository policy, original inputs and repository-wide checks. Provides inherited rules, not implicit group membership. | No repository project list. Workspace configuration and loose files cannot register a project. |
| Group | Group Path | Brings together at least one direct component. Can own a shared protocol without shipping a product. | Its own verification projects and helpers under its direct suite. Never its members' projects. |
| Component | Component ID from its primary project | Owns an independent contract. Can have nested components. Support commitments belong to this component, not its parent. | One primary and any additional projects. A helper with its own independent commitment needs a component. |
| Joint contract | Joint Contract Path | Owns an interaction, references at least two distinct registered components. No members or child owners. | Only its own verification projects and necessary helpers under its direct suite. |

A **project is not a scope**. Look it up by typed owner and owner-relative
Project Path. A project may carry several targets and build inputs.
Release units, published names, audiences, test selection and build
inheritance do not define additional scopes.

## Four different questions

For a verified checkout, use the [scope view](../../eng/docs/04-contracts/scopes.md#navigation)
instead of guessing relationships from directory names.

| From a scope, find… | Follow… | Do not follow… |
| --- | --- | --- |
| Enclosing rules or immediate children | The nearest enclosing scope, or the inverse of that link. Continue up to the unique repository root. | Every physical directory. A directory can contain guidance without owning anything. |
| Direct members of a group | Components declaring that direct group, including nested members. | Just the immediate children in the scope tree. |
| Other parties to an interaction | The explicit participant IDs; resolve each as a component. | Membership or dependencies as a surrogate for participation. |
| Its own projects and supported uses | Direct registrations and the component's declared contracts. | Projects or audiences of descendants, members or participants. |

For example, take the [nested Rules component](../06-acceptance/groups.md#group-004).
Its parent is Orders, but both are direct members of Checkout. A joint
contract between Rules and a standalone component does not give the
standalone component a group. Adding a helper to Rules cannot change
Orders' own project list. The same distinctions hold when none of the
three scopes has tests.

## Limits of the tree

The repository is the parent of otherwise top-level **scopes**, not
the fallback owner of arbitrary paths. A broken child claim still
blocks attribution to an ancestor. The verified tree is not a complete
classification of files in Git. In particular, the original local
`context` command looks up registered owners; a repository suite in
the verified view does not create a root registration. Inspect repository
guidance directly for files outside registered owners.

This model does not choose container names, relocate repository assets,
permit another level of groups or authorize new project roles. Preserve
[native isolation](repository-layout.md#native-build-and-test-inputs)
and check both sides of moves. [Compare revisions](../03-requirements/groups.md#comparing-revisions)
by Component ID, not by the navigation paths of one checkout.

## Basis and checks

This is a joint reading of existing decisions, not a replacement for them.

- [ADR-0005](adr/0005-keep-tests-with-their-owner.md) and [ADR-0009](adr/0009-distinguish-groups-components-and-projects.md): owner-local suites, native identity, shared membership and registration.
- [ADR-0013](adr/0013-separate-joint-contracts-from-groups.md): participation is not ownership.
- [ADR-0014](adr/0014-engineering-authority.md): the repository makes policy; the governed CLI interprets it.
- [ENG-006](../../eng/docs/06-acceptance/scopes.md#eng-006): exercise the relationships independently, including cases where parent and direct group differ.
