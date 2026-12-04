# Phase 1 Data Model – asciidoctor-latexmath

Generated: 2025-10-02
Spec: ./spec.md
Research: ./research.md

## Overview
The extension transforms latexmath block / inline expressions into rendered assets (SVG/PDF/PNG) through a deterministic multi-stage pipeline while enforcing attribute precedence and caching invariants.

## Entities
### 1. MathExpression
- Source: Raw LaTeX snippet captured from block `[latexmath]` or inline `latexmath:[...]`.
- Attributes: `content`, `entry_type` (`:block|:inline`), `target_basename?`, `element_attrs`, `options` (parsed option flags), `location` (file + line for diagnostics).
- Invariants:
  - `content` non-empty after trimming.
  - `entry_type` determines default delimiters ($$...$$ for block; $...$ for inline) used only within rendering stage (not stored in cache key separately).

### 2. RenderRequest
Wraps a MathExpression with resolved configuration.
- Fields include the configured command string `engine` and its selected
  `engine_family` (`:pdflatex|:xelatex|:lualatex|:tectonic`), along with the
  expression, format, preamble, font size, PPI, and cache controls.
- Derived values include the content, preamble, and font-size hashes and the
  normalized command represented by `engine_command`.
- Invariants:
  - If `format == :png` then `ppi` present & 72 ≤ ppi ≤ 600.
  - `timeout_secs` > 0 integer.
  - `nocache?` true implies cache read & write skipped.

### 3. EngineCommand

Represents the configured executable and ordered effective arguments. Cache
identity uses the same normalized tokens as the renderer before the renderer
adds the generated output directory and source path. Stage order is specified
by the [pipeline contract](contracts/renderer_pipeline.md).

### 4. CacheEntry
- Fields include the artifact path, format, content and preamble hashes, font size,
  configured command, PPI, entry type, tool presence, creation time, checksum,
  and size.
- Invariants:
  - `checksum` matches current file before treating as hit.
  - The full key selects a compatible request. Artifact bytes must match the
    recorded checksum before reuse.

### 5. ToolchainRecord
- Fields are the availability flag, executable path or diagnostic command, and
  identifier.
- Invariants: If a tool is required for chosen format but `available=false` → build aborts early.

### 6. Renderer (Interface `IRenderer`)
- Methods: `#name`, `#signature_fragment`, `#render(tmp_dir, ctx) -> RendererResult`.
- `RendererResult`: `{ output_path:, format:, intermediate?: bool }`.
- Implementations: `PdflatexRenderer`, `PdfToSvgRenderer`, `PdfToPngRenderer` (with specific tool strategy classes: `DvisvgmAdapter`, `Pdf2SvgAdapter`, `PdftoppmAdapter`, `MagickAdapter`, `GhostscriptAdapter`).

### 7. DiskCache
- Methods: `#fetch(key_digest) -> CacheEntry?`, `#store(key_digest, CacheEntry)`, `#with_lock(key_digest){}`.
- Invariants: All writes atomic: temp file creation + rename; lock optional (advisory) for large renders.

### 8. ConflictRegistry
- Purpose: Track explicit target basenames per (format) to detect conflicts (FR-040).
- Methods: `#register!(basename, signature_digest, location)` raising `ConflictError` on mismatch.

## Relationships
- MathExpression → (1) RenderRequest
- RenderRequest → (1) EngineCommand
- RenderRequest and EngineCommand → cache key under FR-011
- Cache key → CacheEntry (0..1)
- ToolchainRecord selects an available converter for the format
- ConflictRegistry consulted before writing final artifact

## Cache Key Composition (Ordered for hashing)
Use FR-011 and the [cache key contract](contracts/cache_key.md) for the ordered
render identity and disk-key serialization. FR-010 defines the related automatic
target stem.

## Attribute Precedence (Highest → Lowest)
1. Element named attributes (e.g., `format=png`)
2. Element options flags (`%nocache`, `options="keep-artifacts"`)
3. Deprecated aliases (accepted then normalized, log once)
4. Document-level attributes (e.g., `:latexmath-format:`)
5. Hardcoded defaults (format=svg, cache=true, ppi=300 (png), timeout=120)

## Error Conditions & Exceptions
| Condition | Exception | Message Elements |
|-----------|-----------|------------------|
| Unsupported format | `UnsupportedFormatError` | requested, supported list |
| Missing required tool | `MissingToolError` | tool id, attempted path(s), hint |
| Target basename conflict | `TargetConflictError` | basename, first location, second location |
| Timeout | `RenderTimeoutError` | stage, timeout, command line |
| PPI out of range | `InvalidAttributeError` | provided value, allowed range |
| Invalid timeout value | `InvalidAttributeError` | provided value, expected integer > 0 |
| Engine command not executable | `MissingToolError` | engine name, PATH search summary |

## State Transitions (Simplified)
`Unprocessed` → (Resolve attributes) → `RequestBuilt` → (Cache hit?) → `Finalized`
- On cache miss: `RequestBuilt` → (Pipeline stages sequential) → `RenderedStages` → (Store Cache) → `Finalized`
- On error: any stage → `Failed` (with diagnostic artifact retention if keep-artifacts)

## Non-Goals (Explicit)
- No dynamic pipeline fallback ordering.
- No inline base64 embedding logic beyond core Asciidoctor data-uri integration.
- No auto cleanup / eviction of cache entries.

## Validation Rules (Representative)
- R1: Two identical MathExpression objects MUST produce identical cache key given same attributes.
- R2: Changing preamble text MUST change cache key.
- R3: Changing `ppi` affects key only when format=png.
- R4: Changing the selected engine family or normalized configured command MUST
  select a different cache entry. Installed tool version changes have no effect
  on the key unless the configured invocation also changes.
- R5: ConflictRegistry MUST raise when different signatures map to same explicit basename.

## Future Extensibility Hooks
- Add `Renderer` stage for SVG optimization (minification) after PdfToSvgRenderer.
- The reserved `:latexmath-jobs:` attribute remains governed by FR-038.

## Traceability Mapping
| Spec FR | Entity / Section | Notes |
|---------|------------------|-------|
| FR-001 | MathExpression.entry_type | Block & inline only |
| FR-003 | RenderRequest.engine | Engine enumeration |
| FR-011 | Cache Key Composition | All listed fields included |
| FR-013 | DiskCache atomic semantics | Temp + rename + optional lock |
| FR-018 | RenderRequest.ppi validation | Range enforced at build |
| FR-023 | Timeout exceptions | RenderTimeoutError |
| FR-040 | ConflictRegistry | Pre-write registration |

