# Catalog evaluation

[ADR-0010](../../../../repo/docs/02-architecture/adr/0010-evolve-the-catalog-and-eng-together.md)
requires one checkout-local evaluation for either [command](../02-architecture/ownership.md#where-the-commands-diverge).
An ordinary context query needs all potential identity claims, even when
it needs just one file.

## Evaluation result

For context queries, resolve the caller's path relative to the original
working directory. Run
the [typed export](../../../../repo/verification/catalog/README.md#typed-export)
from the checkout root using the Pkl CLI selected by the invoking
environment and the same arguments as the `catalog-schema` step in
[hk.pkl](../../../../hk.pkl). Each command invokes Pkl directly without
loading the hook configuration or requiring an hk installation.

Require a successful process exit and one complete UTF-8 JSON document
on standard output. Keep diagnostics separate. Discard all output on
failure, including a valid document written before a failing exit.
Report the affected input and whether the failure was starting the
evaluator, evaluating the module, reading the result or interpreting
its format. Never infer an empty inventory from a failed invocation.

Consume all declarations together. A selective read can
[miss an invalid sibling](../../../../repo/verification/catalog/README.md#evaluation-and-inspection).
Preserve the [path bases](../../../../repo/docs/02-architecture/repository-layout.md#registration),
primary selections, commitments and competing claims on roots or files.
Project names come from [inspection](project-inspection.md).

## Exported data

Read the catalog object directly from [the export](../../../../repo/verification/catalog/Export.pkl).
An empty catalog has all three required maps.

```json
{"components": {}, "groups": {}, "jointContracts": {}}
```

- Require the [catalog schema](../../../../repo/verification/catalog/Catalog.pkl)
  throughout the document. All declared maps and lists appear even
  when empty. Preserve names exactly. Map keys such as component paths
  are data. Record field names are case-sensitive and fixed.
- Each group needs at least one direct component. A `jointContracts`
  entry has only `participants` (at least two distinct nonblank Component
  IDs) and `projects` (verification paths under `tests/`). Reject member
  declarations even when the supplied map is empty. Check actual IDs
  and [owner boundaries](../03-requirements/first-version.md#eng-002)
  after evaluation. A syntactically valid name is not proof of membership
  or even of a registered participant.
- Reject duplicate keys, missing or unknown fields, nulls, incorrect
  types and values outside the format, including invalid relative paths
  and unknown contract kinds. Reject the whole result if a nested
  component fails. [Deserialization alone](../../verification/catalog-inputs.md#reader-behavior)
  cannot establish these properties.

Apply the checkout's semantics to the whole document. Reject invalid
input without trying another reader or rendering the author's module
directly. [Select a matching reader](execution.md#repository-checks)
before evaluation. Reusing that reader still requires a new evaluation.

## Handoff to ownership resolution

[AcceptExport](../../specs/CatalogInputs.tla) represents successful
evaluation and conformance. A rejected result prevents both a
positive context answer and successful verification.

Acceptance permits inspection of the registered primary projects.
[CompleteClaims](../../verification/README.md#catalog-inputs) also
requires evidence about each of those identities. The separate
discovery verdict covers unregistered files. See the
[evaluation cases](../06-acceptance/first-version.md#catalog-evaluation).
