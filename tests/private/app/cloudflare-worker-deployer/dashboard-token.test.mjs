import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { EventEmitter } from 'node:events';
import { PassThrough, Writable } from 'node:stream';
import { test } from 'node:test';
import {
  deploySecrets,
  promptForCredentials,
  verifyAndDeploy,
} from '../../../../src/private/app/cloudflare-worker-deployer/scripts/deploy-dashboard-token.mjs';

const accountId = 'a'.repeat(32);
const tokenId = 'b'.repeat(32);
const token = 'synthetic-broker-token';

test('verifies the supplied token identity before delivering it to the Deployer', async () => {
  let delivered;
  await verifyAndDeploy({
    accountId,
    tokenId,
    token,
    async fetchImpl(url, init) {
      assert.equal(url, `https://api.cloudflare.com/client/v4/accounts/${accountId}/tokens/verify`);
      assert.equal(init.method, 'GET');
      assert.equal(init.headers.authorization, `Bearer ${token}`);
      assert.equal(init.redirect, 'error');
      assert.ok(init.signal instanceof AbortSignal);
      return Response.json({ success: true, result: { id: tokenId, status: 'active' } });
    },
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
  let command;
  const secretJson = JSON.stringify({ CLOUDFLARE_ACCOUNT_ID: accountId, CLOUDFLARE_API_TOKEN: token });
  await deploySecrets(secretJson, '/synthetic/cf', (program, args, options) => {
    command = { program, args, options };
    const child = new EventEmitter();
    child.stdin = new Writable({
      write(chunk, _encoding, done) {
        received += chunk.toString();
        done();
      },
      final(done) {
        done();
        process.nextTick(() => child.emit('close', 0));
      },
    });
    return child;
  });
  assert.equal(command.program, '/bin/sh');
  assert.equal(command.args[1], '/bin/cat | "$@"');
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

test('uses hidden terminal input for the verified ID and token', async () => {
  const input = new PassThrough();
  input.isTTY = true;
  let rawMode;
  input.setRawMode = (value) => {
    rawMode = value;
  };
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
  status.isTTY = true;
  assert.deepEqual(await promptForCredentials(input, status), { tokenId, token });
  assert.equal(visible.includes(token), false);
  assert.equal(visible.includes(tokenId), false);
  assert.equal(rawMode, false);
});
