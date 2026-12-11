import assert from 'node:assert/strict';
import test from 'node:test';

import broker, { exchange } from '../../../../src/private/app/r2-oidc-broker/src/index.js';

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
  R2_PARENT_API_TOKEN: 'fake-parent-token',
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

const child = { accessKeyId: 'childId', secretAccessKey: 'child-secret', sessionToken: 'child-session' };

function provider({ fail = false } = {}) {
  const issuance = [];
  return {
    issuance,
    async fetch(url, options) {
      if (String(url) === 'https://token.actions.githubusercontent.com/.well-known/jwks') {
        return Response.json({ keys: [publicKey] });
      }
      issuance.push({ url, options });
      if (fail) {
        return Response.json({ success: false, errors: ['provider diagnostics'] }, { status: 500 });
      }
      return Response.json({ success: true, result: { ...child, ignored: 'provider metadata' } });
    },
  };
}

test('an approved APT publisher receives only the matching short-lived child', async () => {
  const remote = provider();
  const response = await exchange(await request(), env, remote.fetch);
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('cache-control'), 'no-store');
  assert.deepEqual(await response.json(), child);
  assert.equal(remote.issuance.length, 1);
  const [{ url, options }] = remote.issuance;
  assert.equal(url, `https://api.cloudflare.com/client/v4/accounts/${env.R2_ACCOUNT_ID}/r2/temp-access-credentials`);
  assert.equal(options.redirect, 'error');
  assert.equal(options.headers.authorization, `Bearer ${env.R2_PARENT_API_TOKEN}`);
  assert.deepEqual(JSON.parse(options.body), {
    bucket: env.R2_BUCKET,
    parentAccessKeyId: env.R2_PARENT_ACCESS_KEY_ID,
    actions: ['GetObject', 'PutObject'],
    ttlSeconds: 4200,
  });
});

test('invalid identity, scope and origin cannot trigger issuance', async () => {
  const remote = provider();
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
  assert.deepEqual(remote.issuance, []);
});

test('a failed issuer response is uncertain and does not disclose provider diagnostics', async () => {
  const remote = provider({ fail: true });
  const response = await exchange(await request(), env, remote.fetch);
  assert.equal(response.status, 504);
  assert.deepEqual(await response.json(), { code: 'outcome_unknown' });
  assert.equal(remote.issuance.length, 1);
});
