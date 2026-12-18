# Shared ownership resolution

Add a named, unregistered package at
`scopes/review-adr/Client/package.json` to a checkout that passes verification.
Verification and a direct query of that manifest should now fail.
A query of `scopes/review-adr/tests/test_install.py` should still return its owner.
The [local lookup scenarios](../06-acceptance/first-version.md#local-answer-and-checkout-verdict)
exercise all three observations.

The commands share ownership decisions. Each command chooses the scope
of observation it needs. Building a complete inventory for every lookup
would make the test query depend on an unrelated directory. Giving each
command its own interpretation of manifests would let them disagree
about the same file.

## Shared responsibilities

Each invocation uses observations from one stable checkout. These
responsibilities belong to the CLI in both [execution modes](#delivery).

| Responsibility | Inputs and result | Failure boundary |
| --- | --- | --- |
| Checkout access | Resolve [paths and file observations](../04-contracts/checkout-access.md). Supply candidate paths and scan completeness on request. | Keep failed reads distinct from known absences. Preserve the failing path segment. |
| Catalog evaluation | Evaluate [the catalog](../../../../repo/repoCatalog.pkl) as a whole. Supply the declared roots, memberships, participant references and project registrations, including each component's primary project. | A partial result cannot establish unique claims. Retain declared boundaries when a project file on disk turns out to be invalid. |
| Project inspection | Use [file observations](../04-contracts/project-inspection.md) to interpret project declarations, including identity evidence and explicit test declarations. Consult the [deployment lock](../03-requirements/first-version.md#copies-and-fixtures) for file matches. | Report unresolved evidence at the file. Catalog membership cannot resolve an uncertain declaration. |
| Ownership resolution | Combine declarations and observations to resolve [unique identities](../../verification/README.md#case-collisions), [scope boundaries](../../verification/README.md#catalog-boundaries) and the exact registration for a project file. | A broken child still bounds its subtree. A read failure that could hide a competing ID prevents a positive ownership answer anywhere. |

The [catalog contract](../04-contracts/catalog-evaluation.md) separates
registration from identity evidence. For example, the catalog chooses
the primary file, project inspection supplies its name, and ownership
resolution establishes whether that name identifies a unique component.

The [verified scope tree](../04-contracts/scopes.md#navigation) uses the
same claims after verification. The repository encloses top-level scopes
but is not an entry in the index used to look up a registered owner.

## Where the commands diverge

The commands need the complete set of registered identity claims.
Reading the primary declarations needed for uniqueness can cross
component boundaries. Discovering every unregistered file is separate work.
Each command determines whether its own evidence suffices. The
[result contract](../04-contracts/command-results.md) maps that decision
to a response and process exit. The [command protocol](command-protocol.md)
checks when the required evidence permits that response.

### ENG-001 · Context

Resolve the requested path and its deepest declared boundary. For an
ordinary path, combine the resolved owner with its local test root and
[inherited guidance](../../verification/README.md#path-queries). For a
candidate manifest, inspect the file and its applicable evidence and check
the claims at that exact path before returning an owner.

The context command owns the local answer and guidance diagnostics.
It can report a missing piece of guidance alongside a known owner.
[`LocalAnswer`](../../verification/README.md#ownership-and-verification)
checks independence from the checkout verdict.
[`LocalRegistration`](../../verification/README.md#declaration-discovery)
compares a single manifest with the same file in a wider scan.
The [deployment scenarios](../06-acceptance/first-version.md#deployment-records)
check deployment evidence independently of APM audit.

### ENG-002 · Catalog verification

Apply project inspection and ownership resolution to the
[observed files](../04-contracts/checkout-access.md#candidate-inventory).
Reconcile the results with registrations in both directions. This catches the
unregistered client in the opening example even when no registered
project references it.

The verification command owns the checkout verdict. An incomplete scan
can still establish findings at observed paths. An unvisited path
alone provides no evidence of absence. Check these cases with
[`ExactFindings` and `ExactRegistration`](../../verification/README.md#declaration-discovery).

## Delivery

[ENG-003](../03-requirements/first-version.md#eng-003) packages both
commands in one [.NET tool](../../../../repo/docs/02-architecture/adr/0004-package-eng-as-a-dotnet-tool.md).
Installation changes only when a contributor requests it.

For [ENG-004](../03-requirements/first-version.md#eng-004), the caller
[selects a matching executable](../04-contracts/execution.md#repository-checks).
The installed tool can serve multiple checkouts. A contributor working
on the CLI can run a local build alongside it. All commands read the
caller's checkout each time. A broken catalog must reach the reader
so it can diagnose the error.
