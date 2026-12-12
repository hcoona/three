import assert from 'node:assert/strict';
import test from 'node:test';

import diagnostic from '../../../../src/private/app/r2-oidc-broker/src/clock-diagnostic.js';

const origin = 'https://broker.example.invalid';
const path = `/clock-diagnostic/${'a'.repeat(32)}`;
const env = { BROKER_PUBLIC_ORIGIN: origin, BROKER_CLOCK_DIAGNOSTIC_PATH: path };

test('clock diagnostic exposes only ordered time observations on its exact path', async () => {
  const response = await diagnostic.fetch(new Request(origin + path), env);
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('cache-control'), 'no-store');
  const { before, capturedAt, beforeReply, checkedAt, ...unexpected } = await response.json();
  assert.deepEqual(unexpected, {});
  assert.ok(before < capturedAt && capturedAt <= beforeReply && beforeReply < checkedAt);
});

test('clock diagnostic is unavailable on other routes or with a production parent binding', async () => {
  const publisher = new Request(origin + '/v1/credentials', {
    method: 'POST',
    body: JSON.stringify({ bucket: 'synthetic-diagnostic', permission: 'apt-publish', ttlSeconds: 4200 }),
  });
  assert.equal((await diagnostic.fetch(publisher, env)).status, 404);
  for (const [url, profile] of [
    [origin + '/v1/credentials', env],
    ['https://preview.example.invalid' + path, env],
    [origin + path + '?ignored=1', env],
    [origin + path, { ...env, R2_PARENT_ACCESS_KEY_ID: 'configured' }],
    [origin + path, { ...env, R2_PARENT_SECRET_ACCESS_KEY: 'configured' }],
    [origin + path, { ...env, R2_PARENT_API_TOKEN: 'configured' }],
  ]) {
    assert.equal((await diagnostic.fetch(new Request(url), profile)).status, 404);
  }
});
