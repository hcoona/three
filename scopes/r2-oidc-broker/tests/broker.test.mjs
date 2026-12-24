// @ts-check
import assert from 'node:assert/strict';
import { createHash, createHmac } from 'node:crypto';
import { test, vi } from 'vitest';

import broker, { exchange } from '../src/index.js';

test('a Broker without a configured production profile stops before exchange', async () => {
  const response = await broker.fetch(
    new Request('https://broker.example.invalid/v1/credentials', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ bucket: 'example', permission: 'object-read-only', ttlSeconds: 900 }),
    }),
    {},
  );
  assert.equal(response.status, 503);
  assert.deepEqual(await response.json(), { code: 'dependency_unavailable' });
});

const origin = 'https://broker.example.invalid';
const env = {
  BROKER_PUBLIC_ORIGIN: origin,
  R2_ACCOUNT_ID: 'a'.repeat(32),
  R2_BUCKET: 'example-publish',
  R2_PARENT_ACCESS_KEY_ID: 'b'.repeat(32),
  R2_PARENT_SECRET_ACCESS_KEY: 'c'.repeat(64),
  GITHUB_REPOSITORY_ID: '42',
  GITHUB_OWNER_ID: '7',
  GITHUB_SUBJECT: 'repo:hcoona/three:environment:workflow-delivery-v3-r2-apt',
};
const requestScope = { bucket: env.R2_BUCKET, permission: 'apt-publish', ttlSeconds: 4200 };
const claims = {
  iss: 'https://token.actions.githubusercontent.com',
  aud: 'urn:three:r2-oidc-broker',
  sub: env.GITHUB_SUBJECT,
  environment: 'workflow-delivery-v3-r2-apt',
  repository: 'hcoona/three',
  repository_id: env.GITHUB_REPOSITORY_ID,
  repository_owner_id: env.GITHUB_OWNER_ID,
  workflow_ref: 'hcoona/three/.github/workflows/workflow-delivery-v3-r2-apt-release.yml@refs/heads/main',
  ref: 'refs/heads/main',
  event_name: 'workflow_dispatch',
  run_attempt: '1',
};
const keys = await crypto.subtle.generateKey(
  { name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' },
  true,
  ['sign', 'verify'],
);
const publicKey = { ...(await crypto.subtle.exportKey('jwk', keys.publicKey)), kid: 'test-key' };

async function request(overrides = {}, scope = requestScope, endpoint = origin) {
  const now = Math.floor(Date.now() / 1000);
  /** @param {unknown} value */
  const encode = (value) => Buffer.from(JSON.stringify(value)).toString('base64url');
  const signed = [
    encode({ alg: 'RS256', kid: publicKey.kid }),
    encode({ ...claims, nbf: now - 2, exp: now + 60, ...overrides }),
  ].join('.');
  const signature = await crypto.subtle.sign('RSASSA-PKCS1-v1_5', keys.privateKey, Buffer.from(signed));
  const token = `${signed}.${Buffer.from(signature).toString('base64url')}`;
  return new Request(`${endpoint}/v1/credentials`, {
    method: 'POST',
    headers: { authorization: `Bearer ${token}`, 'content-type': 'application/json' },
    body: JSON.stringify(scope),
  });
}

const capture = 1_800_000_000_000;

function githubKeys() {
  /** @type {string[]} */
  const calls = [];
  return {
    calls,
    /** @param {RequestInfo | URL} url */
    async fetch(url) {
      calls.push(String(url));
      assert.equal(String(url), 'https://token.actions.githubusercontent.com/.well-known/jwks');
      return Response.json({ keys: [publicKey] });
    },
  };
}

test('an approved APT publisher receives the Cloudflare local signing vector', async (context) => {
  vi.useFakeTimers({ toFake: ['Date'], now: capture });
  context.onTestFinished(() => {
    vi.useRealTimers();
  });
  const remote = githubKeys();
  const response = await exchange(await request(), env, remote.fetch, async () => capture);
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('cache-control'), 'no-store');
  const child = await response.json();
  assert.deepEqual(Object.keys(child).sort(), ['accessKeyId', 'secretAccessKey', 'sessionToken']);
  assert.equal(child.accessKeyId, env.R2_PARENT_ACCESS_KEY_ID);
  const session = Buffer.from(child.sessionToken, 'base64').toString();
  assert.ok(session.startsWith('jwt/'));
  const jwt = session.slice(4);
  const [header, payload, signature] = jwt.split('.');
  assert.deepEqual(JSON.parse(Buffer.from(header, 'base64url').toString('utf8')), { alg: 'HS256', typ: 'JWT' });
  assert.deepEqual(JSON.parse(Buffer.from(payload, 'base64url').toString('utf8')), {
    bucket: env.R2_BUCKET,
    actions: ['GetObject', 'PutObject'],
    sub: env.R2_ACCOUNT_ID,
    iss: env.R2_PARENT_ACCESS_KEY_ID,
    aud: `${env.R2_ACCOUNT_ID}.r2.cloudflarestorage.com`,
    iat: capture / 1000,
    exp: capture / 1000 + 4200,
  });
  assert.equal(
    signature,
    createHmac('sha256', env.R2_PARENT_SECRET_ACCESS_KEY).update(`${header}.${payload}`).digest('base64url'),
  );
  assert.equal(child.secretAccessKey, createHash('sha256').update(jwt).digest('hex'));
  assert.equal(child.secretAccessKey, '2a2fc273f31871c2bc3fa075d513b975a6d6499a8053d3e5776bc8c803dbb581');
  assert.equal(remote.calls.length, 1);
});

