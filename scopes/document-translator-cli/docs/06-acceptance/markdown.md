# Markdown acceptance

## DOC-002

Refines [DOC-002](../03-requirements/markdown.md#doc-002) via [Patch](../../src/MarkdownSourcePatcher.cs): apply validated source ranges to the original bytes; publication is a separate DOC-001 step. The [parser version](../../../../repo/build/dotnet/cli/Directory.Packages.props) and [pipeline](../../src/MarkdownParserFactory.cs) determine which ranges reach the [extractor](../../src/MarkdownSegmentExtractor.cs).

Predicate: Compare ordered translation requests, complete bytes and diagnostics for a fixed input and deterministic translation. No service ordering is implied.

Follow the [requirements](../03-requirements/markdown.md) and
[offline suite](../../tests/Hcoona.DocumentTranslatorCli.Tests/MarkdownGoldenFixtureTests.cs).
Use the [command cases](cli.md#doc-001) for whole-document behavior.

### Expected results

1. A valid `.md`, `.MD`, `.markdown`, or `.MarkDown` input with default settings
   uses Markdown-aware translation and writes a valid translated Markdown output.
2. Extension routing is based on the final input path segment only.
3. A supported non-Markdown input with default settings continues to use the
   legacy document translation path.
4. `--markdown-mode aware` succeeds only for `.md` and `.markdown` inputs.
5. `--markdown-mode legacy` bypasses Markdown-aware translation, bypasses the
   baseline extension allowlist for Markdown extensions, preserves the original
   input file name, and uses content type `text/plain`.
6. `DOCUMENT_TRANSLATOR_MARKDOWN_MODE` provides the same values as the command
   line option, with command-line values taking precedence.
7. Invalid Markdown mode values fail validation before translation.
8. Headings, paragraphs, list prose, block quote prose, table cell prose, link
   text, image alt text, and footnote body prose are translated when they are
   emitted by the frozen parser as text nodes in approved containers.
9. Code fences, indented code blocks, inline code, URLs, link destinations,
   image destinations, reference definitions, front matter, raw HTML, task
   markers, table structure, and footnote identifiers remain unchanged.
10. Markdown parse, reconstruction, and structural validation failures cause a
    non-zero exit and no final output file.
11. The output overwrite behavior still requires `--force` when the output file
    already exists.
12. The output path must still differ from the input path.
13. Invalid UTF-8 input causes a non-zero exit before translation.
14. Leading `{` JSON front matter causes a non-zero exit before translation,
    while MDX/JSX-looking text, explicit `import` and `export` line cases,
    directives, custom admonitions, TOML-looking front matter, and shortcut or
    collapsed reference links are not rejected solely because those patterns
    appear.
15. Segment and batched request sizes over 50,000 Unicode scalar values cause a
    non-zero exit before translation.
16. Missing endpoint, invalid endpoint, missing target language, missing API key
    for API key authentication, unsupported authentication mode, and service
    errors keep the baseline behavior and do not print secrets.

### Required test coverage

Automated tests must use deterministic fake translators for normal CI. Live
Azure tests, if any are added later, must be opt-in and excluded from normal CI.

The required fake text translator contract is:

1. For segment index `n`, return the marker `TRANSLATED[n]` followed by one
   ASCII space and then the original segment text.
2. Return exactly one result for each input segment in order.

Golden tests check the text sent to the translator as well as the complete
output bytes. A later validation failure cannot retract an earlier request.
Keep inline code out of the request even when its opening backtick follows
an escaped backtick. A line that starts but does not close a quoted title
must not swallow the preceding reference definition: translate the prose
and visible link text, not the reference label or destination.

Negative tests compare stable error categories and must not assert full
source or translated document content in diagnostics.

At minimum, tests must cover:

1. Markdown mode resolution from command line, environment variables, and
   defaults.
2. Extension routing for lowercase, uppercase, and mixed-case `.md` and
   `.markdown` final path extensions, plus non-Markdown files.
3. Legacy override behavior for Markdown files, including validator bypass,
   original file name preservation, and `text/plain` content type.
4. Parser failures, invalid UTF-8, and the retained leading `{` JSON-front-matter
   guard; MDX/JSX-looking text, explicit `import` and `export` line cases,
   directives, custom admonitions, TOML-looking front matter, and
   shortcut/collapsed reference links must parse successfully when Markdig accepts
   them.
5. Golden-file output for headings, paragraphs, lists, block quotes, tables,
   links, images, code fences, inline code, front matter, raw HTML, task lists,
   footnotes, reference links, paths, CLI flags, environment variables, and
   template-looking prose to confirm Machine Token Patterns are not specially
   protected.
6. Byte-for-byte preservation of protected regions.
7. Structural validation for table shape, link destinations, reference
   definitions, block ordering, nesting, code fences, front matter, raw HTML,
   task markers, and footnote identifiers.
8. Text translation backend request construction for URI path, query
   parameters, JSON body, content type, API key header, Entra ID bearer token,
   target language, and request batching limits.
9. Shortcut and collapsed reference links are not rejected solely because of their
   reference syntax.
10. Single extracted segments over 50,000 Unicode scalar values fail before
    translation.
11. Batched requests over 50,000 Unicode scalar values fail before translation.
12. Atomic write behavior for success, validation failure, service failure, file
    I/O failure, and cancellation.
13. UTF-8 without byte order mark, UTF-8 with byte order mark, LF, CRLF, mixed
    line endings, final newline, and no-final-newline cases.
14. Backward-compatible behavior for existing non-Markdown supported formats.
15. Protected-only Markdown files with zero extracted segments skip text
    translation, pass validation, and write byte-for-byte original content.
