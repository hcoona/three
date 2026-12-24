// @ts-check
import assert from 'node:assert/strict';
import { test } from 'vitest';

import { deploymentDenial } from '../cli/deployment-denial.mjs';

const url = new URL('https://deployer.invalid/v1/deployments');
const challenge = { 'www-authenticate': 'Bearer realm="three", error="insufficient_scope"' };
const denied = () => new Response(null, { status: 403, headers: challenge });

test('a non-mutating control distinguishes rejected identity from later admission', async () => {
  for (const [result, report] of /** @type {const} */ ([
    [Response.json({ code: 'invalid_request' }, { status: 400 }), /control was admitted/],
    [denied(), /control was denied/],
  ])) {
    const message = await deploymentDenial(denied(), url, 'synthetic', async (target, input) => {
      assert.ok(target instanceof URL);
      assert.equal(target.href, url.href);
      assert.ok(input?.headers && 'authorization' in input.headers);
      assert.equal(input.method, 'POST');
      assert.equal(input.body, '{}');
      assert.equal(input.headers.authorization, 'Bearer synthetic');
      assert.equal(input.redirect, 'error');
      return result;
    });
    assert.match(message, report);
  }
});

test('a proxy denial and a transport failure do not disclose bearer material', async () => {
  const proxy = new Response('provider response', { status: 403 });
  assert.match(await deploymentDenial(proxy, url, 'synthetic', () => assert.fail()), /without the Deployer/);
  const result = await deploymentDenial(denied(), url, 'synthetic', async () => {
    throw new Error('synthetic');
  });
  assert.match(result, /inconclusive/);
  assert.doesNotMatch(result, /synthetic/);
});
