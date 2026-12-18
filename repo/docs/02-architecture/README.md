# Architecture

## Current design

- The [scope model](engineering-scopes.md) separates enclosure,
  membership, participation and project ownership.
- [Engineering authority](engineering-platform.md) assigns responsibilities to the repository, CLI, host and native tools. See the [transition audit](../../verification/engineering-boundaries.md).

- [Repository layout](repository-layout.md) covers registration, component
  identity, nested components and owner-local tests.
- [Documentation layout](documentation-layout.md) maps documents, executable
  models, verification inputs and templates to their owning scope.
- [APM packages](apm-packages.md) shows how to install and update the
  shared skills and agent hooks.
- [Original input protection](input-protection.md) separates local
  submission checks from review of a candidate revision.

## Proposals

- [CI verification](ci.md) describes how to combine existing checks
  and when a result still applies to the selected candidate.

## Decision rationale

Use the [ADR index](adr/README.md#index) to find the status, rationale
and tradeoffs behind each choice.