test('invalid identity, scope and origin cannot trigger issuance', async () => {
  const remote = githubKeys();
  const cases = [
    [await request({ aud: [claims.aud, 'another-audience'] }), 401],
    [await request({ environment: 'r2-oidc-broker-deploy' }), 403],
    [await request({ workflow_ref: 'hcoona/three/.github/workflows/unrelated.yml@refs/heads/main' }), 403],
    [await request({ run_attempt: '2' }), 403],
    [await request({}, { ...requestScope, bucket: 'another-bucket' }), 403],
    [await request({}, { ...requestScope, ttlSeconds: 4201 }), 403],
    [await request({}, { ...requestScope, permission: 'object-read-write' }), 400],
    [await request({}, requestScope, 'https://preview.example.invalid'), 404],
  ];
  for (const [candidate, expected] of cases) {
    const response = await exchange(candidate, env, remote.fetch);
    assert.equal(response.status, expected);
  }
  assert.deepEqual(
    remote.calls.filter((url) => !url.endsWith('/.well-known/jwks')),
    [],
  );
});

test('the local signer rejects a legacy or invalid parent binding before OIDC exchange', async () => {
  const remote = githubKeys();
  for (const invalid of [
    { ...env, R2_PARENT_SECRET_ACCESS_KEY: undefined },
    { ...env, R2_PARENT_SECRET_ACCESS_KEY: 'invalid' },
    { ...env, R2_PARENT_API_TOKEN: 'legacy' },
  ]) {
    const response = await exchange(await request(), invalid, remote.fetch);
    assert.equal(response.status, 503);
  }
  assert.deepEqual(remote.calls, []);
});

test('capture and response use their own time observations and the original expiry', async (context) => {
  vi.useFakeTimers({ toFake: ['Date'], now: capture });
  context.onTestFinished(() => {
    vi.useRealTimers();
  });
  const remote = githubKeys();
  const tokenEnd = capture / 1000 + 1;
  const scope = { ...requestScope, ttlSeconds: 2 };
  for (const [snapshots, status, code] of /** @satisfies {[number[], number, string | undefined][]} */ ([
    [[Number.NaN], 503, 'dependency_unavailable'],
    [[capture + 900], 401, 'invalid_identity'],
    [[capture, capture + 1000], 200, undefined],
    [[capture, capture + 1750], 504, 'outcome_unknown'],
    [[capture, capture + 2000], 504, 'outcome_unknown'],
    [[capture, capture - 1], 504, 'outcome_unknown'],
    [[capture, Number.NaN], 504, 'outcome_unknown'],
  ])) {
    const count = snapshots.length;
    let reads = 0;
    const response = await exchange(await request({ exp: tokenEnd }, scope), env, remote.fetch, async () => {
      reads++;
      const value = snapshots.shift();
      assert.ok(typeof value === 'number');
      return value;
    });
    assert.equal(reads, count);
    assert.equal(response.status, status);
    const body = await response.json();
    if (status === 200) {
      const [, payload] = Buffer.from(body.sessionToken, 'base64').toString().slice(4).split('.');
      assert.equal(JSON.parse(Buffer.from(payload, 'base64url').toString('utf8')).exp, capture / 1000 + 2);
    } else {
      assert.deepEqual(body, { code });
    }
    assert.deepEqual(snapshots, []);
  }
});

test('the default timer-backed clock completes a local exchange', async () => {
  const remote = githubKeys();
  const response = await exchange(await request(), env, remote.fetch);
  assert.equal(response.status, 200);
  assert.equal(remote.calls.length, 1);
});
