/**
 * Copyright 2015 Shuai Zhang
 * SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception
 */

import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { load } from 'cheerio';
import Hexo from 'hexo';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import registerRenderer from '../src/hexo/register';
import type { Hexo as HexoContract } from '../src/types';

const SUPPORTED_EXTENSIONS = ['ad', 'adoc', 'asciidoc'] as const;

type HexoRenderAPI = {
  isRenderable(path: string): boolean;
  isRenderableSync(path: string): boolean;
  render(data: Record<string, unknown>, locals?: Record<string, unknown>): Promise<string>;
  renderSync(data: Record<string, unknown>, locals?: Record<string, unknown>): string;
};

type HexoTestInstance = HexoContract & {
  base_dir: string;
  render: HexoRenderAPI;
  post: {
    render(
      path: string,
      data: { source: string; content: string; disableNunjucks?: boolean },
    ): Promise<{ content: string; excerpt: string; more: string }>;
  };
  init(): Promise<void>;
  exit(err?: unknown): Promise<void>;
};

type HexoConstructor = new (baseDir: string, options?: Record<string, unknown>) => HexoTestInstance;

const HexoClass = Hexo as unknown as HexoConstructor;

const createHexoWorkspace = (): string => {
  const tempDir = mkdtempSync(path.join(tmpdir(), 'hexo-renderer-asciidoc-e2e-'));
  writeFileSync(path.join(tempDir, '_config.yml'), 'title: hexo-renderer-asciidoc\n');
  return tempDir;
};

describe('Hexo integration', () => {
  let hexoInstance: HexoTestInstance;
  let disposeWorkspace: (() => void) | undefined;

  beforeAll(async () => {
    const baseDir = createHexoWorkspace();
    disposeWorkspace = () => rmSync(baseDir, { recursive: true, force: true });

    hexoInstance = new HexoClass(baseDir, { silent: true, debug: false });
    registerRenderer(hexoInstance);
    await hexoInstance.init();
  });

  afterAll(async () => {
    if (hexoInstance) {
      await hexoInstance.exit();
    }

    disposeWorkspace?.();
  });

  it('registers ad, adoc, and asciidoc as async-only renderable extensions', () => {
    for (const extension of SUPPORTED_EXTENSIONS) {
      expect(hexoInstance.render.isRenderable(extension)).toBe(true);
      expect(hexoInstance.render.isRenderableSync(extension)).toBe(false);
    }
  });

  it('awaits asynchronous rendering for every supported extension without leaking [object Promise]', async () => {
    for (const extension of SUPPORTED_EXTENSIONS) {
      const heading = `Hexo Integration ${extension}`;
      const html = await hexoInstance.render.render({ text: `== ${heading} ==`, engine: extension });

      expect(html).toContain(`<h2 id="_hexo_integration_${extension}">${heading}</h2>`);
      expect(html).not.toContain('[object Promise]');
    }
  });

  it.each(['[source,js,options="nowrap"]', '[source,js,options="nowrap",subs="none"]'])(
    'preserves template examples in %s and expands tags outside the listing',
    async (header) => {
      const source = '_posts/templates.adoc';
      const example = '    const x = {{ demo }};\n    const y = {{ other }};';
      const content = `${header}
----
${example}
----

[source,js]
----
const n = 42;
----

++++
{% link Hello https://example.org %}
++++`;
      const post = await hexoInstance.post.render(path.join(hexoInstance.base_dir, source), { source, content });
      const $ = load(post.content);

      expect($('pre.nowrap > code').text()).toBe(example);
      expect($('pre > code.highlight.js .number').text()).toBe('42');
      expect($('a[href="https://example.org/"]').text()).toBe('Hello');
    },
  );

  it('shows raw directives via an AsciiDoc attribute while keeping external tags active', async () => {
    const source = '_posts/raw.adoc';
    const content = `:open-brace: {

[source,js,subs="+attributes"]
----
{open-brace}% raw %}{{ demo }}{open-brace}% endraw %}
const x = {{ 7 * 7 }};
{% link Inside https://example.net %}
----

++++
{% link Outside https://example.org %}
++++`;
    const post = await hexoInstance.post.render(path.join(hexoInstance.base_dir, source), { source, content });
    const $ = load(post.content);

    expect($('pre code').text()).toBe(
      '{% raw %}{{ demo }}{% endraw %}\nconst x = {{ 7 * 7 }};\n{% link Inside https://example.net %}',
    );
    expect($('pre a')).toHaveLength(0);
    expect($('a[href="https://example.org/"]').text()).toBe('Outside');
  });

  it('shows literal excerpt markers and splits only at the top-level break', async () => {
    const source = '_posts/excerpts.adoc';
    const content = `[source,html,subs="+attributes"]
----
<{empty}!-- more -->
----

[source,html,subs="none"]
----
&lt;!-- more --&gt;
----

++++
<!-- more -->
++++

++++
{% link Outside https://example.org %}
++++`;
    const post = await hexoInstance.post.render(path.join(hexoInstance.base_dir, source), { source, content });
    const examples = load(post.excerpt)('pre code');
    const more = load(post.more);

    expect(examples.eq(0).text()).toBe('<!-- more -->');
    expect(examples.eq(1).text()).toBe('<!-- more -->');
    expect(more('pre')).toHaveLength(0);
    expect(more('a[href="https://example.org/"]').text()).toBe('Outside');
  });

  it('honors per-post Nunjucks opt-out without disabling regular source highlighting', async () => {
    const source = '_posts/literal.adoc';
    const tag = '{% link Hello https://example.org %}';
    const example = 'const x = {{ demo }};';
    const content = `[source,js]\n----\n${example}\n----\n\n++++\n${tag}\n++++`;
    const post = await hexoInstance.post.render(path.join(hexoInstance.base_dir, source), {
      source,
      content,
      disableNunjucks: true,
    });
    const $ = load(post.content);

    expect($('code.highlight.js').text()).toBe(example);
    expect($('body').text()).toContain(tag);
    expect($('a')).toHaveLength(0);
  });

  it('returns the original input from renderSync for every supported extension', () => {
    for (const extension of SUPPORTED_EXTENSIONS) {
      const text = `== Sync Fallback ${extension} ==`;
      const output = hexoInstance.render.renderSync({ text, engine: extension });

      expect(output).toBe(text);
      expect(output).not.toContain('[object Promise]');
    }
  });
});
