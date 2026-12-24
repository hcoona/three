// @ts-check
// DEP-010. Separate, opt-in Linux transport rehearsal. Never part of Vitest.
import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, readlinkSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { createServer as createH2Server, constants as h2constants } from 'node:http2';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { pinnedCfFiles } from '../cli/provision-broker.mjs';
import { lockedTools } from './adapter-runtime.mjs';

assert.equal(process.platform, 'linux');
if (process.argv[2] !== '--isolated') {
  assert.deepEqual(process.argv.slice(2), ['--rehearse'], 'Separate transport qualification required');
  const home = mkdtempSync(join(tmpdir(), 'cf-rehearsal-'));
  try {
    const { runtime, env } = lockedTools(home);
    execFileSync(
      'unshare',
      ['--user', '--map-root-user', '--net', runtime, fileURLToPath(import.meta.url), '--isolated'],
      { cwd: home, env: { ...env, CF_GUARD_PARENT_NETNS: readlinkSync('/proc/self/ns/net') }, stdio: 'inherit' },
    );
  } finally {
    rmSync(home, { recursive: true, force: true });
  }
  process.exit(0);
}
if (!process.env.CF_GUARD_PARENT_NETNS || readlinkSync('/proc/self/ns/net') === process.env.CF_GUARD_PARENT_NETNS) {
  throw new Error('An isolated network namespace is required');
}

const devices = readFileSync('/proc/self/net/dev', 'utf8').trim().split('\n').slice(2);
assert.deepEqual(
  devices.map((line) => line.split(':')[0].trim()),
  ['lo'],
);
execFileSync('ip', ['link', 'set', 'lo', 'up']);
assert.equal(process.versions.node, '26.15.0');
assert.equal(process.versions.undici, '8.14.1');
const privateEnv = { PATH: `${dirname(process.execPath)}:${process.env.PATH}`, HOME: tmpdir(), TMPDIR: tmpdir() };
const secret = 'synthetic-broker-secret';
const account = 'a'.repeat(32);
const { bin, dist, dependencyRoots } = pinnedCfFiles();
const undici = join(dist, 'undici-Dc9X5Dj_.mjs');
const guardDirectory = mkdtempSync(join(tmpdir(), 'cf-guard-preload-'));
const guard = join(guardDirectory, 'guard.mjs');
const factory = new URL('../cli/cf-deploy-guard.mjs', import.meta.url);
const allowlist = new URL('../cli/cf-module-allowlist.mjs', import.meta.url);
writeFileSync(
  guard,
  `
  import { registerHooks } from 'node:module';
  import { installDeployGuard } from ${JSON.stringify(factory.href)};
  import { installModuleAllowlist } from ${JSON.stringify(allowlist.href)};
  registerHooks({
    resolve(specifier, context, next) {
      if (specifier === '@cspotcode/source-map-support') process.stderr.write('SOURCE_MAP_RESOLVE\\n');
      return next(specifier, context);
    },
    load(url, context, next) {
      if (url.includes('/source-map-support/')) process.stderr.write('SOURCE_MAP_LOAD\\n');
      return next(url, context);
    },
  });
  installModuleAllowlist(${JSON.stringify(bin)}, ${JSON.stringify([dist, ...dependencyRoots])});
  const { t: loadUndici } = await import(${JSON.stringify(pathToFileURL(undici).href)});
  installDeployGuard(loadUndici(), {
    origin: process.env.GUARD_ORIGIN,
    accountId: process.env.CLOUDFLARE_ACCOUNT_ID,
    worker: 'synthetic-deployer',
  });
`,
);
process.on('exit', () => rmSync(guardDirectory, { recursive: true, force: true }));

/** @param {import('node:net').Server} server */
async function listen(server) {
  await new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve(undefined)));
  const address = server.address();
  assert.ok(address && typeof address !== 'string');
  return `http://127.0.0.1:${address.port}`;
}

