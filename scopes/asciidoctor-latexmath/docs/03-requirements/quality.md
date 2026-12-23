# Cross-cutting requirements

Basis: [Inherited NFRs and their functional counterparts](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/spec.md#L246-L254) and [P1–P5](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/docs/architecture/rendering-and-quality-contract.md#core-principles).
Basis: [Advisory task links](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/tasks.md) and [original audit](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/scripts/governance_audit.rb).

These projections retain the scope and limitations of the
[rendering requirements](rendering.md); they do not elevate the
inherited draft or historical measurements to release evidence.

## NFR-001

At least 5,000 warm references must not launch external commands.
Only new misses add rendering work. Keep the FR-042 and FR-044
performance and retention boundaries.

## NFR-002

For matching version, render configuration and stable tools, reuse
the same verified bytes without spawning commands (FR-011, FR-013).

## NFR-003

Keep the original expression accessible even under an alt override
(FR-043).

## NFR-004

Preserve the trusted-author boundary and disable shell escape
(FR-017, FR-036).

## NFR-005

Keep statistics, availability and timing separately observable
(FR-022, FR-031, FR-032).

## NFR-006

Limit formula entry to the block and inline pair (FR-001, FR-025).

## NFR-007

Use cachedir as the canonical spelling. Support the deprecated
cache-dir aliases with a one-time INFO notice. The current latch is
per document, not a proven process-wide guarantee (FR-006, FR-037).

## TRACE-001

Keep the historical FR-to-task audit reproducible from the
[identifier projection](../05-design/task-references.md). Reject missing
and unknown IDs, changed task associations and invented tasks for the
two references without a task on the same line. This check is distinct
from evaluating semantic coverage.
