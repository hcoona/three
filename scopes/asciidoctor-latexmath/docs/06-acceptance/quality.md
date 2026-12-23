# Cross-cutting acceptance cases

Use the [refinement map](../05-design/refinement.md) and
[actual examples](../../tests/README.md). The index names one required
observation per ID, not a filter. Retain the full suite and read the
[interface limits](../04-contracts/rendering.md#limits) alongside results.

## NFR-001

Refines [NFR-001](../03-requirements/quality.md#nfr-001) via [render_with_cache](../../lib/asciidoctor/latexmath/renderer_service.rb): A document with five thousand repeated warm expressions must produce every image without a runner call. Check [incremental work](../../tests/integration/mixed_miss_spawn_count_spec.rb) separately.
TLA+: [ReadCache](../../specs/CacheProtocol.tla) → [CacheSafety](../../verification/CacheProtocolCommandOverride.cfg)

## NFR-002

Refines [NFR-002](../03-requirements/quality.md#nfr-002) via [fetch](../../lib/asciidoctor/latexmath/cache/disk_cache.rb): Check actual bytes and zero new render invocations. A stale destination must still match the selected artifact after repair.
TLA+: [CompleteRequest](../../specs/OutputProjection.tla) → [OutputMatchesSelection](../../verification/OutputProjection.cfg)

## NFR-003

Refines [NFR-003](../03-requirements/quality.md#nfr-003) via [block_html](../../lib/asciidoctor/latexmath/html_builder.rb): Compare the accessible attributes of stem blocks and inline images.
Predicate: For each observed image the three attributes follow the source and alt rules independent of surrounding markup.

## NFR-004

Refines [NFR-004](../03-requirements/quality.md#nfr-004) via [normalized_arguments](../../lib/asciidoctor/latexmath/rendering/engine_command.rb): Inspect prohibited and required tokens even when the cache is bypassed.
Predicate: Safe configured argv is independent of cached bytes and the order of earlier requests.

## NFR-005

Refines [NFR-005](../03-requirements/quality.md#nfr-005) via [to_line](../../lib/asciidoctor/latexmath/statistics/collector.rb): Compare the [document flush](../../lib/asciidoctor/latexmath/processors/statistics_postprocessor.rb), individual DEBUG events and one process census across two documents.
TLA+: [Flush](../../specs/ConversionLog.tla) → [Exact](../../verification/LogOracle.cfg)

## NFR-006

Refines [NFR-006](../03-requirements/quality.md#nfr-006) via [register](../../lib/asciidoctor-latexmath.rb): Require exactly the two formula paths without a block macro.
Predicate: The set of registration kinds is a structural observation, independent of invocation order.

## NFR-007

Refines [NFR-007](../03-requirements/quality.md#nfr-007) via [log_cache_dir_alias_once](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Exercise multiple alias uses on one document and inspect normalized keys and log multiplicity. The process-wide draft scope is not established.
Predicate: Compare the fixed document's resolved names and single notice. This is not a claim about all documents in a process.

## TRACE-001

Refines [TRACE-001](../03-requirements/quality.md#trace-001) via [coverage_audit](../../tests/support/coverage_audit.rb): Compare exact FR IDs and the ordered mapping digest with the [projected source](../05-design/task-references.md), not just the absence of missing IDs.
Predicate: This is a static relation over two identifier lists and first-occurrence task order. It does not establish implementation behavior.
