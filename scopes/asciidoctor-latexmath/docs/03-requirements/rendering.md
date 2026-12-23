# Rendering requirements

Basis: [Three's imported feature specification, clarifications and scenarios](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/spec.md) and [the retained rendering and quality contract](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/docs/architecture/rendering-and-quality-contract.md).
Basis: [Processor boundary](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/contracts/processors.md), [pipeline](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/contracts/renderer_pipeline.md), [key serialization](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/contracts/cache_key.md), [failure handling](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/contracts/error_handling.md) and [statistics](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/contracts/statistics.md).

These are derived descriptions of inherited behavior, not a new human
specification. The original draft, including its user description, remains
at its source. The component retains its local IDs. Keep the original
modalities and [reported differences](../04-contracts/rendering.md#limits)
visible; passing a representative test does not settle them. The
[nonfunctional requirements](quality.md) apply across these operations.

For trusted repositories, convert one document with Asciidoctor, then
convert an equivalent document using the same cache. The second build
must reference the selected files without launching a renderer. Repeat
with a different engine configuration, a missing compiler or a stale
output file. See the [replay cases](../05-design/refinement.md).

### Reserved numbers

FR-005 is included in FR-011. FR-012 is included in FR-010 and FR-011.
FR-015 is included in FR-007, and FR-035 in FR-022. FR-033 (an independent
inline embedding switch) remains deferred, not a delivery claim.

## FR-001

Accept `[latexmath]` blocks and `latexmath:[...]` inline math. With
`:stem: latexmath`, the corresponding stem forms use the same rendering,
cache, failure and statistics paths. No double-colon block macro.

## FR-002

Choose SVG by default, or PDF, SVG or PNG from the element or document.
Reject unsupported formats before creating files. The external stage
plan depends on the selected format, not on installed converters.

## FR-003

Allow pdflatex (default), xelatex, lualatex and tectonic. Resolve family
and configured command separately; do not silently switch on failure.

## FR-004

Identify a required missing tool and a remedy. Report the whole missing
executable even when its path contains spaces. Do not misidentify a
missing working directory as the tool. Distinguish an unavailable
converter from a compiler command that failed to start.

## FR-006

Honor local format, PPI, compiler command, converter, preamble, cache,
cachedir and artifact settings ahead of document defaults. Normalize
the deprecated cache-dir spelling and report its use. The
[attribute table](../../README.md#document-attributes) distinguishes
the names actually consumed. Preserve the declared inline requirement
separately from the host's parsing limitation in
[#2646](https://github.com/hcoona/three/issues/2646).

## FR-007

A nocache option wins over element cache settings, then document cache
settings. Validate the winning setting, not shadowed values.
Disabled means neither read nor write reusable entries.
Keep-artifacts controls diagnostic files independently.

## FR-008

Honor an explicit imagesoutdir. Otherwise resolve the physical image
directory under outdir, to_dir or the document base, in that order.
Create needed parents. Use imagesdir for the HTML reference; moving
the output document must not leave relative images beside the source.

## FR-009

Treat the first positional block value after the style as the target
and the second as the format. A keyword wins. Preserve matching
suffixes. Replace a different known image suffix or append after an
unknown one and warn with both names. Allow trusted relative paths.

## FR-010

Derive automatic stems from the ordered [target fields](../04-contracts/rendering.md#identities).
Share stems across formats at default density, not across distinct
render inputs. Lengthen a new colliding name rather than overwrite.

## FR-011

Key disk entries by the gem version and [render digest](../04-contracts/rendering.md#identities).
Equivalent command tokens must hit, different families or effective
commands must not. A verified hit needs no external command.

## FR-013

Serialize access per key. A hit requires valid metadata and matching
bytes. Publish each file by staged rename. Repair absent, corrupt,
orphaned or malformed entries on successful rendering. On a hit
replace a missing or differing target; reuse matching regular files.

## FR-014

For nonzero exit report the command, status and next step. Identify
the retained log when available; otherwise explain how to retain it.
Keep independent child output streams for the error response.

## FR-016

An element preamble replaces the document preamble, never concatenates
with it. Inject the effective text before the document body and key
on that text. Empty text adds no preamble line.

## FR-017

Do not enable shell escape. Pass executable and argument tokens directly,
remove prohibited switches and enforce the compiler's safe defaults.

## FR-018

Validate PNG density as an integer from 72 through 600, default 300.
Do not apply it to PDF or SVG.

## FR-019

Reject unsupported formats, engines and invalid attributes with a
typed error, the rejected value, supported choices or range and a hint.
Do not count or publish work or invoke the stage failure policy before
there is a valid request. A missing executable is a different error.

## FR-020

Resolve tools locally without network probes. Reuse availability
observations for default command lookup in the process. Never substitute
availability for a successful invocation. See also FR-031.

## FR-021

With retention, keep source and log plus the successful PDF and any
converted image. Keep only generated source and log on failure,
including missing converters. Preserve prior readers by atomic
replacement. Use the element directory, then the document directory
setting, then the artifacts subdirectory of the effective cache root,
even on bypass. Do not enable retention by default.

## FR-022

Emit at most one INFO statistics line per document with successful
activity. Report renders, hits and rounded average milliseconds in
[fixed order](../../README.md#statistics-line); no activity means no line.
Do not count failed attempts as renders.

## FR-023

Each expression has one monotonic wall-clock budget across compiler,
conversion and pipe completion. Do not renew it at a stage boundary.
On expiry stop the current child, not its descendants. Report timeout,
elapsed time and zero remaining; apply the selected failure policy.

## FR-024

Emit a physical image reference for inline math in HTML. Do not
introduce a separate embedding policy.

## FR-025

No tree processor, document sweep or Mathematical dependency.
The two entry forms must work without loading that gem.

## FR-026

Before integrating a behavior fix, review the triggering failing
example on prior behavior and the passing result on the change. Cite
the triggering revision or spec digest and evidence in the change.
The advisory identifier audit cannot establish this ordering.

## FR-027

Keep the README interface matrix, defaults, values, examples,
precedence, architecture and class diagram aligned with the actual
extension. Disclose discrepancies rather than promising untested support.

## FR-028

Allow multiple output formats in one document without cross-format
reuse of cache entries or overwriting an earlier live reference.

## FR-029

Remove only one initial BOM for identity. Preserve an interior U+FEFF
even at a later line start. Do not normalize equivalent-looking
code points together. Warm lookup must reproduce their selected assets.

## FR-030

Missing-tool diagnostics should include a separate `hint:` line with
an installation, configuration or alternate format suggestion.

## FR-031

The process should report default tool availability once, in fixed
order, with no versions. A summary does not authorize a stage change.

## FR-032

For formulas exceeding 3,000 input bytes, log DEBUG timing on render
and hit: first eight content hash digits, byte count and milliseconds.
Keep these records separate from document statistics.

## FR-034

Allow a positive integer timeout in seconds per element or document.
Default to 120 for an omitted value. Reject malformed or nonpositive
settings before rendering.

## FR-036

Trust authors, configured commands and paths. A caller processing
untrusted documents must disable or externally isolate this extension.
Explicit relative basenames can traverse directories; generated ones
must not. Disabling shell escape does not create a sandbox.

## FR-037

Resolve cachedir from the element, the document, then the hidden
`.asciidoctor/latexmath` directory under the output root. Retain the
tested default even with imagesdir. The draft and an old README row
describe an additional fallback; see
[#2643](https://github.com/hcoona/three/issues/2643).

## FR-038

Render serially without an internal job scheduler. Warn and ignore
the reserved latexmath-jobs setting. Never dynamically alter the stage
order to work around a missing tool.

## FR-039

No automatic eviction or periodic cache scan. A caller may explicitly
delete the cache to force regeneration.

## FR-040

Within one document, reject incompatible claims on the same explicit
output before writing. Include existing and incoming locations and a
remedy. Account for aliases and previously published automatic names.
Repeated equivalent claims are not conflicts.

## FR-041

Give integration examples isolated temporary paths, restore scoped
environment and runner changes, and require no personal home or cache.
Do not overwrite the checkout's images or leave test results there.
Cache and lock examples must not use a shared absolute directory.

## FR-042

Keep performance observations exploratory. For a fresh baseline measure
at least 30 small formulas (at most 120 UTF-8 bytes each), cold SVG
and PNG and warm overhead, following the draft's escalation procedure.
Do not infer real-tool latency from the controlled suite.

## FR-043

Include an image alt, math role and original math in accessible HTML.
A supplied alt wins without replacing the original source metadata.
Apply this to blocks and inline images across formats.

## FR-044

No fixed formula limit. Reuse by direct lookup, not a directory scan.
Run one fixed pipeline per miss, none per hit, with no retries or
retained array of binary outputs. Count compiler and converter commands
separately when measuring processes.

## FR-045

For stage failure, abort raises immediately. Log (default) records an
error, emits a placeholder and continues the document. Honor the
element before the document. Never cache a failed render.

## FR-046

Emit an escaped error note with six ordered sections: error, command,
stdout, stderr, AsciiDoc and generated LaTeX. For nonzero child exit
do not truncate or merge the streams in the placeholder.

## FR-047

Prefer dvisvgm with PDF input, then pdf2svg on absence. Report selection
or missing status. Once selected, do not retry with the other converter
on failure. Include the selected tool in exit diagnostics.

## FR-048

Leave optional Tectonic package downloads to the engine and host
policy. Neither downloads nor installed versions are cache inputs.
An offline build must prewarm externally or use another engine.

## FR-049

Resolve pdflatex from the element, prefixed document command,
unprefixed command or default, in that order. Apply the effective
[argument rules](../04-contracts/rendering.md#commands).

## FR-050

For another family, prefer its element command and corresponding
prefixed and unprefixed document values. Then consider the two
pdflatex settings, then the selected executable. Normalize by executable.

## FR-051

On a miss, including bypass, atomically replace an existing output
without hashing the old contents or treating it as a hit. Report the
replacement at DEBUG. Check same-document claims first.
