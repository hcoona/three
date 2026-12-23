# Rendering acceptance cases

Use the [refinement map](../05-design/refinement.md) and
[actual examples](../../tests/README.md). The index names one required
observation per ID, not a filter. Retain the full suite and read the
[interface limits](../04-contracts/rendering.md#limits) alongside results.

## FR-001

Refines [FR-001](../03-requirements/rendering.md#fr-001) via [register](../../lib/asciidoctor-latexmath.rb): Compare the registry and [both rendered forms](../../tests/integration/primary_story_spec.rb). Check [stem aliases](../../tests/integration/stem_alias_spec.rb) against the same entry.
Predicate: Registration shape is a set of entry points. Reject any extra math processor regardless of registration order.

## FR-002

Refines [FR-002](../03-requirements/rendering.md#fr-002) via [infer_format](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Use a document PNG default and positional PDF. Also check [the actual three formats](../../tests/integration/format_variants_spec.rb).
TLA+: [Stages](../../specs/RenderDecisions.tla) → [FormatStagePlan](../../verification/RenderDecisionsCheck.cfg)

## FR-003

Refines [FR-003](../03-requirements/rendering.md#fr-003) via [determine_engine_name](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Check local selection against competing defaults and key those families separately.
Predicate: Family is a function of one attribute set, not of which executable happens to be installed.

## FR-004

Refines [FR-004](../03-requirements/rendering.md#fr-004) via [SystemRunner](../../lib/asciidoctor/latexmath/command_runner.rb): Distinguish the full missing path from a nonzero exit in [installed histories](../../tests/support/recovery.rb). A [missing converter](../../tests/integration/missing_tool_spec.rb) must raise directly.
TLA+: [PresentError](../../specs/ToolRecovery.tla) → [Exact](../../verification/RecoveryOracle.cfg)

## FR-006

Refines [FR-006](../03-requirements/rendering.md#fr-006) via [resolve](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Supply inline attributes to [the service](../../lib/asciidoctor/latexmath/renderer_service.rb) and check isolated overrides, output and accessible source. See the [parser limitation](../04-contracts/rendering.md#limits).
Predicate: Given a fixed attribute map, the effective request must match precedence without mutating document defaults. This does not test parsing a comma suffix.

## FR-007

Refines [FR-007](../03-requirements/rendering.md#fr-007) via [infer_nocache](../../lib/asciidoctor/latexmath/attribute_resolver.rb): A nocache option must suppress lookup and storage despite cache=true. Check [switch precedence](../../tests/integration/effective_values_spec.rb) and [debug delivery on bypass](../../tests/integration/render_input_spec.rb) independently.
TLA+: [StartBypass](../../specs/CacheProtocol.tla) → [CacheSafety](../../verification/CacheProtocolBypass.cfg)

## FR-008

Refines [FR-008](../03-requirements/rendering.md#fr-008) via [resolve_output_root](../../lib/asciidoctor/latexmath/renderer_service.rb): Read the image relative to the resulting HTML after cold generation and warm repair. Check [an explicit override](../../tests/integration/output_path_resolution_spec.rb) separately.
TLA+: [Commit](../../specs/AssetDelivery.tla) → [Exact](../../verification/AssetOracle.cfg)

## FR-009

Refines [FR-009](../03-requirements/rendering.md#fr-009) via [append_or_adjust_extension](../../lib/asciidoctor/latexmath/renderer_service.rb): Check a mismatched known suffix and an unknown suffix, the final URI, warnings and the [target collision cases](../../tests/integration/conflict_detection_spec.rb).
Predicate: Given a basename and format, suffix and warning depend only on those inputs. The claim protocol is checked separately under FR-040.

## FR-010

Refines [FR-010](../03-requirements/rendering.md#fr-010) via [target_digest](../../lib/asciidoctor/latexmath/cache/cache_key.rb): Vary format, command and density; [allocation](../../lib/asciidoctor/latexmath/renderer_service.rb) must lengthen colliding prefixes without changing an existing claim.
TLA+: [TargetStem](../../specs/RenderDecisions.tla) → [TargetStemCompatibility](../../verification/RenderDecisionsCheck.cfg)

## FR-011

Refines [FR-011](../03-requirements/rendering.md#fr-011) via [digest](../../lib/asciidoctor/latexmath/cache/cache_key.rb): Compare equivalent tokens, distinct families and [argument boundaries](../../tests/cache/cache_key_contract_spec.rb). Check the independently computed disk key in [the consumer](../../tests/support/recovery.rb) and separation from an ambiguous [3.0.0 cache entry](../../tests/integration/effective_values_spec.rb).
TLA+: [CacheKey](../../specs/RenderDecisions.tla) → [KeyMatchesCompatibility](../../verification/RenderDecisionsCheck.cfg)

## FR-013

Refines [FR-013](../03-requirements/rendering.md#fr-013) via [with_lock](../../lib/asciidoctor/latexmath/cache/disk_cache.rb): Two clients converge on one entry. Check [malformed pairs](../../tests/cache/disk_cache_behavior_spec.rb) and [actual target replacement](../../tests/support/recovery.rb) independently.
TLA+: [ReadCache](../../specs/CacheProtocol.tla) → [CacheSafety](../../verification/CacheProtocolCommandOverride.cfg)

## FR-014

Refines [FR-014](../03-requirements/rendering.md#fr-014) via [run_command](../../lib/asciidoctor/latexmath/rendering/renderer.rb): Stop at the failing stage. Preserve status, actual command and a usable retained-log hint, including for a [real child](../../tests/fixtures/consumer.rb).
TLA+: [RunStage](../../specs/StageRun.tla) → [Exact](../../verification/StageOracle.cfg)

## FR-016

Refines [FR-016](../03-requirements/rendering.md#fr-016) via [infer_preamble](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Inspect the generated TeX and check that [identity](../../tests/cache/cache_key_contract_spec.rb) includes the effective preamble.
Predicate: For fixed local and document values only the winning text enters the preamble slot. No previous expression contributes.

## FR-017

Refines [FR-017](../03-requirements/rendering.md#fr-017) via [for_render](../../lib/asciidoctor/latexmath/rendering/engine_command.rb): Inspect actual tokens at the command boundary, with and without [cache use](../../tests/integration/engine_normalization_no_cache_spec.rb).
Predicate: Sanitized argv is an ordered projection of the configured command and generated paths; the prohibited switches must be absent.

## FR-018

Refines [FR-018](../03-requirements/rendering.md#fr-018) via [infer_ppi](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Check both limits in [metadata](../../tests/cache/disk_cache_behavior_spec.rb) and reject non-integer and out-of-range render requests.
Predicate: Density is a per-request integer range for PNG, not a parameter of other formats.

## FR-019

Refines [FR-019](../03-requirements/rendering.md#fr-019) via [infer_format](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Exercise invalid engine and format before execution. Check [invalid attribute values](../../tests/integration/unsupported_attribute_values_spec.rb), [effective booleans](../../tests/integration/effective_values_spec.rb), their remedies and absence of output.
Predicate: The precondition for creating a request is local. Expect a typed error, not a later failure with a nil request.

## FR-020

Refines [FR-020](../03-requirements/rendering.md#fr-020) via [memoized_lookup](../../lib/asciidoctor/latexmath/rendering/tool_detector.rb): Look up default executables only on first generation and check [cold converter selection](../../tests/rendering/tool_detector_spec.rb).
TLA+: [Observe](../../specs/ConversionLog.tla) → [Exact](../../verification/LogOracle.cfg)

## FR-021

Refines [FR-021](../03-requirements/rendering.md#fr-021) via [persist_artifacts](../../lib/asciidoctor/latexmath/renderer_service.rb): Preserve old readers, source and log on missing converters. Also check [bypass and successful PDF](../../tests/integration/render_input_spec.rb) and [exit or timeout](../../tests/integration/stage_result_spec.rb).
TLA+: [Choose](../../specs/AssetDelivery.tla) → [Exact](../../verification/AssetOracle.cfg)

## FR-022

Refines [FR-022](../03-requirements/rendering.md#fr-022) via [flush_statistics](../../lib/asciidoctor/latexmath/renderer_service.rb): Observe a mixed document and a second document with two hits. Require independent counts and [integer averages](../../tests/statistics/statistics_contract_spec.rb).
TLA+: [Flush](../../specs/ConversionLog.tla) → [Exact](../../verification/LogOracle.cfg)

## FR-023

Refines [FR-023](../03-requirements/rendering.md#fr-023) via [TimeoutBudget](../../lib/asciidoctor/latexmath/command_runner.rb): Pass only remaining time through the [fixed stage prefix](../../tests/integration/stage_result_spec.rb). Check signal scope and pipe completion using real helper processes.
TLA+: [Allowance](../../specs/StageRun.tla) → [Exact](../../verification/StageOracle.cfg)

## FR-024

Refines [FR-024](../03-requirements/rendering.md#fr-024) via [inline_html](../../lib/asciidoctor/latexmath/html_builder.rb): Observe the span and referenced file using the [installed HTML5 host](../../tests/fixtures/consumer.rb).
Predicate: Given a successful inline result, the HTML reference must denote the selected file. This shape is independent of whether it was cached.

## FR-025

Refines [FR-025](../03-requirements/rendering.md#fr-025) via [register](../../lib/asciidoctor-latexmath.rb): Inspect the registry, subclasses and [loaded dependencies before and after rendering](../../tests/processors/invariants_spec.rb).
Predicate: The forbidden classes and dependencies must be absent in both snapshots. This does not exercise a competing extension.

## FR-026

Refines [FR-026](../03-requirements/rendering.md#fr-026) via [P4](../../docs/02-architecture/overview.md): Compare each [reported defect and failing input](../../verification/regressions.md) with the later change and passing check. Reject a claim based solely on the [task audit](../../tests/governance/coverage_audit_spec.rb).
Predicate: The review compares recorded revision, failing example digest, observed failure and repair in order. The repository cannot infer prior execution from source.

## FR-027

Refines [FR-027](../03-requirements/rendering.md#fr-027) via [Attributes](../../README.md): Check every row against [resolution](../../lib/asciidoctor/latexmath/attribute_resolver.rb), [the class diagram](../../class-digram-v2.plantuml) and [the declared gaps](../04-contracts/rendering.md#limits). Report missing or ineffective settings.
Predicate: Documentation alignment compares the same revision's stated interface with accepted input and observed outputs. Do not infer resolution of open syntax issues.

## FR-028

Refines [FR-028](../03-requirements/rendering.md#fr-028) via [render_digest](../../lib/asciidoctor/latexmath/cache/cache_key.rb): Check independent entries for the same source in different formats and distinct PNG resolutions. Do not confuse sharing a stem with sharing an artifact.
TLA+: [CacheKey](../../specs/RenderDecisions.tla) → [KeyMatchesCompatibility](../../verification/RenderDecisionsCheck.cfg)

## FR-029

Refines [FR-029](../03-requirements/rendering.md#fr-029) via [normalize_text](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Compare distinct code-point sequences on first render and reuse. Check [multiline content and preamble](../../tests/integration/effective_values_spec.rb) in both orders and compare generated source to the prefix rule.
Predicate: After leading BOM removal, identity preserves the supplied code points. The mapping must not depend on which sequence appeared first.

## FR-030

Refines [FR-030](../03-requirements/rendering.md#fr-030) via [missing_tool_message](../../lib/asciidoctor/latexmath/rendering/tool_detector.rb): With no usable SVG converter, check installation and alternate format hints. Check the [missing executable](../../tests/integration/compiler_launch_spec.rb) separately.
Predicate: For a fixed unavailable tool set the error includes a separate hint, not a retry command.

## FR-031

Refines [FR-031](../03-requirements/rendering.md#fr-031) via [emit_tool_summary](../../lib/asciidoctor/latexmath/rendering/tool_detector.rb): Check exact order and ok or missing values. Count summary emissions across [success and failure](../../tests/integration/conversion_log_spec.rb).
TLA+: [Survey](../../specs/ConversionLog.tla) → [Exact](../../verification/LogOracle.cfg)

## FR-032

Refines [FR-032](../03-requirements/rendering.md#fr-032) via [maybe_log_large_formula](../../lib/asciidoctor/latexmath/renderer_service.rb): Check hash prefix, bytes and duration for rendering and hitting the same large formula, including repeated [documents](../../tests/integration/conversion_log_spec.rb).
TLA+: [Observe](../../specs/ConversionLog.tla) → [Exact](../../verification/LogOracle.cfg)

## FR-034

Refines [FR-034](../03-requirements/rendering.md#fr-034) via [infer_timeout](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Reject malformed values before output and apply a valid local override to the expression budget.
Predicate: The value is a positive integer selected by local precedence. Budget evolution is checked under FR-023.

## FR-036

Refines [FR-036](../03-requirements/rendering.md#fr-036) via [sanitized_env](../../lib/asciidoctor/latexmath/rendering/pdflatex_renderer.rb): Check the compiler boundary and review the [trusted-input warning](../../README.md#security-note) before using external documents.
Predicate: The configuration must prohibit shell escape for the supported command forms. It provides no filesystem isolation for arbitrary tools.

## FR-037

Refines [FR-037](../03-requirements/rendering.md#fr-037) via [infer_cachedir](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Use imagesdir without a cache override, then compare [local and document settings](../../tests/integration/attribute_precedence_spec.rb).
Predicate: Resolved cache location depends on configuration and output root only. The public image directory must not implicitly become the cache.

## FR-038

Refines [FR-038](../03-requirements/rendering.md#fr-038) via [execute](../../lib/asciidoctor/latexmath/rendering/pipeline.rb): Detect overlapping stages or dynamic reordering and require the [reserved jobs warning](../../tests/integration/asset_delivery_spec.rb).
TLA+: [RunStage](../../specs/StageRun.tla) → [Exact](../../verification/StageOracle.cfg)

## FR-039

Refines [FR-039](../03-requirements/rendering.md#fr-039) via [store](../../lib/asciidoctor/latexmath/cache/disk_cache.rb): Keep unrelated entries across a new write. Inspect the [consumer snapshot](../../tests/support/recovery.rb) before and after each request and [directory access](../../tests/integration/cache_hit_no_enum_spec.rb) on hits.
TLA+: [Request](../../specs/ToolRecovery.tla) → [Exact](../../verification/RecoveryOracle.cfg)

## FR-040

Refines [FR-040](../03-requirements/rendering.md#fr-040) via [register!](../../lib/asciidoctor/latexmath/support/conflict_registry.rb): Reject a conflicting engine before launch and check [aliases, automatic names and failed claims](../../tests/integration/engine_cache_spec.rb).
TLA+: [CompleteRequest](../../specs/OutputProjection.tla) → [MixedTargetsFollowClaims](../../verification/AutomaticFirstTargets.cfg)

## FR-041

Refines [FR-041](../03-requirements/rendering.md#fr-041) via [within_tmpdir](../../tests/spec_helper.rb): Run the [disk cache examples](../../tests/cache/cache_key_contract_spec.rb) in separate private roots. Render both forms within a block-scoped directory. Check that a seeded checkout image survives and that the [native clone](../../../../repo/scripts/ruby.py) stays clean, including ignored paths.
Predicate: The before and after checkout inventories must agree for every example run, independent of example order. Review scoped restoration as well as the final inventory.

## FR-042

Refines [FR-042](../03-requirements/rendering.md#fr-042) via [p95](../../docs/05-design/performance.md): Compare the controlled [smoke case](../../tests/performance/render_perf_spec.rb) with the dated evidence and record the escalation decision for any new baseline.
Predicate: Only comparable real-tool samples can support a percentile claim. The fake-runner wall-clock threshold is not a substitute.

## FR-043

Refines [FR-043](../03-requirements/rendering.md#fr-043) via [build_success_result](../../lib/asciidoctor/latexmath/renderer_service.rb): Compare original math and a user override in [block and inline HTML](../../lib/asciidoctor/latexmath/html_builder.rb).
Predicate: The image role is math, alt honors the user value and original data remains tied to the expression, not to the supplied alt.

## FR-044

Refines [FR-044](../03-requirements/rendering.md#fr-044) via [render_with_cache](../../lib/asciidoctor/latexmath/renderer_service.rb): Count new renders, instrument [directory access](../../tests/integration/cache_hit_no_enum_spec.rb), observe [memory](../../tests/performance/memory_retention_spec.rb) and compare [installed spawn counts](../../tests/support/recovery.rb).
TLA+: [Request](../../specs/ToolRecovery.tla) → [Exact](../../verification/RecoveryOracle.cfg)

## FR-045

Refines [FR-045](../03-requirements/rendering.md#fr-045) via [handle_render_failure](../../lib/asciidoctor/latexmath/renderer_service.rb): Check fail-fast versus logged continuation, no cache publication and [recovery in later documents](../../tests/support/recovery.rb).
TLA+: [Request](../../specs/ToolRecovery.tla) → [Recovers](../../verification/RecoveryOracle.cfg)

## FR-046

Refines [FR-046](../03-requirements/rendering.md#fr-046) via [Placeholder](../../lib/asciidoctor/latexmath/errors.rb): Check six ordered escaped fields with independent, long stdout and stderr and [real child output](../../tests/fixtures/consumer.rb).
TLA+: [RunStage](../../specs/StageRun.tla) → [Exact](../../verification/StageOracle.cfg)

## FR-047

Refines [FR-047](../03-requirements/rendering.md#fr-047) via [ensure_svg_tool!](../../lib/asciidoctor/latexmath/rendering/tool_detector.rb): Check absence fallback, missing tools and [no retry after nonzero exit](../../tests/integration/stage_result_spec.rb).
TLA+: [Converter](../../specs/RenderDecisions.tla) → [ConverterUsesInstalledTool](../../verification/RenderDecisionsCheck.cfg)

## FR-048

Refines [FR-048](../03-requirements/rendering.md#fr-048) via [for_render](../../lib/asciidoctor/latexmath/rendering/engine_command.rb): Check the Tectonic output directory and exact tokens without running a downloader.
Predicate: For a fixed configured Tectonic command, the extension must not append a network policy. This is not an installation or download test.

## FR-049

Refines [FR-049](../03-requirements/rendering.md#fr-049) via [resolve_engine_command](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Compare a local command with competing defaults, then check [normalized flags](../../tests/integration/engine_normalization_no_cache_spec.rb).
Predicate: For a fixed family and attributes the first applicable command wins. No execution result selects another.

## FR-050

Refines [FR-050](../03-requirements/rendering.md#fr-050) via [document_engine_override](../../lib/asciidoctor/latexmath/attribute_resolver.rb): Check prefixed, unprefixed and element commands. The command and family must both affect [cache identity](../../lib/asciidoctor/latexmath/cache/cache_key.rb).
TLA+: [EngineIdentity](../../specs/RenderDecisions.tla) → [KeyMatchesCompatibility](../../verification/RenderDecisionsCheck.cfg)

## FR-051

Refines [FR-051](../03-requirements/rendering.md#fr-051) via [copy_to_target](../../lib/asciidoctor/latexmath/renderer_service.rb): Check old handles and inode replacement after a miss. Distinguish [replacement logging](../../tests/integration/asset_delivery_spec.rb) from hit repair.
TLA+: [Keep](../../specs/ToolRecovery.tla) → [Exact](../../verification/RecoveryOracle.cfg)
