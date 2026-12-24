// @ts-check
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'vitest';
import { checkOverrides, checkProjectConfig, guardedFetch, provisionBroker } from '../cli/provision-broker.mjs';
import { adapter } from './adapter-runtime.mjs';

const account = 'a'.repeat(32);
const api = `https://api.cloudflare.com/client/v4/accounts/${account}`;
const worker = 'three-r2-oidc-broker';
const createUrl = `${api}/workers/workers`;
const workerUrl = `${createUrl}/${worker}`;
const roleUrl = `${api}/tokens/permission_groups?name=${encodeURIComponent('Individual Workers Editor')}`;
/** @param {unknown} value */
const json = (value, status = 200) => Response.json(value, { status });

test('refuses authentication and endpoint overrides before using the owner session', () => {
  for (const name of [
    'CF_API_TOKEN',
    'CF_DELEGATION',
    'CLOUDFLARE_API_TOKEN',
    'CLOUDFLARE_AUTH_PROFILE',
    'CLOUDFLARE_API_BASE_URL',
    'CLOUDFLARE_API_HEADERS',
    'CLOUDFLARE_CLIENT_ID',
    'NODE_OPTIONS',
    'NODE_TLS_REJECT_UNAUTHORIZED',
    'NODE_USE_ENV_PROXY',
    'HTTPS_PROXY',
    'WRANGLER_API_ENVIRONMENT',
    'WRANGLER_AUTH_DOMAIN',
    'WRANGLER_TOKEN_URL',
  ]) {
    assert.throws(() => checkOverrides({ [name]: 'unexpected' }));
  }
  assert.doesNotThrow(() => checkOverrides({}));
});

test('rejects Node stream diagnostics that can reveal hidden terminal input', () => {
  for (const value of ['stream', '*']) {
    assert.throws(() => checkOverrides({ NODE_DEBUG: value }));
  }
});

/**
 * @typedef {{method: string, body?: string, signal: AbortSignal}} CallOptions
 * @param {{existing?: boolean, roleSelectable?: boolean, createReply?: Response, observed?: unknown, onCreate?: (init: CallOptions) => Response}} [options]
 */
function provider({ existing = false, roleSelectable = true, createReply, observed, onCreate } = {}) {
  /** @type {Array<CallOptions & {url: string}>} */
  const calls = [];
  let created = false;
  const client = {
    /**
     * @param {string} url
     * @param {CallOptions} init
     */
    async fetch(url, init) {
      calls.push({ url, ...init });
      if (url === api) return json({ success: true, result: { id: account } });
      if (url === roleUrl) {
        return json({ success: true, result: [{ name: 'Individual Workers Editor', is_selectable: roleSelectable }] });
      }
      if (url === workerUrl) {
        if (existing || created) {
          return json(
            observed ?? {
              success: true,
              result: {
                id: 'worker-id',
                name: worker,
                deployed_on: null,
                subdomain: { enabled: false, previews_enabled: false },
              },
            },
          );
        }
        return json({ success: false }, 404);
      }
      assert.equal(url, createUrl);
      created = true;
      if (onCreate) return onCreate(init);
      return createReply ?? json({ success: true, result: { id: 'worker-id', name: worker } });
    },
  };
  return { client, calls };
}

test('checks the target account and an unused Worker name without writing', async () => {
  const p = provider();
  assert.equal(await provisionBroker(p.client, account, false), 'ready');
  assert.deepEqual(
    p.calls.map((call) => call.method),
    ['GET', 'GET', 'GET'],
  );
  const occupied = provider({ existing: true });
  await assert.rejects(provisionBroker(occupied.client, account, true));
  assert.deepEqual(
    occupied.calls.map((call) => call.method),
    ['GET', 'GET'],
  );
});

test('stops without a write when the single Worker editor role is unavailable', async () => {
  const p = provider({ roleSelectable: false });
  assert.equal(await provisionBroker(p.client, account, false), 'role-unavailable');
  await assert.rejects(provisionBroker(p.client, account, true));
  assert.equal(p.calls.filter((call) => call.method === 'POST').length, 0);
});

test('Dashboard preflight checks only resource readiness, not token issuance', async () => {
  const p = provider({ roleSelectable: false });
  assert.equal(await provisionBroker(p.client, account, false, true), 'resource-ready');
  assert.deepEqual(
    p.calls.map((call) => call.method),
    ['GET', 'GET'],
  );
  assert.equal(await provisionBroker(p.client, account, true, true), 'created');
  assert.equal(p.calls.filter((call) => call.method === 'POST').length, 1);
  assert.equal(
    p.calls.some((call) => call.url === roleUrl),
    false,
  );
});

test('rejects an ancestor Cloudflare project configuration', (t) => {
  const directory = mkdtempSync(join(tmpdir(), 'broker-config-test-'));
  t.onTestFinished(() => rmSync(directory, { recursive: true, force: true }));
  const child = join(directory, 'child');
  mkdirSync(child);
  writeFileSync(join(directory, 'cloudflare.config.ts'), 'export default {};');
  assert.throws(() => checkProjectConfig(child));
});

