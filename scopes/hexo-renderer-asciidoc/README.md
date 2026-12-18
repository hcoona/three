<!--
  Copyright 2015 Shuai Zhang
  SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception
-->

# hexo-renderer-asciidoc

[![CI](https://github.com/hcoona/three/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/hcoona/three/actions/workflows/ci.yml)
[![npm version](https://img.shields.io/npm/v/hexo-renderer-asciidoc.svg?logo=npm)](https://www.npmjs.com/package/hexo-renderer-asciidoc)
[![Node support](https://img.shields.io/node/v/hexo-renderer-asciidoc.svg?logo=node.js)](package.json)
[![License: LGPL-3.0-or-later](https://img.shields.io/badge/license-LGPL--3.0--or--later-0a76d5.svg)](LICENSE)

Add first-class [AsciiDoc](https://asciidoc.org/) support to Hexo. The 4.x release line uses `@asciidoctor/core` / Asciidoctor.js 4.x, returns `Promise<string>`, registers the Hexo renderer asynchronously, re-highlights recognized listing blocks with fixed `hexo-util.highlight` options, and encodes literal braces before returning the resulting HTML to Hexo.

## Rendering contract

- `renderer(data)` returns `Promise<string>`. Programmatic callers must use `await renderer(...)`.
- Hexo registration is asynchronous for `.ad`, `.adoc`, and `.asciidoc`. Use `hexo.render.render(...)` or other async Hexo paths.
- `renderSync` is unsupported for AsciiDoc input. If you force a synchronous Hexo path, Hexo may leave the source unrendered instead of throwing.
- The renderer runs Asciidoctor with `doctype: 'article'`, `safe: 'server'`, and `to_file: false`.
- The renderer does **not** set `base_dir`, so includes resolve from the conversion-time `process.cwd()`. `RendererData.path` and the Hexo site root are not used as `base_dir`.
- This renderer is **not safe for untrusted AsciiDoc**. `safe: 'server'` still permits local includes under these current-working-directory semantics, and symlink targets can escape an assumed directory boundary. The current working directory is not a jail. Render only trusted input, from an isolated or sandboxed working directory that contains no secrets.
- After highlighting, the renderer globally encodes every literal `{` / `}` in the generated HTML as `&#123;` / `&#125;`. This prevents downstream Hexo tag or template interpretation where applicable. Browsers decode numeric character references in ordinary HTML text and attribute values for display or use, but HTML raw-text elements such as `<script>` and `<style>` do not decode them: the references remain literal source text and can alter or break embedded JavaScript or CSS. Raw HTML remains unsanitized, so this package is not suitable for untrusted input. An HTML sanitizer cannot prevent an AsciiDoc include from disclosing file contents.
- Static highlighting is limited to the direct `div.listingblock > div.content > pre > code` chain. The renderer does **not** rewrite arbitrary passthrough `<pre><code>` content.
- The package does not set `source-highlighter=html-pipeline`. With the public renderer's controlled `safe: 'server'` options, a source-defined document setting is ignored, so public rendering uses Asciidoctor's default output. The internal highlighter recognizes the supported default and html-pipeline marker shapes for compatibility, but this API exposes no way to configure arbitrary highlighter options.
- The renderer calls `hexo-util.highlight` with `autoDetect: false`, `gutter: false`, `stripIndent: false`, and `wrap: false` for plain source text. The [listing rules](#source-listing-semantics) explain when it keeps Asciidoctor markup.

### Source listing semantics

The following rules apply to the default Asciidoctor output and the legacy
`html-pipeline` shape. See the [changelog](CHANGELOG.md) for differences from 4.0.0.

| Input                               | Result                                                                                                                                                                      |
| ----------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Listing ID, roles and title         | Stay on the outer block.                                                                                                                                                    |
| Plain source text                   | Decode XML entities once before highlighting. Keep the common indentation supplied by Asciidoctor.                                                                          |
| Language                            | Use the first nonblank value from `code[data-lang]` and legacy `pre[lang]`, then `plaintext`. Hexo generates the output classes. A `language-*` class alone is unsupported. |
| `pre.nowrap`                        | Keep `nowrap` on the output `pre`. Other custom attributes and classes on replaced `pre` and `code` elements are unsupported.                                               |
| Numbered callouts                   | Retain the number as plain text for `b.conum` and the font icon plus number pair. Keep the separate callout list.                                                           |
| Remaining inline markup or comments | Keep the Asciidoctor block without a second highlighting pass. This preserves formatting from `+quotes` and `+macros`. Raw HTML remains unsanitized.                        |
| Hexo 8 template placeholders        | Leave the block available for Hexo to restore the original expression. Other source blocks in the same post can still receive syntax colors.                                |

Hexo processes some syntax before the renderer runs. See the
[post authoring notes](README.npm.md#writing-hexo-posts) for front matter,
partials and asset folders. A [literal raw directive](README.npm.md#showing-a-literal-raw-directive)
can enable template evaluation elsewhere in the same code element.

## Requirements & installation

| Dependency | Minimum version |
| ---------- | --------------- |
| Node.js    | 22              |
| Hexo       | 8.0.0           |

Install the latest stable release with the package manager that matches the Hexo project:

```bash
npm install hexo-renderer-asciidoc --save
# or
pnpm add hexo-renderer-asciidoc
```

To inspect which release lines are currently published to `latest` and `beta`:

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

Once installed, Hexo automatically pipes `.ad`, `.adoc`, and `.asciidoc` files through this renderer, no extra glue code is required.

### Minimal Hexo configuration

The renderer does not require renderer-specific `_config.yml` settings. A typical site still keeps Hexo’s normal highlight assets enabled:

```yml
highlight:
  enable: true
  line_number: false
  wrap: false
```

For AsciiDoc content, this package uses its own static highlighting pass after conversion. The renderer does not forward arbitrary Hexo highlight configuration.

## Example Hexo site

A source-tree contributor fixture lives at `examples/hexo-site`. It consumes
the local package via `file:../..` and is not included as a runnable site in
the installed package.

If you cloned the monorepo, the demo lives under `scopes/hexo-renderer-asciidoc/examples/hexo-site` from the repository root.

To run the sample from a verified repository checkout (pinned to its immutable commit SHA when evaluating a specific candidate), follow
[`examples/hexo-site/README.md`](examples/hexo-site/README.md).

> [!NOTE]
> The sample site is intentionally outside the root pnpm workspace. From the repository root, follow the exact `pnpm --dir ...` sequence in `examples/hexo-site/README.md`; it builds the parent package before installing and generating the example. After changing the parent renderer, rebuild it and reinstall the example's `file:` dependency before generating or restarting Hexo. Its `pnpm-workspace.yaml` and lockfile keep those dependencies isolated.

Browse `examples/hexo-site/source/` for the maintained posts and page that exercise headings, lists, a table of renderer defaults, and highlighted source listings. The broader constructs listed below are covered by doctests, not by this example site.

## Feature highlights

- **AsciiDoc parity.** Snapshot-style doctests (`tests/doctest/*.test.ts`) mirror sections from the Asciidoctor user manual so features such as admonitions, description lists, colists, inline UI macros, and complex tables stay stable between releases.
- **Async Hexo integration.** `src/hexo/register.ts` wires the renderer for `.ad`, `.adoc`, and `.asciidoc` extensions with asynchronous semantics (`sync: false`) so Hexo awaits conversion.
- **Static highlighting bridge.** `src/core/highlight.ts` applies the [source listing rules](#source-listing-semantics) to each block independently.
- **Brace encoding.** After highlighting, `src/core/sanitize.ts` globally encodes every literal `{` / `}` in the generated HTML as `&#123;` / `&#125;`. Browsers decode numeric character references in ordinary HTML text and attribute values, but HTML raw-text elements such as `<script>` and `<style>` do not; the literal references can alter or break embedded JavaScript or CSS. Raw HTML remains unsanitized, so this package is not suitable for untrusted input.
- **Tested in Hexo.** `tests/hexo.integration.test.ts` spins up a real Hexo instance to guarantee the renderer continues to work with Hexo’s official API.

## Programmatic usage

The default export is the pure renderer function. You can reuse it in custom build scripts or other static-site setups:

ES modules:

```ts
import renderer from 'hexo-renderer-asciidoc';

const html = await renderer({ text: '== Custom pipeline ==' });
```

CommonJS returns a module namespace object; destructure its default export rather than calling the object:

```js
const { default: renderer, registerRenderer } = require('hexo-renderer-asciidoc');

async function main() {
  const html = await renderer({ text: '== Custom pipeline ==' });
  console.log(html);
}

main().catch(console.error);
```

The named `renderer` export is the same function as `default`; `registerRenderer` is available for explicit Hexo registration.

Hexo users rarely need this, but it is handy for local testing or for wiring the renderer into other tools. Because the renderer is asynchronous, `renderSync` is not a supported integration path.

## Development workflow

Run from the repository root after [toolchain setup](../../README.md#local-checks).
Use a disposable checkout for packaging tests: the pack hooks temporarily
stamp the manifest and swap the package README. The
[Node check](../../repo/tests/README.md#nodejs-workspaces) isolates each selected
runtime in a fresh clone of the committed tree. See the
[Git version note](../../repo/verification/component-layout.md#git-derived-metadata)
if the version tool cannot read an existing linked worktree.

```sh
mise exec -- uv run --locked -m repo.scripts test-node
mise exec -- uv run --locked pytest scopes/hexo-renderer-asciidoc/tests
```

For a single runtime, use these commands in a standalone clone:

```sh
mise exec -- pnpm install --frozen-lockfile
mise exec -- pnpm --dir scopes/hexo-renderer-asciidoc run lint
mise exec -- pnpm --dir scopes/hexo-renderer-asciidoc run typecheck
mise exec -- pnpm --dir scopes/hexo-renderer-asciidoc run test
mise exec -- pnpm --dir scopes/hexo-renderer-asciidoc run build
mise exec -- pnpm --dir scopes/hexo-renderer-asciidoc pack
```

- The [doctest runner](tests/doctest/runner.ts) registers cases from
  AsciiDoc fixtures at collection time. Use Vitest's `list --no-static-parse`
  rather than relying on static test discovery.
- [Package tests](tests/packed-artifact.test.ts) build from source, install
  a local tarball and check asynchronous ESM and CommonJS rendering.
  Build again before a manual pack; the suite cleans up its output.
- [Semantic models](docs/05-design/semantic-models.md) describe bounded
  properties and counterexamples, not guarantees about every input.
- The [delivery check](docs/06-acceptance/renderer.md#hexo-001) runs
  `pnpm run validate:linked-example` in this package to exercise the
  separate example workspace. Use `pnpm run validate:release-pack` for
  the local clean-checkout package probe. Neither command publishes.

The [original project](https://github.com/hcoona/three/tree/bcfb0ca9d6bf7b82bc472216e605daabc3ad721c/src/public/lib/hexo-renderer-asciidoc)
includes the pre-migration configuration. The current workspace does not
implement the previous publication workflow. Keep the source version at
`0.0.0-placeholder`; NBGV and the [build hooks](build/) supply the
package version from the selected history.

## License

Licensed under **LGPL-3.0-or-later WITH LGPL-3.0-linking-exception**. See `COPYING`, `COPYING.LESSER`, and `LICENSES/` for the full texts. Commercial redistribution requires compliance with the linking exception.
