# Rendering contract

Use the [attribute tables](../../README.md#document-attributes) for
values and defaults. The [requirements](../03-requirements/rendering.md)
are scoped to trusted authors, tools, writable local directories and
a stable environment. Use separate cache, debug and published paths.
An output name supplied by an author can contain path segments, including
`..`. Do not process untrusted input without external isolation.

## Invocation

A block or inline request carries the expression, entry type and resolved
attributes. A block keyword takes precedence over a positional value.
The selected engine family, not a guessed executable basename, determines
which configured command to look up. The element command wins; a prefixed
document value precedes the corresponding unprefixed value. For a nondefault
family, try the two pdflatex settings before the default executable.
An element preamble replaces the document preamble. A nocache option
overrides even local cache=true. Otherwise cache precedes a nocache
setting, then the document default. For retention, a local value takes
precedence over the option, then the document setting. Validate only the
winning value. Empty means enabled. Accept true/yes/on/1 and false/no/off/0
case-insensitively after trimming. Invalid effective switches raise
UnsupportedValueError before any command, file creation or log placeholder.
Retention is independent of cache use.

HTML5 returns an accessible image reference, an error note, or an exception.
Resolve relative imagesdir under the output directory. An explicit
imagesoutdir changes physical placement, not the public URI. Protect
the document's claims before writing. Explicit collisions are errors;
a new automatic basename may use a longer prefix. Unrelated documents
must coordinate their own shared output names.

## Identities

Use SHA-256 hex over compact Ruby JSON arrays in the following order.
Hash content, effective preamble and font size separately after leading
BOM removal. Remove one U+FEFF at the start of the entire value,
never one after a newline. Apply the same rule before writing the
expression and preamble to TeX. Keep the original expression for
accessible metadata. Do not fold distinct Unicode sequences together.

An old entry for marked multiline input can appear valid even for a
subsequent plain expression. The 3.0.1 development version and matching
source fallback separate that cache from 3.0.0 via the existing disk-key
version field. Regenerate images with the document. This does not change
the field list or authorize a release.

- Render: content hash, format, preamble hash, font-size hash, integer
  PNG PPI (otherwise `-`), entry type, engine family, engine argument array.
- Disk: hash the three lines `latexmath-cache-v2`, extension version and
  render digest separated by LF, no trailing LF.
- Automatic target: content hash, preamble hash, font-size hash, entry
  type, engine family, engine argument array and target PPI. Use `-`
  except for nondefault PNG resolution. Use `lm-` with 16, 32 or 64
  digits, then the format extension.

A valid configured command contributes `argv` followed by the normalized
executable and ordered tokens. Explicit paths matter. Exclude generated
paths, converter choice, installed versions, timeouts, stage fingerprints
and placement from cache identity. Pin external tools and invalidate
the cache when they change. Metadata is not a reproducible clock: its
creation time and tool-presence diagnostics can vary. Verify the key,
version 1, required field shapes, timestamp and matching artifact checksum.
See the [serialization source](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/contracts/cache_key.md).

## Commands

Split the configured engine with Shellwords. Remove shell-escape and
enable-write18 switches. Normalize the standard TeX engine flags for
nonstop interaction, halt-on-error, file-line errors and no shell escape.
Replace the output-directory option with a generated directory; Tectonic
uses its own outdir syntax. Pass an argument vector, never a shell pipeline.
The author controls other arguments. This is not validation of arbitrary
executables. Constrain host resources outside the extension.

Use one compiler and, only when needed, one converter. Resolve an explicit
converter or use SVG priority dvisvgm (PDF input), pdf2svg; PNG priority
pdftoppm, magick, gs. Fixed stages not needed for the format pass through
their input. A tool census is diagnostic only. A valid hit skips the
whole pipeline, even if the compiler has disappeared.

## Failure and observation

Validation, name conflicts and missing converter selection raise directly.
A missing compiler at launch, nonzero stage exit or exhausted budget
uses the resolved abort/log policy. A new document is a new request,
never an automatic retry. The timeout spans launch, execution, pipe
drain and any next command. Terminate only the current child: TERM,
up to two seconds of grace, then KILL on Unix; forced termination on
Windows. This is neither descendant management nor a CPU quota.

On nonzero exit preserve the actual invocation and separate streams;
the diagnostic previews each stream up to 500 characters. Direct the
user to the retained extension log or explain how to enable it. The
HTML note is a `pre` with classes `highlight latexmath-error`, role
`note` and `data-latex-error="1"`. Escape ampersands and angle brackets;
separate the six [fields](../03-requirements/rendering.md#fr-046) with
blank lines. Use `<empty>` for empty streams before escaping. Do not
publish raw logs, source or placeholders as CI telemetry.

Default tool availability is reported once per process at first generation.
For each document with successful work the postprocessor emits the fixed
[statistics line](../../README.md#statistics-line) when INFO is enabled.
Large formula timing uses a separate DEBUG line. No invocation counters
or log messages are inputs to cache identity.

## Limits

- The inherited [draft](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/spec.md) is not a new compatibility decision.
  Stock quoted inline text does not reliably supply named attributes
  ([#2646](https://github.com/hcoona/three/issues/2646)). Keep a comma in
  TeX literal. Test supplied inline attributes at the service boundary
  separately; do not claim parsing or a new command syntax. Use the
  documented converter keys rather than assuming every early shorthand.
- Use the tested hidden cache default, not the draft's imagesdir fallback
  ([#2643](https://github.com/hcoona/three/issues/2643)). Invalid timeout
  and policy values raise as in the original specs, not silent fallback.
  Alias notices are latched per document. The initial census probes all
  nine defaults together; explicit path checks can still query the file
  system. SVG selection is reported per detector.
- Source metadata comes from the host expression with outer whitespace
  stripped. These checks do not establish byte-for-byte fidelity before
  host parsing, a conflict warning for another gem, or independent data
  URI handling. The default runner trusts text streams from the configured
  tools. Alternate platforms, engines and their package downloads are
  not exercised by the Linux installed probe.
- The process count is one compiler per rendered miss plus the requested
  converter when applicable, not one process total for a converted image.
  Lock contention, crashes, resource exhaustion and arbitrary file-system
  errors do not have unconditional progress guarantees.
