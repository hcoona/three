# ADR 0001 — Plan adopted verification in Workflow Delivery CI

## Status

Accepted for the design of [#2094](https://github.com/hcoona/three/issues/2094).
[#2096](https://github.com/hcoona/three/issues/2096) and
[#2097](https://github.com/hcoona/three/issues/2097) own implementation of
selection and execution.

## Context

A contributor sees one merge verdict. If only a model check was required, its
passing receipt can complete the work. If the candidate also required a trace
replay and the replay disappeared, that same receipt must give a different
answer. A collector needs a trustworthy account of the original obligations
independent of the work that reported back. A planner that selects the correct
project can still omit one of its checks.

Projects adopt quality presets explicitly. Native tools own source and build
dependencies. Actions provides runners and artifact transport. CI has read-only
access, and `Validate` is the existing required check. These constraints leave
the runner grouping and serialization to the implementation.

## Decision

Use the existing finite CI plan and partitioned result collection. Make the
individually selectable unit a registered check owned by a project. Distinguish
model checks, oracle comparisons and trace replay by their inputs and observable
success conditions. Use the check-unit contract needed for these cases as the
first slice of [#1512](https://github.com/hcoona/three/issues/1512).

## Options considered

| Option                                               | Benefit                                                                                                                                           | Cost                                                                                                                                   |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Register the three shapes in the existing CI plan    | Projects can share selection and collection while retaining distinct verification contracts. The first two migrations exercise the common fields. | Planning and the oracle must distinguish keys within one project.                                                                      |
| Complete every retained-job migration in #1512 first | More consumers would inform the first design.                                                                                                     | The model and replay migrations would wait for unrelated NuGet and platform jobs.                                                      |
| Keep project workflows with path filters             | A missed file can be added quickly and a project can evolve its own checks.                                                                       | Each workflow must track native inputs separately. A successful external job does not establish the obligations of the candidate plan. |

## Consequences

Project authors can strengthen a preset without installing a prover on every
runner. Executors can batch compatible obligations if each has its own result.
A shared model or tool edit can select several projects. Losing a mandatory
receipt blocks the candidate even if every remaining job reports success.
An advisory check can fail while the candidate qualifies. Its planned producer
must still report so the contributor can distinguish that outcome from a lost job.

The [declaration and selection contract](../design/repository-and-selection.md#adopted-verification-inputs)
and [execution contract](../design/ci.md#adopted-verification-execution) own
the current rules. The [component model](../design/component-contracts.md#adopted-checks-and-implementation-handoff)
records their bounded verification and the observations still needed from code.