test('creates a Worker identity with no deployed version, workers.dev route or preview', async () => {
  const p = provider();
  assert.equal(await provisionBroker(p.client, account, true), 'created');
  assert.deepEqual(
    p.calls.map((call) => call.method),
    ['GET', 'GET', 'GET', 'POST', 'GET'],
  );
  assert.ok(typeof p.calls[3].body === 'string');
  assert.deepEqual(JSON.parse(p.calls[3].body), {
    name: worker,
    logpush: false,
    observability: { enabled: false },
    subdomain: { enabled: false, previews_enabled: false },
    tags: [],
    tail_consumers: [],
  });
});

test('times out a response body that stalls after the create request', async () => {
  const originalTimeout = AbortSignal.timeout;
  AbortSignal.timeout = () => {
    const controller = new AbortController();
    setTimeout(() => controller.abort(new Error('Synthetic timeout')), 20);
    return controller.signal;
  };
  try {
    const p = provider({
      onCreate: (init) =>
        new Response(
          new ReadableStream({
            start(controller) {
              init.signal.addEventListener('abort', () => controller.error(init.signal.reason), { once: true });
            },
          }),
          { status: 200, headers: { 'content-type': 'application/json' } },
        ),
    });
    await assert.rejects(provisionBroker(p.client, account, true));
    assert.equal(p.calls.filter((call) => call.method === 'POST').length, 1);
  } finally {
    AbortSignal.timeout = originalTimeout;
  }
});

test('does not report creation on a redirect, incomplete response or unexpected observed state', async () => {
  for (const options of [
    { createReply: new Response(null, { status: 307, headers: { location: 'https://example.invalid/' } }) },
    { createReply: json({ success: true, result: { name: worker } }) },
    { observed: { success: true, result: { id: 'worker-id', name: worker, deployed_on: 'today' } } },
  ]) {
    const p = provider(options);
    await assert.rejects(provisionBroker(p.client, account, true));
    assert.equal(p.calls.filter((call) => call.method === 'POST').length, 1);
  }
});

test('guard disables redirects and rejects a second or different provider write', async () => {
  /** @type {{input: string, init: RequestInit}[]} */
  const calls = [];
  /** @type {(input: string, init: RequestInit) => Promise<Response>} */
  const record = async (input, init) => {
    calls.push({ input, init });
    return new Response(null, { status: 204 });
  };
  const guarded = guardedFetch(record, createUrl);
  await guarded(createUrl, { method: 'POST', redirect: 'follow' });
  assert.equal(calls[0].init.redirect, 'manual');
  assert.throws(() => guarded(createUrl, { method: 'POST' }));
  assert.throws(() => guarded(`${api}/other`, { method: 'DELETE' }));
  assert.equal(calls.length, 1);
});

test('the pinned cf client sends at most two requests for repeated 421 responses', async (t) => {
  const { runtime, env: fixture } = adapter(t);
  let calls = 0;
  const server = createServer((request, response) => {
    calls++;
    request.resume();
    response.writeHead(421, { 'content-type': 'application/json' });
    response.end('{"success":false}');
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', () => done(undefined)));
  t.onTestFinished(() => {
    server.close();
  });
  const address = server.address();
  assert.ok(address && typeof address !== 'string');
  const base = `http://127.0.0.1:${address.port}/client/v4`;
  const target = `${base}/accounts/${account}/workers/workers`;
  const script = `
    import { pathToFileURL } from 'node:url';
    const native = globalThis.fetch;
    globalThis.fetch = (input, init) => {
      const url = new URL(typeof input === 'string' ? input : input.url);
      if (url.hostname !== '127.0.0.1') throw new Error('external request blocked');
      return native(input, init);
    };
    const helper = await import(pathToFileURL(process.argv[2]));
    const { join } = await import('node:path');
    const auth = await import(pathToFileURL(join(helper.pinnedCfFiles().dist, 'auth-DyniKh7d.mjs')));
    const client = await helper.guardedClient(auth, process.argv[3]);
    const result = await client.fetch(process.argv[3], { method: 'POST', body: '{}' }, { timeoutInSeconds: 5 });
    process.stdout.write(String(result.status));
  `;
  const env = { ...fixture, CLOUDFLARE_API_TOKEN: 'synthetic', CLOUDFLARE_API_BASE_URL: base };
  const child = spawn(
    runtime,
    [
      '--input-type=module',
      '-e',
      script,
      'test-child',
      fileURLToPath(new URL('../cli/provision-broker.mjs', import.meta.url)),
      target,
    ],
    { cwd: env.HOME, env, stdio: ['ignore', 'pipe', 'pipe'] },
  );
  let output = '';
  let errors = '';
  child.stdout.setEncoding('utf8').on('data', (chunk) => {
    output += chunk;
  });
  child.stderr.setEncoding('utf8').on('data', (chunk) => {
    errors += chunk;
  });
  const exit = await new Promise((done, fail) => {
    child.on('error', fail);
    child.on('close', done);
  });
  assert.equal(exit, 0, errors);
  assert.equal(output, '421');
  assert.equal(calls, 2);
});
