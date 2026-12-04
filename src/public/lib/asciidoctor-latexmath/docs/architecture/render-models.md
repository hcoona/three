<!--
SPDX-FileCopyrightText: 2026 Shuai Zhang
SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception
-->

# Rendering design models

The #79 implementation partitions by selected engine family and normalized
configured command. The product contract is specified by FR-010, FR-011,
FR-013, and P5. [Requirements][requirements] · [Rendering contract][rendering-contract]

## Layers and implementation boundaries

The model keeps deterministic decisions as pure operators and uses transitions
for publication and concurrency. [Formal modeling guidance][engineering]

| Layer             | Model and scope                                                                                                                                                                                                                                                               | Ruby boundary                                                                  |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| Render decisions  | [RenderDecisions](models/RenderDecisions.tla) and its [finite checker](models/RenderDecisionsCheck.tla) compare key equality with an independent compatibility predicate. They check target stems, FR-007 precedence, fixed external stage plans, and converter availability. | [AttributeResolver][attributes], [CacheKey][key], and [ToolDetector][detector] |
| Cache protocol    | [CacheProtocol](models/CacheProtocol.tla) shares the key projection and explores lock acquisition, hit or render, separate artifact and metadata publication, interruption, and later lookup. It checks artifact and metadata compatibility at the read boundary.             | [DiskCache][disk-cache] and the locked lookup in [RendererService][renderer]   |
| Output projection | [OutputProjection](models/OutputProjection.tla) consumes the key and stem projections. It compares the selected cache artifact with the committed file at each live reference.                                                                                                | Target naming and materialization in [RendererService][renderer]               |

The deterministic layer uses representative values for normalized content,
preamble, font size, format, PPI, and configured commands. Installed tool
versions vary independently of command tokens. Tool availability covers every
subset of five built-in converters and one explicit custom tool.

The protocol starts with one empty cache and three one-attempt clients on the
same formula. Clients 1 and 3 share a configuration. Client 2 changes either the
engine family or the command within that family. Symbolic artifacts represent
distinguishable bytes. The model assumes exclusive per-key locks and atomic
replacement of an individual file. It explores lock failure, damage to an
unlocked artifact, malformed metadata whose checksum still matches, and
interruption between artifact and metadata publication.
The invariants check safety within these bounds. The witness configurations
establish reachability for selected successful executions.

The output model assumes the selected artifact remains stable while it is
materialized. It covers either two live references in a document or three
sequential builds that share one explicit target. The mixed-name configurations
give an automatic stem and an explicit target the same first path. They check
that a new automatic stem moves to a longer prefix and that an explicit target
which arrives second fails before publishing. Output names and bytes are
abstract identities.

## Running the checks

From the repository root, choose a configuration and its module from the table.
The command uses the locked TLC launcher. [TLA+ workspace guide][toolchain]

The [registered Ruby verification preset][verification] runs these configurations
as required checks when their model inputs change. The runner requires a complete
result or the declared invariant violation for each configuration.

```bash
model_dir=src/public/lib/asciidoctor-latexmath/docs/architecture/models
mise run tla:tlc -- -workers 1 -fp 0 \
  -config "$model_dir/CacheProtocolEngine.cfg" "$model_dir/CacheProtocol.tla"
```

TLC 2.19 from `tla2tools` v1.7.4 produced the following results. State counts for
passing configurations are distinct reachable states. Counterexample and witness
configurations exit nonzero with the named violation. The witness configurations
intentionally assert that the demonstrated behavior is unreachable.

