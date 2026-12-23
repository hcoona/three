# Two math entry points, one rendering service

This public Ruby library converts trusted AsciiDoc math to local files.
It is not the Hexo Node renderer. The two have different hosts, input
contracts and delivery tests. Load `asciidoctor-latexmath` to register.
See the [class diagram](../../class-digram-v2.plantuml).

1. [Registration](../../lib/asciidoctor-latexmath.rb) installs a block
   processor and an inline macro processor. Stem aliases share them.
   Asciidoctor's built-in math nodes also reach the same implementation
   through the [HTML5 converter](../../lib/asciidoctor/latexmath/converters/html5.rb).
   It delegates non-math conversion to the host. The statistics
   postprocessor only flushes observations; it is not a math entry point.
2. Each document has a [RendererService](../../lib/asciidoctor/latexmath/renderer_service.rb).
   The resolver makes one request per expression. A document-local
   registry protects live output names. The service chooses bypass or
   locked lookup and delivers the selected file. HTML uses the public
   target, not the temporary file or the cache path.
3. On a miss the fixed pipeline uses a fresh workspace, a remaining-time
   budget and the configured compiler. Only the required conversion
   starts. Converter discovery is local; no alternate is tried after
   execution starts. Process-wide lookup caching and per-document
   accounting have different lifetimes.
4. The installed library has no build-tool dependency. The gemspec and
   [package configuration](../../build/package.rb) obtain a version from
   Git via NBGV. Tests use three separate [qualification cases](../06-acceptance/package.md)
   against the original file, not a source load or a later rebuild.

## Product constraints

These are the [inherited principles and merge/release gates](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/docs/architecture/rendering-and-quality-contract.md),
not a second repository workflow. The imported baseline is
[constitution 3.1.0](https://github.com/hcoona/three/blob/b673ee27aab8553a4ee259bcaca87a197178463c/src/public/lib/asciidoctor-latexmath/.specify/memory/constitution.md).
Keep this contract and its Git revision with any future release review.
The retired quorum, stage-ordering and living-log procedures do not apply.

| Principle | Constraint | What to inspect |
| --- | --- | --- |
| P1 | Only block and inline math. No block macro, tree processor, global AST rewrite or Mathematical. Keep effects within the configured destinations. | [Registration and exclusions](../../tests/processors/processors_contract_spec.rb), both host paths and dependencies. A new entry form requires major-version review. |
| P2 | Document the declared interfaces, failure behavior and tests together. | Compare the [attribute matrix](../../README.md#document-attributes), [contracts](../04-contracts/rendering.md), diagram and actual RSpec results. A changed interface needs an explicit version assessment. |
| P3 | Follow Asciidoctor Diagram over Mathematical for equivalent attributes, precedence and invalidation. Fail early with choices. Reuse tool lookups. | Inspect element overrides, [invalid inputs](../../tests/integration/render_input_spec.rb), cold fallback and warm reuse. |
| P4 | Frozen tools, StandardRB including security checks, 100% passing cases, reproducible gem and deterministic render identity. Sanitize and bound external commands. Prefer fault controls for critical logic. | Check actual examples with no pending cases, the style file set, fixed-epoch rebuild, clock and process tests. Breaking changes require MAJOR, additions MINOR, repairs PATCH. |
| P5 | Deterministic configuration and fixed stages for a pinned toolchain. No shell escape, dynamic stage mutation, retry or command on a hit. Never trust the old output just because it exists. | Check [keys and publication](../05-design/refinement.md), missing-tool controls and the installed consumer. A stage-list change requires a version bump. Inline embedding remains optional and off here. |

For a principle violation, record the ID, reproducer and regression in
the normal issue or review. Cite the principle ID in a test description
when referring to a principle. Do not treat the task audit as an
interface lint. Before merge, review alignment including known gaps;
before release, also check [changes and version classification](../../CHANGELOG.md),
reproducibility, cache behavior, package metadata and upgrade continuity.
Development checks do not authorize or qualify a release.

## Sources

The [upstream record index](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/docs/README.md) retains the
[attributed processor discussion](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/docs/research/processor-selection-input.txt),
research, original design, mixed user material, draft specification,
task record and historical verification at their source. Their
authorship and status do not change. The diagram here describes the
implementation, not the earlier proposed builder hierarchy.
Use the [current requirements](../03-requirements/rendering.md) with
the [interface differences](../04-contracts/rendering.md#limits).
