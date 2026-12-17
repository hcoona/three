// @ts-check
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception
import assert from 'node:assert/strict';
import { JSDOM } from 'jsdom';
import { afterEach, test, vi } from 'vitest';
import { ContentScriptContext } from 'wxt/utils/content-script-context';

import script from '../src/entrypoints/account-history.content.ts';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

test('export writes one local UTF-8 CSV with quotes and two-level headers', async () => {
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
    const expected =
      '\ufeff"Date","Items","Type","Total","Wallet:Change","Wallet:Balance"\r\n' +
      '"2026-12-01","Demo, ""A""|示例","Purchase","5.00","-5.00","1.00"';
    const csv = urls[0];
    assert.ok(csv);
    assert.equal(Buffer.from(await csv.arrayBuffer()).toString('utf8'), expected);
  } finally {
    window.close();
  }
});