/** @param {number | 'disconnect'} status */
async function runCase(status) {
  const dir = mkdtempSync(join(tmpdir(), 'cf-review-fixture-'));
  const out = join(dir, '.cloudflare/output/v1');
  const wd = join(out, 'workers/default');
  mkdirSync(join(wd, 'bundle'), { recursive: true });
  writeFileSync(join(out, 'config.json'), JSON.stringify({ buildContext: { isPreview: false } }));
  writeFileSync(
    join(wd, 'worker.config.json'),
    JSON.stringify({
      name: 'synthetic-deployer',
      compatibilityDate: '2026-01-01',
      workersDev: true,
      previewUrls: false,
      env: { CLOUDFLARE_ACCOUNT_ID: { type: 'secret' }, CLOUDFLARE_API_TOKEN: { type: 'secret' } },
      manifest: { type: 'complete', mainModule: 'deployer.mjs', modules: { 'deployer.mjs': { type: 'esm' } } },
    }),
  );
  writeFileSync(join(wd, 'bundle/deployer.mjs'), 'export default { fetch() { return new Response("ok") } };');

  /** @type {{method: string, path: string, hasSecret: boolean}[]} */
  const calls = [];
  const server = createServer((req, res) => {
    let body = '';
    req.setEncoding('utf8');
    req.on('data', (chunk) => {
      body += chunk;
    });
    req.on('end', () => {
      assert.ok(req.method && req.url);
      calls.push({
        method: req.method,
        path: req.url.replaceAll(account, 'ACCOUNT'),
        hasSecret: body.includes(secret),
      });
      res.setHeader('content-type', 'application/json');
      if (req.method === 'PUT' && req.url.includes('/workers/scripts/')) {
        if (status === 'disconnect') {
          req.socket.destroy();
          return;
        }
        if (status === 10021) {
          res.writeHead(200);
          res.end(
            JSON.stringify({
              success: false,
              result: null,
              errors: [{ code: 10021, message: 'synthetic' }],
              messages: [],
            }),
          );
          return;
        }
        if (status !== 200) {
          const target = `/client/v4/accounts/${account}/workers/scripts/synthetic-deployer`;
          res.writeHead(status, status === 307 || status === 308 ? { location: target } : {});
          res.end('{"success":false}');
          return;
        }
        res.writeHead(200);
        res.end(
          JSON.stringify({ success: true, result: { tag: account, deployment_id: account }, errors: [], messages: [] }),
        );
        return;
      }
      if (req.method === 'GET' && (req.url.includes('/workers/services/') || req.url.includes('/deployments'))) {
        res.writeHead(404);
        res.end(
          JSON.stringify({
            success: false,
            result: null,
            errors: [{ code: 10007, message: 'synthetic not found' }],
            messages: [],
          }),
        );
        return;
      }
      res.writeHead(200);
      res.end(JSON.stringify({ success: true, result: { subdomain: 'synthetic' }, errors: [], messages: [] }));
    });
  });
  const origin = await listen(server);
  const env = {
    ...privateEnv,
    CLOUDFLARE_API_BASE_URL: `${origin}/client/v4`,
    CLOUDFLARE_API_TOKEN: 'synthetic-admin',
    CLOUDFLARE_ACCOUNT_ID: account,
    CI: '1',
    DO_NOT_TRACK: '1',
    XDG_CONFIG_HOME: dir,
    XDG_CACHE_HOME: dir,
    TMPDIR: dir,
    GUARD_ORIGIN: origin,
    GUARD_UNDICI: undici,
    CF_DELEGATION: '1',
  };
  let diagnostics = '';
  try {
    const child = spawn(
      '/bin/sh',
      [
        '-c',
        '/bin/cat | "$@"',
        'sh',
        process.execPath,
        '--import',
        guard,
        bin,
        'deploy',
        '--prebuilt',
        '--no-provision',
        '--secrets-file',
        '/dev/stdin',
        '--profile',
        'default',
      ],
      { cwd: dir, env, stdio: ['pipe', 'pipe', 'pipe'] },
    );
    child.stdout.on('data', (chunk) => {
      diagnostics += chunk.toString();
    });
    child.stderr.on('data', (chunk) => {
      diagnostics += chunk.toString();
    });
    child.stdin.end(JSON.stringify({ CLOUDFLARE_ACCOUNT_ID: account, CLOUDFLARE_API_TOKEN: secret }));
    const exit = await new Promise((resolve) => {
      const timer = setTimeout(() => child.kill('SIGKILL'), 15_000);
      child.on('close', (code, signal) => {
        clearTimeout(timer);
        resolve({ code, signal });
      });
    });
    const writes = calls.filter((call) => call.method !== 'GET' && call.method !== 'HEAD');
    const probes = (diagnostics.match(/^PROBE .*$/gm) ?? []).map((line) => JSON.parse(line.slice(6)));
    const result = { status, exit, writes, probes };
    assert.equal(writes.filter((call) => call.method === 'PUT').length, 1, JSON.stringify(result));
    assert.equal(writes[0]?.hasSecret, true, JSON.stringify(result));
    assert.equal(exit.signal, null, JSON.stringify(result));
    if (status === 200) {
      assert.equal(exit.code, 0, JSON.stringify(result));
      assert.equal(writes.length, 2, JSON.stringify(result));
    } else {
      assert.notEqual(exit.code, 0, JSON.stringify(result));
      assert.equal(writes.length, 1, JSON.stringify(result));
      if (status === 10021) {
        assert.match(diagnostics, /SOURCE_MAP_RESOLVE/);
        assert.doesNotMatch(diagnostics, /SOURCE_MAP_LOAD/);
      }
    }
    process.stdout.write(`${JSON.stringify(result)}\n`);
  } finally {
    await new Promise((resolve) => server.close(resolve));
    rmSync(dir, { recursive: true, force: true });
  }
}

