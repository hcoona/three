// @ts-check
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { JSDOM } from 'jsdom';
import { afterEach, test, vi } from 'vitest';
import { ContentScriptContext } from 'wxt/utils/content-script-context';

import script from '../src/entrypoints/account-history.content.ts';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const expected =
  '\ufeff"Date","Items","Type","Total","Wallet:Change","Wallet:Balance"\r\n' +
  '"2026-12-01","Demo, ""A""|示例","Purchase","5.00","-5.00","1.00"';

function preparePage() {
  const { window } = new JSDOM(`
    <div id="main_content"><table class="wallet_history_table">
      <thead><tr><th>Date</th><th>Items</th><th>Type</th><th>Total</th><th>Wallet</th></tr>
        <tr><th>Change</th><th>Balance</th></tr></thead>
      <tbody>
        <tr><td>Unrelated summary</td></tr>
        <tr class="wallet_table_row">
          <td> 2026-12-01 </td><td><span>Demo, "A"</span><span>示例</span></td>
          <td>Purchase</td><td><span>5.00</span><span class="wth_payment">Not an amount</span></td>
          <td>-5.00</td><td>1.00</td>
        </tr>
      </tbody></table></div>`);
  const page = window.document;
  /** @type {string[][]} */
  const downloads = [];
  /** @type {Blob[]} */
  const urls = [];
  vi.stubGlobal('document', page);
  vi.stubGlobal('window', window);
  vi.stubGlobal('HTMLElement', window.HTMLElement);
  window.URL.createObjectURL = (blob) => {
    assert.ok(blob instanceof Blob);
    urls.push(blob);
    return 'blob:fixture';
  };
  window.URL.revokeObjectURL = vi.fn();
  /** @this {HTMLAnchorElement} */
  function save() {
    downloads.push([this.download, this.href]);
  }
  vi.spyOn(window.HTMLAnchorElement.prototype, 'click').mockImplementation(save);
  vi.stubGlobal('CustomEvent', window.CustomEvent);
  vi.stubGlobal('AbortController', window.AbortController);

  return { window, page, downloads, urls };
}

test('export writes one local UTF-8 CSV with quotes and two-level headers', async () => {
  const { window, page, downloads, urls } = preparePage();
  try {
    const context = new ContentScriptContext('account-history');
    script.main(context);
    script.main(context);
    const buttons = page.querySelectorAll('[role=button]');
    assert.equal(buttons.length, 1);
    assert.equal(urls.length, 0);
    const button = buttons[0];
    assert.ok(button instanceof window.HTMLElement);
    button.click();
    assert.deepEqual(downloads, [['wallet_history.csv', 'blob:fixture']]);
    assert.equal(page.querySelector('a'), null);
    const csv = urls[0];
    assert.ok(csv);
    assert.equal(Buffer.from(await csv.arrayBuffer()).toString('utf8'), expected);
  } finally {
    window.close();
  }
});

test('activation and click prefixes match the CSV-001 model', async () => {
  /** @type {Array<[string, number, number]>} */
  const rows = JSON.parse(readFileSync(new URL('./fixtures/activation.json', import.meta.url), 'utf8'));
  const model = new Map(rows.map(([prefix, buttons, clicks]) => [prefix, [buttons, clicks]]));
  assert.equal(model.size, rows.length);
  const visited = new Set();

  for (const history of ['IICC', 'ICIC', 'ICCI']) {
    const { window, page, downloads, urls } = preparePage();
    try {
      for (let step = 0; step <= history.length; step++) {
        const prefix = history.slice(0, step);
        const action = prefix.at(-1);
        if (action === 'I') {
          script.main(new ContentScriptContext('account-history'));
        } else if (action === 'C') {
          const button = page.querySelector('[role=button]');
          assert.ok(button instanceof window.HTMLElement, prefix);
          button.click();
        }

        visited.add(prefix);
        const controls = page.querySelectorAll('[role=button]').length;
        assert.deepEqual([controls, downloads.length], model.get(prefix), `history: ${prefix}`);
        assert.equal(urls.length, downloads.length, prefix);
        assert.equal(page.querySelector('a'), null, prefix);
        if (action === 'C') {
          assert.deepEqual(downloads.at(-1), ['wallet_history.csv', 'blob:fixture'], prefix);
          const blob = urls.at(-1);
          assert.ok(blob, prefix);
          assert.equal(Buffer.from(await blob.arrayBuffer()).toString('utf8'), expected, prefix);
        }
      }
    } finally {
      window.close();
    }
  }
  assert.deepEqual(visited, new Set(model.keys()));
});
