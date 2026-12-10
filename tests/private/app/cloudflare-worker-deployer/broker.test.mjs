import assert from 'node:assert/strict';
import test from 'node:test';

import broker from '../../../../src/private/app/r2-oidc-broker/src/index.js';

test('the bootstrap Broker does not issue credentials before exchange implementation', async () => {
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
