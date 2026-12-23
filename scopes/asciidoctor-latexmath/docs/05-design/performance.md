# Interpreting performance checks

[FR-042](../03-requirements/rendering.md#fr-042) is an exploratory
measurement, not a general latency guarantee. The
[2025-10-05 observations](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/performance-baseline.md) describe
a 50-block SVG document under Ruby 3.3.9. There are three cold and five
warm wall times, no PNG sample, and an explicit note about the missing
visible statistics line. Do not transfer those observations to this
checkout or treat a whole-document time as a per-expression percentile.

For a new observation, pin the Ruby, gem, Asciidoctor, OS, CPU and tool
versions. Use at least 30 distinct simple formulas of at most 120 UTF-8
bytes. Record the actual inputs, cold SVG and PNG p50/p95 and means,
warm overhead, command counts and raw measurements. Use separate private
directories, a cold cache per initial run, an unchanged warm run and
a run with known additions. Keep a performance-baseline.json with the
attempt evidence. Do not mix concurrent load conditions.

The [inherited escalation rule](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/spec.md#L170)
calls for an issue marked performance-escalate above a cold p95 of
3,000 ms for SVG or 3,500 ms for PNG. Propose a quantified requirement,
method and README update before the next minor iteration. A second
overrun calls for a hard gate in the following minor version. Do not
invent a new threshold or claim release readiness from a smoke test.

The automated suite separately retains the 20-formula controlled PDF
wall-time check, String memory spot check, direct cache access, incremental
render count and 5,000 repeated warm inline references. These do not
measure real external-tool p95 or cover every resource limit.
