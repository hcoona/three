# asciidoctor-latexmath

Offline `latexmath` rendering for Asciidoctor documents powered by your local LaTeX toolchain.

## Table of Contents

- [asciidoctor-latexmath](#asciidoctor-latexmath)
    - [Table of Contents](#table-of-contents)
    - [Overview](#overview)
    - [Features](#features)
    - [Security Note](#security-note)
    - [How It Works](#how-it-works)
    - [Output Formats](#output-formats)
    - [Prerequisites](#prerequisites)
    - [Installation](#installation)
        - [Using RubyGems](#using-rubygems)
        - [Using Bundler](#using-bundler)
        - [From Source](#from-source)
    - [Quick Start](#quick-start)
    - [Document Attributes](#document-attributes)
        - [Document-level configuration](#document-level-configuration)
            - [Font size control](#font-size-control)
        - [Element attributes \& options](#element-attributes--options)
    - [Caching](#caching)
    - [Why asciidoctor-latexmath?](#why-asciidoctor-latexmath)
    - [Accessibility \& Semantics](#accessibility--semantics)
    - [Statistics Line](#statistics-line)
    - [Troubleshooting](#troubleshooting)
    - [Contributing](#contributing)
    - [Changelog](#changelog)
    - [Author](#author)
    - [License](#license)

## Overview

`asciidoctor-latexmath` is an Asciidoctor extension that renders `latexmath` blocks and inline macros into static images. It leverages the LaTeX toolchain already installed on your system so you can produce consistent formulas in environments where MathJax or similar browser-side renderers are not an option.

## Features

- **Offline-first rendering** – no external services or JavaScript runtime required.
- **LaTeX fidelity** – relies on the same `pdflatex`, `xelatex`, or `lualatex` tooling used for high-quality print workflows.
- **Multiple output formats** – generate PDF, SVG, or PNG assets to match your target backend.
- **Drop-in integration** – register the extension once and keep authoring with the familiar `latexmath` syntax.
- **Intelligent caching** – reuse previously rendered block and inline formulas; cache hits skip the LaTeX toolchain entirely.

## Security Note

This extension assumes a trusted documentation source (a version-controlled repository you control). Explicit output basenames (first positional block attribute) may include relative path segments including `..` and can therefore write outside the images directory intentionally. If you process untrusted or user-supplied AsciiDoc:

1. Disable `asciidoctor-latexmath` for that pipeline; OR
2. Run in a container, chroot, or sandbox restricting filesystem writes.

Shell escape is never enabled. The cache key includes the selected engine family and its normalized configured command. Installed tool versions and converter selection do not enter the key. Pin the toolchain and invalidate the cache when changing its installed versions if you need identical output across environments.

## How It Works

1. The extension intercepts `latexmath` blocks and inline macros during the Asciidoctor conversion pipeline.
2. The captured TeX snippet is compiled with your preferred LaTeX engine (`pdflatex`, `xelatex`, `lualatex`, or `tectonic`) into a minimal standalone document.
3. The resulting PDF is post-processed into the requested target format (PDF/SVG/PNG).
4. The rendered asset is embedded back into the document output so it behaves like any other image.

The extension runs local commands. Tectonic can download packages; prewarm its cache or choose a local TeX distribution for offline builds.

## Output Formats

| Format | Description                                                          | Typical Use Cases                       |
| ------ | -------------------------------------------------------------------- | --------------------------------------- |
| `pdf`  | Keeps the raw LaTeX PDF output for backends that accept vector PDFs. | Asciidoctor PDF, print-ready workflows  |
| `svg`  | Converts the PDF to scalable vector graphics.                        | Responsive HTML output, retina displays |
| `png`  | Rasterizes the PDF into a bitmap image.                              | Legacy HTML pipelines, slide decks      |

## Prerequisites

Make sure the following tools are available on your system `PATH` before enabling the extension:

- **Ruby 3.2+** and **Asciidoctor 2.x**
- A LaTeX engine such as **`pdflatex`**, **`xelatex`**, **`lualatex`**, or **`tectonic`** (provided by TeX Live, MiKTeX, MacTeX, etc.)
- The LaTeX `standalone` class with preview support (on Debian/Ubuntu, install `texlive-latex-extra`)
- For SVG, install `dvisvgm` with PDF support or `pdf2svg`. With Ghostscript 10.01 or newer, `dvisvgm` needs `mutool` (provided by `mupdf-tools` on Debian/Ubuntu).
- For PNG, install `pdftoppm`, ImageMagick, or Ghostscript.
- Computer Modern fonts (usually bundled with the TeX distribution)

You can verify `pdflatex` availability with:

```bash
pdflatex --version
```

Swap in another engine if that is your default workflow—for example, `xelatex --version` or `tectonic --help`.

## Installation

### Using RubyGems

```bash
gem install asciidoctor-latexmath
```

### Using Bundler

```ruby
gem 'asciidoctor-latexmath'
```

Run `bundle install` to make the extension available to your project.

With Ruby 4 and Asciidoctor 2.0.26, also add `gem 'logger'` to the Gemfile
before running `bundle install`.

### From Source

For this development branch use a standalone clone with full Git history. Install the development bundle from the gem directory:

```bash
git clone --branch migration/template-default https://github.com/hcoona/three.git
cd three/scopes/asciidoctor-latexmath
bundle install
```

Then require the extension via a relative path (see [Quick Start](#quick-start)).

## Quick Start

Render a document with offline `latexmath` support:

```bash
asciidoctor -r asciidoctor-latexmath -a latexmath-format=svg sample.adoc
```

Select a different engine with `latexmath-engine`. For example, to build with `tectonic`:

```bash
asciidoctor -r asciidoctor-latexmath -a latexmath-engine=tectonic -a latexmath-format=svg sample.adoc
```

During development, load the registration file directly from the gem directory. The full sample also needs its named fonts and packages and an appropriate engine:

```bash
bundle exec asciidoctor -r ./lib/asciidoctor-latexmath.rb -a latexmath-format=svg examples/block_svg.adoc
```

Sample AsciiDoc snippet:

```adoc
The famous mass-energy equivalence equation is shown below.

[latexmath]
++++
E = mc^2
++++

Einstein also described spacetime curvature with the inline latexmath:[E_{\mu\nu} = 8 \pi T_{\mu\nu}] variant.
```

The extension replaces both expressions with rendered images that match the format specified in `latexmath-format`.

## Document Attributes

### Document-level configuration

| Attribute                         | Aliases / CLI                                          | Description                                                                                                                                          | Values                                                          | Default                                  |
| --------------------------------- | ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- | ---------------------------------------- |
| `stem`                            | `-a stem=latexmath`                                    | Enables global stem support so bare `stem:[...]` calls delegate to this extension.                                                                   | `latexmath`, `tex`                                              | _(not set)_                              |
| `latexmath-format`                | `-a latexmath-format=svg`                              | Desired output format for every rendered asset.                                                                                                      | `svg`, `pdf`, `png`                                             | `svg`                                    |
| `latexmath-preamble`              | `-a latexmath-preamble=...`                            | Additional LaTeX preamble injected before `\begin{document}`. Per-expression `preamble=` overrides the document value.                               | Raw LaTeX                                                       | _(empty)_                                |
| `latexmath-fontsize`              | `-a latexmath-fontsize=12pt`                           | Appends a font-size option to the standalone `\documentclass`. Expressions can override with `fontsize=`.                                            | Values ending with `pt` (e.g., `10pt`, `12pt`)                  | `12pt`                                   |
| `latexmath-ppi`                   | `-a latexmath-ppi=300`                                 | Pixels-per-inch for PNG renders. Ignored for SVG/PDF.                                                                                                | Integer 72–600                                                  | `300`                                    |
| `latexmath-timeout`               | `-a latexmath-timeout=120`                             | Maximum wall-clock time (seconds) each expression may consume before the renderer aborts and raises/places a placeholder.                            | Positive integer                                                | `120`                                    |
| `latexmath-cache`                 | `-a latexmath-cache=false`                             | Toggle the on-disk cache. `false` forces regeneration without persisting results.                                                                    | `true`, `false`                                                 | `true`                                   |
| `latexmath-cachedir`              | `-a latexmath-cachedir=build/.cache/latexmath`         | Cache location precedence: element `cachedir=` → `:latexmath-cachedir:` → `<outdir>/.asciidoctor/latexmath`. | Path                                                            | `<outdir>/.asciidoctor/latexmath`        |
| `latexmath-keep-artifacts`        | `-a latexmath-keep-artifacts=true`                     | Retain intermediate `.tex`, `.log`, and PDF files for debugging.                                                                                     | `true`, `false`                                                 | `false`                                  |
| `latexmath-artifacts-dir` / `latexmath-artifactsdir` | `-a latexmath-artifacts-dir=debug` | Directory for retained files, including when bypassing the cache. | Path | `<cachedir>/artifacts` |
| `imagesdir` | `-a imagesdir=img` | Image references and, by default, files relative to the output directory. | Directory | Output directory |
| `imagesoutdir` | `-a imagesoutdir=build/img` | Override the physical destination only. | Directory | Derived from imagesdir |
| `outdir` | `-a outdir=build` | Root for relative image and cache paths. | Directory | Asciidoctor output or document directory |
| `latexmath-jobs` | `-a latexmath-jobs=2` | Reserved; emits a warning and has no effect. | Ignored | Serial |
| `latexmath-engine` | `-a latexmath-engine=xelatex` | Select the compiler family. | `pdflatex`, `xelatex`, `lualatex`, `tectonic` | `pdflatex` |
| `latexmath-pdflatex` / `pdflatex` | `-a pdflatex=pdflatex` | Command for pdflatex; also a fallback for the other families. | Command string | `pdflatex` |
| `latexmath-xelatex`, `latexmath-lualatex`, `latexmath-tectonic` | e.g. `-a latexmath-xelatex=/opt/bin/xelatex` | Override a compiler. Unprefixed names are also accepted, after the prefixed setting. | Command string | Selected executable |
| `latexmath-svg-tool`              | `-a latexmath-svg-tool=pdf2svg`                        | Preferred SVG converter (`dvisvgm` or `pdf2svg`). Paths are allowed.                                                                                 | Tool id or absolute path                                        | auto-detect (`dvisvgm` then `pdf2svg`)   |
| `latexmath-pdf2svg` | `-a latexmath-pdf2svg=/opt/bin/pdf2svg` | Explicit SVG converter executable. Set `latexmath-svg-tool` to its family. | Path | _(not set)_ |
| `latexmath-png-tool` / `png-tool` | `-a latexmath-png-tool=magick`                         | Preferred PNG conversion tool.                                                                                                                       | `pdftoppm`, `magick`, `gs`, or path                             | auto-detect (`pdftoppm`, `magick`, `gs`) |
| `latexmath-pdftoppm` | `-a latexmath-pdftoppm=/opt/bin/pdftoppm` | Explicit PNG converter executable. Set `latexmath-png-tool` to its family. | Path | _(not set)_ |
| `latexmath-on-error`              | `-a latexmath-on-error=abort`                          | Rendering failure policy. `log` inserts an HTML placeholder, `abort` stops the build.                                                                | `log`, `abort`                                                  | `log`                                    |

The cache and retention switches accept `true`, `yes`, `on`, `1` or
an empty value for enabled, and `false`, `no`, `off` or `0` for disabled.
Case and surrounding spaces do not matter. A typo in the effective
switch is a validation error, even with `on-error=log`.

> Deprecated alias: `latexmath-cache-dir` / `cache-dir` is still accepted (emits one INFO notice per document) but you should prefer `latexmath-cachedir` / `cachedir`.

#### Font size control

The renderer always emits `\documentclass[preview,border=2pt,<size>]{standalone}`. The document attribute `:latexmath-fontsize:` sets the default size (12pt); blocks and inline macros can override it with `fontsize=` while still participating in caching. Values must end with `pt`—otherwise the extension raises `Asciidoctor::Latexmath::UnsupportedValueError` with an actionable hint.

```adoc
:latexmath-fontsize: 10pt

[latexmath, fontsize=18pt]
++++
\int_a^b f(x)\,dx
++++
```

### Element attributes & options

| Attribute / Option                            | Applies To     | Description                                                                                                               | Values / Notes                                 |
| --------------------------------------------- | -------------- | ------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------- |
| `target=` (first positional attribute)        | Block          | Explicit output basename (may include subdirectories).                                                                    | Filename                                       |
| `format` (second positional attribute)        | Block          | Overrides output format for this expression only.                                                                         | `svg`, `pdf`, `png`                            |
| `format=` | Block / Inline | Select a format. A keyword takes priority over positional and document values. | e.g. `format=pdf` |
| `preamble=`                                   | Block / Inline | Replaces the document-level preamble for this expression.                                                                 | Raw LaTeX                                      |
| `fontsize=`                                   | Block / Inline | Overrides the `\documentclass` font-size option for this expression.                                                      | Values ending with `pt` (e.g., `10pt`, `12pt`) |
| `ppi=`                                        | Block / Inline | Per-expression PNG density (only used when `format=png`).                                                                 | Integer 72–600                                 |
| `timeout=`                                    | Block / Inline | Overrides the timeout for the current expression.                                                                         | Positive integer                               |
| `cache=`                                      | Block / Inline | Enables/disables cache usage for the expression.                                                                          | `true`, `false`                                |
| `%nocache` option                             | Block          | Shortcut that skips both cache read and write.                                                                            | Use as `[latexmath%nocache]`                   |
| `keep-artifacts` option | Block | Preserve intermediate files for this expression. | `[latexmath, options="keep-artifacts"]` |
| `keep-artifacts=` | Block / Inline | Override the retention option and document default. | e.g. `keep-artifacts=true` |
| `nocache=` | Block / Inline | Bypass if there is no explicit cache setting. The nocache option always wins. | e.g. `nocache=true` |
| `alt=` | Block / Inline | Replace accessible text, not original formula metadata. | e.g. `alt="Area"` |
| `artifacts-dir=` / `artifactsdir=`            | Block / Inline | Custom artifact directory when `keep-artifacts` is active.                                                                | Path                                           |
| `cachedir=` / `cache-dir=`                    | Block / Inline | Store/read cache entries for this expression in a custom directory. Logs a deprecation warning when `cache-dir=` is used. | Path                                           |
| `engine=` | Block / Inline | Select the family before resolving its command. | e.g. `engine=xelatex` |
| `pdflatex=`, `xelatex=`, `lualatex=`, `tectonic=` | Block / Inline | Per-expression compiler command, before document settings. | Command string (e.g. `pdflatex=/opt/bin/pdflatex`) |
| `png-tool=` | Block / Inline | Short name for PNG tool selection. | e.g. `png-tool=pdftoppm` |
| `latexmath-svg-tool=` / `latexmath-pdf2svg=`  | Block / Inline | Choose a specific SVG converter or executable path.                                                                       | Tool id / path                                 |
| `latexmath-png-tool=` / `latexmath-pdftoppm=` | Block / Inline | Choose a specific PNG converter or executable path.                                                                       | Tool id / path                                 |
| `on-error=`                                   | Block / Inline | Override the error handling policy locally.                                                                               | `log`, `abort`                                 |
| `role=`                                       | Block / Inline | Adds additional roles/CSS classes; the extension always reapplies the `math` role and accessible markup.                  | Space-separated roles                          |
| `align=`                                      | Block          | Aligns the enclosing block (`left`, `center`, `right`).                                                                   | CSS alignment keyword                          |

As in Asciidoctor Diagram, use element overrides before document
attributes and defaults. For cache control, `%nocache` takes priority
even over `cache=true`. Inline entries in the table describe attributes
supplied to the processor. **In Asciidoctor 2.0.26's built-in quoted
math syntax, the bracket content is formula text.** For example,
`latexmath:[x,format=pdf]` can typeset the comma and suffix instead of
changing formats. Use document attributes for such inline formulas,
or a block for a local override. See [the open syntax discrepancy](https://github.com/hcoona/three/issues/2646).

Set attributes via the CLI (`-a latexmath-format=png`) or inside the document header. Positional attributes follow the asciidoctor-diagram convention: `[latexmath, basename, format]`.

Relative image paths follow the HTML output directory. If you override
`imagesoutdir`, make sure the published site maps the public
`imagesdir` references to the files there. Use separate directories
for retained diagnostics, cache entries and public files.

Automatic filenames use a hash of the formula and render configuration. This gives distinct filenames to variants that use the same format with different preambles, engines, font sizes, or raster resolutions. Default-resolution outputs can share a stem across formats, which have distinct extensions. Use an explicit target if other documents need to link to a stable, caller-chosen filename.

Within a document, a new automatic stem lengthens its hash prefix when its output path is already claimed by a different render. Explicit targets and published automatic stems raise a conflict if they would overwrite a different render in the same document. Directory aliases share the claim on the file they reference.

## Caching

The renderer caches successful compilations by extension version, formula, format, preamble, font size, PNG resolution, entry type, and engine configuration. Switching from `pdflatex` to `xelatex` or changing the effective compiler arguments selects a different cache entry. Equivalent normalized commands share an entry. A valid hit starts no LaTeX tools and restores the selected artifact if the referenced file is missing or has different bytes. The [cache key contract](https://github.com/hcoona/three/blob/23ee22d977de3c68c480122554e3a9450292c8b4/src/public/lib/asciidoctor-latexmath/specs/001-asciidoctor-latexmath-asciidoctor/contracts/cache_key.md) defines the field order and serialization. This extension writes physical files; it does not implement a separate data URI mode.

Only an initial Unicode byte order mark is ignored in a formula or
preamble. An interior U+FEFF, even at the beginning of another line,
now distinguishes both the cache entry and the automatic filename.
When upgrading from 3.0.0, regenerate the HTML and images together.
Use a fresh cache if comparing builds that report the same version.

The engine-aware key format regenerates legacy shared-cache entries on demand. Regenerate the HTML and images together when upgrading, because automatic filenames also incorporate the render configuration. Existing files stay on disk until removed explicitly.

By default, cache files live under `<outdir>/.asciidoctor/latexmath`. Override this location with `-a latexmath-cachedir=path/to/cache` (legacy `-a latexmath-cache-dir=...` still works but logs a deprecation message) or disable caching altogether with `-a latexmath-cache=false` when you need a clean rebuild. Removing the cache directory forces the next run to regenerate every formula.

## Why asciidoctor-latexmath?

| Feature                | asciidoctor-latexmath                                                 | asciidoctor-mathematical                      |
| ---------------------- | --------------------------------------------------------------------- | --------------------------------------------- |
| Input types            | `latexmath` (block + inline)                                          | `latexmath` and `stem`                        |
| Rendering backend      | Local LaTeX engine (`pdflatex` / `xelatex` / `lualatex` / `tectonic`) | Native Mathematical library                   |
| Output formats         | PDF, SVG, PNG                                                         | PNG (default) / SVG                           |
| Accessibility defaults | `role="math"` + `alt` attributes derived from source                  | Requires manual markup                        |
| External dependencies  | Leverages standard LaTeX installation                                 | Requires the Mathematical gem and Cairo stack |

## Accessibility & Semantics

Rendered output keeps formulas accessible by emitting `<img>` elements with `role="math"`, `alt` text set to the raw LaTeX snippet, and a `data-latex-original` attribute for tooling. Blocks inherit the usual Asciidoctor figure roles, while inline expressions blend into text content without breaking line height.

## Statistics Line

When INFO is enabled, the extension reports one line per document with successful renders or hits:

```text
latexmath stats: renders=<int> cache_hits=<int> avg_render_ms=<int> avg_hit_ms=<int>
```

Fields are fixed in name and order. Use this line to monitor warm-cache behaviour in CI or to flag unexpected cache misses.

Choose `asciidoctor-latexmath` when you already depend on a LaTeX distribution and want fully offline builds with minimal additional dependencies.

## Troubleshooting

Select the compiler with `engine=` or `:latexmath-engine:`. Its element
command takes priority, then the matching `latexmath-<engine>` and
`<engine>` settings. Other families then try the two pdflatex settings
before their own default executable. This is configuration precedence,
not a retry when a tool fails. A named block format overrides the
second positional format, which overrides the document default.

A failed compiler or converter can expose its command, output, formula
and generated source in the default `log` placeholder. Use trusted
documents and tools only. Choose `-a latexmath-on-error=abort` to stop
instead. With artifact retention enabled, successful renders keep the
intermediate PDF as well; a failed render keeps only source and log.
An unavailable required converter raises a missing-tool error without trying another format. Validation and conflicting target errors also stop conversion regardless of the stage failure policy.

- **LaTeX engine not found** – install a LaTeX distribution (TeX Live, MiKTeX, MacTeX, or Tectonic) and ensure the binaries are on your `PATH`.
- **Blank or clipped formulas** – enable `-a latexmath-keep-artifacts=true` and inspect the generated `.log` file for LaTeX errors.
- **Missing glyphs** – install Computer Modern or other math-capable fonts that ship with TeX Live/MacTeX.
- **Slow builds** – caching is enabled by default; ensure `<outdir>/.asciidoctor/latexmath` is writable. Use `-a latexmath-cache=false` if you need to force a full regeneration.

## Contributing

Bug reports, feature requests, and patches are welcome. Please open an issue describing the use case before submitting large changes. If you plan to contribute code, follow the established Ruby style guidelines and add documentation or samples for new behaviors.

## Changelog

Release history is documented in [CHANGELOG.md](CHANGELOG.md).

## Author

Created and maintained by Shuai Zhang.

## License

Licensed under the **LGPL-3.0-or-later WITH LGPL-3.0-linking-exception**. See `LICENSE` for the full text.
