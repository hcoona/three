// @ts-check
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { EventEmitter } from 'node:events';
import { existsSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { PassThrough, Writable } from 'node:stream';
import { setTimeout as delay } from 'node:timers/promises';
import { test, vi } from 'vitest';
import { deploySecrets, promptForCredentials, verifyAndDeploy } from '../cli/deploy-dashboard-token.mjs';

const accountId = 'a'.repeat(32);
const tokenId = 'b'.repeat(32);
const token = 'synthetic-broker-token';

test('verifies the supplied token identity before delivering it to the Deployer', async () => {
  let delivered;
  await verifyAndDeploy({
    accountId,
    tokenId,
    token,
    /**
     * @param {string} url
     * @param {{method: string, headers: Record<string,string>, redirect: string, signal: AbortSignal}} init
     */
    async fetchImpl(url, init) {
      assert.equal(url, `https://api.cloudflare.com/client/v4/accounts/${accountId}/tokens/verify`);
      assert.equal(init.method, 'GET');
      assert.equal(init.headers.authorization, `Bearer ${token}`);
      assert.equal(init.redirect, 'error');
      assert.ok(init.signal instanceof AbortSignal);
      return Response.json({ success: true, result: { id: tokenId, status: 'active' } });
    },
    /** @param {string} value */
    async deploy(value) {
      delivered = JSON.parse(value);
    },
  });
  assert.deepEqual(delivered, { CLOUDFLARE_ACCOUNT_ID: accountId, CLOUDFLARE_API_TOKEN: token });
});

test('never deploys when verification fails, is inactive, or returns another token ID', async () => {
  for (const response of [
    new Response(null, { status: 403 }),
    Response.json({ success: false }),
    Response.json({ success: true, result: { id: tokenId, status: 'disabled' } }),
    Response.json({ success: true, result: { id: tokenId, status: 'expired' } }),
    Response.json({ success: true, result: { id: 'c'.repeat(32), status: 'active' } }),
  ]) {
    let deployed = false;
    await assert.rejects(
      verifyAndDeploy({
        accountId,
        tokenId,
        token,
        fetchImpl: async () => response,
        deploy: async () => {
          deployed = true;
        },
      }),
    );
    assert.equal(deployed, false);
  }
});

test('rejects invalid identities and tokens before using the network', async () => {
  for (const values of [
    { accountId: 'wrong', tokenId, token },
    { accountId, tokenId: 'wrong', token },
    { accountId, tokenId, token: 'bad\ntoken' },
  ]) {
    let contacted = false;
    await assert.rejects(
      verifyAndDeploy({
        ...values,
        fetchImpl: async () => {
          contacted = true;
        },
        deploy: async () => {
          contacted = true;
        },
      }),
    );
    assert.equal(contacted, false);
  }
});

test('supplies the token through stdin, not the cf command arguments or environment', async () => {
  let received = '';
  /** @type {{program: string, args: string[], options: import('../cli/deploy-dashboard-token.mjs').LaunchOptions}[]} */
  const commands = [];
  const secretJson = JSON.stringify({ CLOUDFLARE_ACCOUNT_ID: accountId, CLOUDFLARE_API_TOKEN: token });
  await deploySecrets(secretJson, '/synthetic/cf', (program, args, options) => {
    commands.push({ program, args, options });
    const events = new EventEmitter();
    const stdin = new Writable({
      write(chunk, _encoding, done) {
        received += chunk.toString();
        done();
      },
      final(done) {
        done();
        process.nextTick(() => events.emit('close', 0));
      },
    });
    return Object.assign(events, { stdin });
  });
  assert.equal(commands.length, 1);
  const [command] = commands;
  assert.equal(command.program, '/bin/sh');
  assert.equal(command.args[1], '/bin/cat | "$@"');
  assert.equal(command.options.detached, true);
  assert.ok(command.args.includes(process.execPath));
  assert.ok(command.args.includes('--import'));
  assert.equal(command.options.env.CF_DELEGATION, '1');
  assert.ok(command.args.includes('--secrets-file'));
  assert.ok(command.args.includes('/dev/stdin'));
  assert.equal(JSON.stringify(command.args).includes(token), false);
  assert.equal(JSON.stringify(command.options.env).includes(token), false);
  assert.equal(received, secretJson);
});

test('provides a real system pipe that can be reopened as /dev/stdin', {
  skip: process.platform === 'win32',
}, async () => {
  const code = `
    const { readFileSync } = require('node:fs');
    if (readFileSync('/dev/stdin', 'utf8') !== 'synthetic-input') process.exit(2);
  `;
  await deploySecrets('synthetic-input', '/synthetic/cf', (program, args, options) =>
    spawn(program, [...args.slice(0, 3), process.execPath, '-e', code], options),
  );
});

test('does not report success if the deployment process group cannot be signaled', async (t) => {
  const before = process.listenerCount('SIGINT');
  const killed = vi.spyOn(process, 'kill').mockImplementation(() => {
    throw Object.assign(new Error('synthetic permission failure'), { code: 'EPERM' });
  });
  t.onTestFinished(() => {
    killed.mockRestore();
  });
  await assert.rejects(
    deploySecrets(
      'synthetic-input',
      '/synthetic/cf',
      () => {
        const stdin = new Writable({
          write(_chunk, _encoding, done) {
            done();
          },
        });
        return Object.assign(new EventEmitter(), { pid: 12345, stdin });
      },
      10,
    ),
  );
  assert.equal(process.listenerCount('SIGINT'), before);
});

test('a zero exit after a stop request cannot confirm the operator handoff', async (t) => {
  const child = Object.assign(new EventEmitter(), { pid: 12345, stdin: new PassThrough() });
  const killed = vi.spyOn(process, 'kill').mockImplementation(() => {
    queueMicrotask(() => child.emit('close', 0));
    return true;
  });
  t.onTestFinished(() => {
    killed.mockRestore();
  });
  await assert.rejects(
    deploySecrets('synthetic-input', '/synthetic/cf', () => child, 10),
    /Deployment not confirmed/,
  );
  assert.deepEqual(killed.mock.calls, [[-child.pid, 'SIGKILL']]);
});

test('stops a delayed deployment process after a timeout', { skip: process.platform !== 'linux' }, async (t) => {
  const directory = mkdtempSync(join(tmpdir(), 'deployer-timeout-test-'));
  t.onTestFinished(() => rmSync(directory, { recursive: true, force: true }));
  const started = join(directory, 'started');
  const completed = join(directory, 'completed');
  const code = `
    const { writeFileSync } = require('node:fs');
    writeFileSync(process.argv[1], 'started');
    process.stdin.resume();
    setTimeout(() => writeFileSync(process.argv[2], 'completed'), 1500);
  `;
  await assert.rejects(
    deploySecrets(
      'synthetic-input',
      '/synthetic/cf',
      (program, args, options) =>
        spawn(program, [...args.slice(0, 3), process.execPath, '-e', code, started, completed], options),
      1000,
    ),
  );
  assert.equal(existsSync(started), true);
  await delay(1700);
  assert.equal(existsSync(completed), false);
});

test('interrupting the helper also stops its separate deployment process group', {
  skip: process.platform !== 'linux',
}, async (t) => {
  const directory = mkdtempSync(join(tmpdir(), 'deployer-interrupt-test-'));
  t.onTestFinished(() => rmSync(directory, { recursive: true, force: true }));
  const started = join(directory, 'started');
  const completed = join(directory, 'completed');
  const worker = `
    const { writeFileSync } = require('node:fs');
    writeFileSync(process.argv[1], 'started');
    process.stdin.resume();
    setTimeout(() => writeFileSync(process.argv[2], 'completed'), 1500);
  `;
  const helper = `
    import { spawn } from 'node:child_process';
    import { existsSync } from 'node:fs';
    import { setTimeout as delay } from 'node:timers/promises';
    import { deploySecrets } from ${JSON.stringify(new URL('../cli/deploy-dashboard-token.mjs', import.meta.url).href)};
    const [started, completed] = process.argv.slice(1);
    const work = deploySecrets('synthetic-input', '/synthetic/cf', (program, args, options) =>
      spawn(program, [...args.slice(0, 3), process.execPath, '-e', ${JSON.stringify(worker)}, started, completed], options), 10000);
    const deadline = Date.now() + 3000;
    while (!existsSync(started) && Date.now() < deadline) await delay(20);
    const ready = existsSync(started);
    process.kill(process.pid, 'SIGINT');
    try { await work; process.exitCode = 2; } catch { if (!ready) process.exitCode = 3; }
  `;
  const exitCode = await new Promise((resolvePromise, reject) => {
    const child = spawn(process.execPath, ['--input-type=module', '-e', helper, started, completed], {
      stdio: 'ignore',
    });
    child.on('error', reject);
    child.on('close', resolvePromise);
  });
  assert.equal(exitCode, 0);
  assert.equal(existsSync(started), true);
  await delay(1700);
  assert.equal(existsSync(completed), false);
});

test('uses hidden terminal input for the verified ID and token', async () => {
  /** @type {boolean | undefined} */
  let rawMode;
  const input = Object.assign(new PassThrough(), {
    isTTY: true,
    /** @param {boolean} value */
    setRawMode(value) {
      rawMode = value;
    },
  });
  let visible = '';
  const status = new Writable({
    write(chunk, _encoding, done) {
      const text = chunk.toString();
      visible += text;
      if (text.startsWith('Verified')) process.nextTick(() => input.write(`${tokenId}\r`));
      if (text.includes('Dashboard token')) process.nextTick(() => input.write(`${token}\r`));
      done();
    },
  });
  Object.assign(status, { isTTY: true });
  assert.deepEqual(await promptForCredentials(input, status), { tokenId, token });
  assert.equal(visible.includes(token), false);
  assert.equal(visible.includes(tokenId), false);
  assert.equal(rawMode, false);
});