| Module                 | Configuration                                                                                       | Result                                                                                               |
| ---------------------- | --------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `RenderDecisionsCheck` | [RenderDecisionsCheck.cfg](models/RenderDecisionsCheck.cfg)                                         | Pass over 721 states                                                                                 |
| `RenderDecisionsCheck` | [MissingConverterCounterexample.cfg](models/MissingConverterCounterexample.cfg)                     | `ConverterUsesInstalledTool` rejects reporting missing `dvisvgm` as present                          |
| `RenderDecisionsCheck` | [CacheOptionCounterexample.cfg](models/CacheOptionCounterexample.cfg)                               | `CacheOptionPrecedence` rejects placing `cache=true` above `%nocache`                                |
| `CacheProtocol`        | [CacheProtocolEngine.cfg](models/CacheProtocolEngine.cfg)                                           | Pass over 1860 states with an engine-family change                                                   |
| `CacheProtocol`        | [CacheProtocolCommandOverride.cfg](models/CacheProtocolCommandOverride.cfg)                         | Pass over 1860 states with a same-family command change                                              |
| `CacheProtocol`        | [CacheProtocolBypass.cfg](models/CacheProtocolBypass.cfg)                                           | Pass over 620 states with one client bypassing the cache                                             |
| `CacheProtocol`        | [CacheProtocolShared.cfg](models/CacheProtocolShared.cfg)                                           | Pass over 2697 states for the historical shared-identity safety rules                                |
| `CacheProtocol`        | [CrossEngineReuseCounterexample.cfg](models/CrossEngineReuseCounterexample.cfg)                     | `HitUsesConfiguredEngine` rejects a `xelatex` hit on a `pdflatex` artifact under shared keys         |
| `CacheProtocol`        | [CrossCommandReuseCounterexample.cfg](models/CrossCommandReuseCounterexample.cfg)                   | `HitUsesConfiguredEngine` rejects using an artifact from a different command under family-only keys  |
| `CacheProtocol`        | [UnverifiedEntryCounterexample.cfg](models/UnverifiedEntryCounterexample.cfg)                       | `HitRequiresCompleteEntry` rejects reusing bytes without matching metadata                           |
| `CacheProtocol`        | [MalformedMetadataCounterexample.cfg](models/MalformedMetadataCounterexample.cfg)                   | `HitRequiresCompleteEntry` rejects a hit when the checksum matches but metadata is malformed         |
| `CacheProtocol`        | [MalformedMetadataRepairWitness.cfg](models/MalformedMetadataRepairWitness.cfg)                     | `NeverRepairsMalformedMetadata` is violated when a later client repairs a malformed record           |
| `CacheProtocol`        | [OrphanRecoveryWitness.cfg](models/OrphanRecoveryWitness.cfg)                                       | `NeverRepairsOrphan` is violated when the next client rerenders an interrupted write                 |
| `CacheProtocol`        | [SameEngineHitWitness.cfg](models/SameEngineHitWitness.cfg)                                         | `NeverHits` is violated when matching configurations reuse a complete entry                          |
| `OutputProjection`     | [OutputProjection.cfg](models/OutputProjection.cfg)                                                 | Pass over four states when sequential builds materialize the selected artifact                       |
| `OutputProjection`     | [OutputProjectionDistinctTargets.cfg](models/OutputProjectionDistinctTargets.cfg)                   | Pass over three states when live engine variants use distinct targets                                |
| `OutputProjection`     | [ExplicitFirstTargets.cfg](models/ExplicitFirstTargets.cfg)                                         | Pass over three states when the automatic target uses a longer prefix                                |
| `OutputProjection`     | [AutomaticFirstTargets.cfg](models/AutomaticFirstTargets.cfg)                                       | Pass over three states when a later explicit claim fails before writing                              |
| `OutputProjection`     | [StaleOutputCounterexample.cfg](models/StaleOutputCounterexample.cfg)                               | `OutputMatchesSelection` rejects keeping B's bytes after the second A in a preamble A, B, A sequence |
| `OutputProjection`     | [EnginePartitionStaleOutputCounterexample.cfg](models/EnginePartitionStaleOutputCounterexample.cfg) | `OutputMatchesSelection` rejects the same publication policy even with the adopted engine keys       |
| `OutputProjection`     | [AutomaticTargetCollisionCounterexample.cfg](models/AutomaticTargetCollisionCounterexample.cfg)     | `OutputMatchesSelection` rejects one automatic target for two live preamble variants                 |
| `OutputProjection`     | [MixedTargetCollisionCounterexample.cfg](models/MixedTargetCollisionCounterexample.cfg)             | `OutputMatchesSelection` rejects letting an automatic target overwrite a live explicit target        |

## Runtime regression evidence

The Ruby regressions use the real Asciidoctor extension, temporary cache and
output directories, and controlled compiler or converter substitutes. They
compare the commands and the bytes at the references returned by conversion.
They exercise these model boundaries directly:

- Engine and command changes select separate artifacts. Repeating a normalized
  configuration hits without spawning. An old engine-agnostic entry is cold.
  [Engine cache regressions][engine-tests]
- In an A, B, A sequence to the same explicit path, the last request selects and
  materializes A without spawning. An identical existing target is reused.
  Automatic names keep simultaneous render variants separate while default
  resolutions retain the common stem across formats.
  [Engine cache regressions][engine-tests] · [Format regressions][format-tests]
- Both orders of a mixed target claim preserve earlier references. A matching
  artifact with malformed metadata is regenerated and the next lookup is a hit.
  [Engine cache regressions][engine-tests] · [Cache metadata regressions][cache-tests]
- The cold converter probe returns an installed fallback or raises an actionable
  error. `%nocache` wins over `cache=true`.
  [Converter regressions][tool-tests] · [Cache bypass regressions][bypass-tests]

The regressions on the implementation exercise boundary traces with controlled
tools. Atomic rename, the lock, and fault interleavings are modeled under the
finite assumptions above.

[engineering]: ../../../../../../docs/engineering/engineering-principles.md#formal-modeling-and-implementation-alignment
[toolchain]: ../../../../../../docs/engineering/workspaces.md#tla
[verification]: ../../../../../private/app/workflow-delivery/Repository/verification-presets/ruby/latexmath-verification-v1.json
[requirements]: ../../specs/001-asciidoctor-latexmath-asciidoctor/spec.md
[rendering-contract]: rendering-and-quality-contract.md
[attributes]: ../../lib/asciidoctor/latexmath/attribute_resolver.rb
[key]: ../../lib/asciidoctor/latexmath/cache/cache_key.rb
[detector]: ../../lib/asciidoctor/latexmath/rendering/tool_detector.rb
[disk-cache]: ../../lib/asciidoctor/latexmath/cache/disk_cache.rb
[renderer]: ../../lib/asciidoctor/latexmath/renderer_service.rb
[engine-tests]: ../../spec/integration/engine_cache_spec.rb
[cache-tests]: ../../spec/cache/disk_cache_behavior_spec.rb
[format-tests]: ../../spec/integration/mixed_formats_spec.rb
[tool-tests]: ../../spec/rendering/tool_detector_spec.rb
[bypass-tests]: ../../spec/integration/nocache_png_spec.rb
