<!--
  Copyright 2015 Shuai Zhang
  SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception
-->

# hexo-renderer-asciidoc

Add native [AsciiDoc](https://asciidoc.org/) rendering to Hexo using `@asciidoctor/core` / Asciidoctor.js 4.x. The plugin auto-registers asynchronous renderers for `.ad`, `.adoc`, and `.asciidoc`, re-highlights recognized listing blocks with Hexo-compatible markup, and encodes literal `{` / `}` before returning HTML to Hexo.

## Requirements

- Node.js 22 or newer
- Hexo 8.0.0 or newer

## Installation

Install the latest stable release in your Hexo site:

```bash
npm install hexo-renderer-asciidoc --save
# or
pnpm add hexo-renderer-asciidoc
```

To check which release lines are currently published to `latest` and `beta`:

```bash
npm view hexo-renderer-asciidoc dist-tags
```

To explicitly opt into a published `beta` prerelease when available:

```bash
npm install hexo-renderer-asciidoc@beta --save
# or
pnpm add hexo-renderer-asciidoc@beta
```

When evaluating an unpublished source candidate rather than a published dist-tag, check out the exact immutable commit SHA designated by its review or release carrier rather than an unverified branch ref.

After installing, Hexo picks up the renderer automatically. There is nothing to configure or register manually.

## Usage

1. Drop AsciiDoc sources (e.g., `hello-world.adoc`) anywhere under your Hexo site’s `source/` directory.
2. Run `hexo generate`, `hexo server`, or any other async Hexo command as usual.
3. If you call the renderer yourself, `await` it:

   ES modules:

   ```ts
   import renderer from 'hexo-renderer-asciidoc';

   const html = await renderer({ text: '== Hello from AsciiDoc ==' });
   ```

   CommonJS returns a module namespace object, so destructure its default export:

   ```js
   const { default: renderer, registerRenderer } = require('hexo-renderer-asciidoc');

   async function main() {
     const html = await renderer({ text: '== Hello from AsciiDoc ==' });
     console.log(html);
   }

   main().catch(console.error);
   ```

   The named `renderer` export is the same function as `default`; `registerRenderer` supports explicit Hexo registration.

The renderer does not add renderer-specific `_config.yml` sections. Feature toggles such as admonitions, callouts, or TOCs are handled directly by standard AsciiDoc attributes in your documents.

> [!IMPORTANT]
> `renderer(...)` returns `Promise<string>`. Hexo async render paths work normally, but `renderSync` is unsupported for AsciiDoc input. If you force a synchronous path, Hexo may leave the source unrendered instead of throwing.

### Writing Hexo posts

- Start with a YAML mapping between two `---` lines. Use `{}` on its own line
  for an empty mapping. This keeps Hexo from mistaking an AsciiDoc `----`
  delimiter for the end of front matter. Put post tags and categories in YAML.
- For template examples such as `{{ demo }}`, use a `[source,js]` block or the
  appropriate source language. In prose and plain `----` listings, Hexo can
  still interpret or remove template syntax. Set [`disableNunjucks: true`](https://hexo.io/docs/front-matter)
  in that post's front matter when you can also forgo Hexo tag plugins.
  Hexo's built-in highlighter can independently process Markdown fences.
- With `post_asset_folder: true`, match `new_post_name` to the post extension,
  for example `new_post_name: :title.adoc`. For mixed extensions, leave post
  asset folders off. See [Hexo issue 5523](https://github.com/hexojs/hexo/issues/5523).
- Keep include fragments outside `source/` or use underscore-prefixed names
  such as `_part.adoc` that your site's `include` patterns do not select.
  [`skip_render`](https://hexo.io/docs/configuration) can publish the raw file.
- For an intentional excerpt break, place a passthrough `<!-- more -->`
  between top-level blocks. A real marker in the rendered HTML can split
  the post even inside a code block. To **display** the marker, write
  `<{empty}!-- more -->` in a `[source,html,subs="+attributes"]` block.
  This also expands other AsciiDoc attributes in that block. If you already
  use `subs="none"`, write `&lt;!-- more --&gt;` instead.
- Prefer summaries on index pages if full posts would repeat heading or
  footnote IDs.

### Showing a literal raw directive

With template processing enabled, Hexo 8 treats `{% raw %}` specially. Its
presence in a code element can cause expressions and tag plugins **outside
the raw region in that same element** to run. This also applies to source
listings. Use `disableNunjucks: true` to display literal directives throughout
the post.

If tags elsewhere in the post must still run, define an AsciiDoc attribute
in the document header and use it for the opening braces of the directives.
The following example displays both directives and both expressions literally.
Enabling `+attributes` also expands other AsciiDoc attributes in this listing.

```asciidoc
:open-brace: {

[source,js,subs="+attributes"]
----
{open-brace}% raw %}{{ demo }}{open-brace}% endraw %}
const x = {{ 7 * 7 }};
----
```

### Example site

The example is a source-tree contributor fixture that depends on the local
package via `file:../..`; it is not included as a runnable site in the installed
package. Rebuild the parent and reinstall this local dependency before
regenerating the example after renderer changes. From a verified repository
checkout (pinned to its immutable commit SHA when evaluating a specific
candidate), follow
[`src/public/lib/hexo-renderer-asciidoc/examples/hexo-site/README.md`](https://github.com/hcoona/three/blob/main/src/public/lib/hexo-renderer-asciidoc/examples/hexo-site/README.md).

Published-package users can instead create a regular Hexo site and install the
published package as described in [Installation](#installation).

## Behavior summary

- Uses the exact `@asciidoctor/core` 4.x runtime version declared in the package manifest and awaits conversion before any post-processing.
- Registers `.ad`, `.adoc`, and `.asciidoc` with Hexo as asynchronous renderers.
- Runs Asciidoctor with `doctype: article`, `safe: server`, and `to_file: false`. It does **not** set `base_dir`, so includes resolve from the conversion-time `process.cwd()`. `data.path` and the Hexo site root are not used as `base_dir`.
- Is **not safe for untrusted AsciiDoc**. `safe: server` still permits local includes under these current-working-directory semantics, and symlink targets can escape an assumed directory boundary. The current working directory is not a jail. Render only trusted input, from an isolated or sandboxed working directory that contains no secrets.
- Does not set `source-highlighter=html-pipeline`. With the public renderer's controlled `safe: server` options, a source-defined document setting is ignored, so rendering uses Asciidoctor's default output. The internal highlighter recognizes the supported default and html-pipeline marker shapes for compatibility, but this API exposes no way to configure arbitrary highlighter options.
- Highlights plain source text in `div.listingblock > div.content > pre > code` with `hexo-util.highlight` using `autoDetect: false`, `gutter: false`, `stripIndent: false`, and `wrap: false`. Common indentation and `nowrap` survive. Text callouts become plain numbers. Blocks containing Hexo template placeholders, comments or other inline markup retain Asciidoctor's formatting without a second highlighting pass.
- After highlighting, globally encodes every literal `{` / `}` in the generated HTML as `&#123;` / `&#125;` to prevent downstream Hexo tag or template interpretation where applicable. Browsers decode numeric character references in ordinary HTML text and attribute values for display or use, but HTML raw-text elements such as `<script>` and `<style>` do not decode them: the references remain literal source text and can alter or break embedded JavaScript or CSS.
- Does **not** sanitize arbitrary HTML, so this package is not suitable for untrusted input. An HTML sanitizer cannot prevent an AsciiDoc include from disclosing file contents.

## Release history

See [`CHANGELOG.md`](https://github.com/hcoona/three/blob/main/src/public/lib/hexo-renderer-asciidoc/CHANGELOG.md) on GitHub (also bundled in the published npm package) for release notes and migration guidance.

## License

LGPL-3.0-or-later WITH LGPL-3.0-linking-exception. See `COPYING` and `COPYING.LESSER` in the published package for the full terms.