for (const code of /** @type {const} */ ([200, 307, 308, 421, 'disconnect', 10021])) await runCase(code);

async function checkBudget() {
  let observed = 0;
  const server = createServer((req, res) => {
    observed++;
    req.resume();
    req.on('end', () => {
      res.writeHead(200);
      res.end('{}');
    });
  });
  const origin = await listen(server);
  const env = { ...privateEnv, GUARD_ORIGIN: origin, GUARD_UNDICI: undici, CLOUDFLARE_ACCOUNT_ID: account };
  const code = `
    import {t as load} from ${JSON.stringify(pathToFileURL(undici).href)};
    const client = load();
    let rejected = 0;
    for (let i = 0; i < 13; i++) {
      try { await client.fetch(process.env.GUARD_ORIGIN + '/client/v4/accounts/' + process.env.CLOUDFLARE_ACCOUNT_ID + '/workers/scripts/synthetic-deployer', { method: 'PUT', body: 'synthetic' }); }
      catch { rejected++; }
    }
    try { await client.fetch(process.env.GUARD_ORIGIN + '/client/v4/after-stop'); }
    catch { rejected++; }
    console.log(JSON.stringify({rejected}));
  `;
  let stdout = '';
  try {
    const child = spawn(process.execPath, ['--import', guard, '--input-type=module', '-e', code], {
      env,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    child.stdout.on('data', (c) => {
      stdout += c;
    });
    child.stderr.resume();
    const exit = await new Promise((resolve) => child.on('close', resolve));
    assert.equal(exit, 0);
    assert.deepEqual(JSON.parse(stdout), { rejected: 2 });
    assert.equal(observed, 12);
    process.stdout.write(
      `${JSON.stringify({ budget: 12, received: observed, rejected: JSON.parse(stdout).rejected })}\n`,
    );
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
}
await checkBudget();

async function checkWrongTarget() {
  let observed = 0;
  const server = createServer((req, res) => {
    observed++;
    req.resume();
    res.writeHead(200);
    res.end('{}');
  });
  const origin = await listen(server);
  const env = { ...privateEnv, GUARD_ORIGIN: origin, GUARD_UNDICI: undici, CLOUDFLARE_ACCOUNT_ID: account };
  const code = `
    import {t as load} from ${JSON.stringify(pathToFileURL(undici).href)};
    const client = load(); let rejected = 0;
    for (const worker of ['unrelated-worker', 'synthetic-deployer']) {
      try { await client.fetch(process.env.GUARD_ORIGIN + '/client/v4/accounts/' + process.env.CLOUDFLARE_ACCOUNT_ID + '/workers/scripts/' + worker, { method: 'PUT', body: 'synthetic' }); }
      catch { rejected++; }
    }
    console.log(JSON.stringify({rejected}));
  `;
  let stdout = '';
  try {
    const child = spawn(process.execPath, ['--import', guard, '--input-type=module', '-e', code], {
      env,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    child.stdout.on('data', (c) => {
      stdout += c;
    });
    child.stderr.resume();
    const exit = await new Promise((resolve) => child.on('close', resolve));
    assert.equal(exit, 0);
    assert.deepEqual(JSON.parse(stdout), { rejected: 2 });
    assert.equal(observed, 0);
    process.stdout.write(`${JSON.stringify({ wrongTargetRequests: observed, rejected: 2 })}\n`);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
}
await checkWrongTarget();

async function checkDelegation() {
  const dir = mkdtempSync(join(tmpdir(), 'cf-local-delegation-'));
  const local = join(dir, 'node_modules/cf');
  mkdirSync(join(local, 'bin'), { recursive: true });
  writeFileSync(
    join(local, 'package.json'),
    JSON.stringify({ name: 'cf', version: '99.0.0', bin: { cf: './bin/cf' } }),
  );
  writeFileSync(join(local, 'bin/cf'), 'console.log("FAKE_DELEGATE_LAUNCHED");');
  try {
    for (const [guarded, blocked] of [
      [false, false],
      [false, true],
      [true, false],
      [true, true],
    ]) {
      /** @type {NodeJS.ProcessEnv} */
      const env = {
        ...privateEnv,
        GUARD_ORIGIN: 'http://127.0.0.1:10000',
        GUARD_UNDICI: undici,
        CLOUDFLARE_ACCOUNT_ID: account,
      };
      if (blocked) env.CF_DELEGATION = '1';
      const child = spawn(process.execPath, [...(guarded ? ['--import', guard] : []), bin, '--version'], {
        cwd: dir,
        env,
        stdio: ['ignore', 'pipe', 'pipe'],
      });
      let stdout = '',
        stderr = '';
      child.stdout.on('data', (c) => {
        stdout += c;
      });
      child.stderr.on('data', (c) => {
        stderr += c;
      });
      const exit = await new Promise((resolve) => child.on('close', resolve));
      assert.equal(exit, 0);
      assert.equal(stdout.includes('FAKE_DELEGATE_LAUNCHED'), !guarded && !blocked, JSON.stringify({ stdout, stderr }));
      if (guarded || blocked) assert.match(stdout, /1\.1\.0/);
      process.stdout.write(
        `${JSON.stringify({
          delegationSentinel: blocked,
          moduleAllowlist: guarded,
          fakeLocalExecuted: stdout.includes('FAKE_DELEGATE_LAUNCHED'),
          pinnedVersionObserved: /1\.1\.0/.test(stdout),
        })}\n`,
      );
    }
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}
await checkDelegation();

// Deliberately bypass only the HTTP/1 setting at a synthetic dispatcher, so
// that an HTTP/2 REFUSED_STREAM replay independently exercises the start cap.
async function checkInternalReplay() {
  const { installDeployGuard } = await import(factory.href);
  const client = (await import(pathToFileURL(undici).href)).t();
  let streams = 0;
  let dispatches = 0;
  let starts = 0;
  const server = createH2Server();
  server.on('stream', (stream) => {
    streams++;
    stream.on('error', () => {});
    if (streams === 12) stream.close(h2constants.NGHTTP2_REFUSED_STREAM);
    else {
      assert.ok('respond' in stream && typeof stream.respond === 'function');
      stream.respond({ ':status': 200 });
      stream.end('{}');
    }
  });
  const origin = await listen(server);
  const agent = new client.Agent({ allowH2: true, useH2c: true });
  const monitored = new Proxy(agent, {
    get(target, name) {
      if (name === 'dispatch') {
        /** @type {(options: object, handler: object) => unknown} */
        const dispatch = (options, handler) => {
          dispatches++;
          const instrumented = new Proxy(handler, {
            get(inner, key) {
              const callback = Reflect.get(inner, key, inner);
              if (key === 'onRequestStart') {
                return (/** @type {unknown[]} */ ...args) => {
                  starts++;
                  return callback.apply(inner, args);
                };
              }
              return typeof callback === 'function' ? callback.bind(inner) : callback;
            },
          });
          return target.dispatch({ ...options, allowH2: true }, instrumented);
        };
        return dispatch;
      }
      const value = Reflect.get(target, name, target);
      return typeof value === 'function' ? value.bind(target) : value;
    },
  });
  client.setGlobalDispatcher(monitored);
  installDeployGuard(client, { origin, accountId: account, worker: 'synthetic-deployer' });
  const url = `${origin}/client/v4/accounts/${account}/workers/scripts/synthetic-deployer`;
  try {
    let failure;
    try {
      for (let i = 0; i < 12; i++) {
        const response = await client.request(url, {
          method: 'PUT',
          body: Buffer.from('synthetic'),
          headersTimeout: 5000,
        });
        await response.body.dump();
      }
    } catch (error) {
      failure = error;
    }
    assert.ok(failure instanceof Error);
    assert.match(failure.message, /Deployment guard stopped/);
    assert.deepEqual({ streams, dispatches, starts }, { streams: 12, dispatches: 12, starts: 13 });
    process.stdout.write(`${JSON.stringify({ streams, dispatches, starts, blockedBeforeSend: true })}\n`);
  } finally {
    await agent.destroy();
    await new Promise((resolve) => server.close(resolve));
  }
}
await checkInternalReplay();
