# Behavior through acceptance

Basis: [Initial idea, Wave 1](https://github.com/hcoona/template_default/blob/0d2d963e09fa98895cc54d9ead2a885874ca81c5eb8a71e68dd0e3ff0a6132f2/docs/00-human-input/2026-12-14_01_initial-idea.md#2026-12-14-wave-1), opening scope and items 1–2.

**Agent summary, 2026-12-18.** The maintainer restated the aim of starting
from explicit user needs, modeling behavior in TLA+, then refining it and
keeping names aligned through implementation and verification. They asked
which parts were actually enforced. The checks and format below are the
engineering response, not a claim that the user specified their syntax.

## DEV-001

For each behavioral guarantee, a developer must be able to follow the
[owner's chain](../01-governance/traceability.md#from-intent-to-acceptance)
from an attributed basis to a stable requirement, observable contract,
behavioral specification, refinement, implementation and acceptance.
The reverse lookup from a failed check must identify the affected promise.
This applies equally to a small tool, shared policy and a service.
An existing promise may have an inherited contract as its only known
basis. State that limit. Do not fabricate an original request or approval.

The shared file check must reject incomplete routes, including requirements
that never reached the index. For an automated route CI must associate
the named check with the current attempt. A passing neighboring test is
not a substitute. Manual obligations remain visible even with a passing
automated baseline. A reviewer must examine omitted behavior and false
correspondences; the existence of a route does not prove its truth.
