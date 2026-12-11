import assert from 'node:assert/strict';
import { test } from 'node:test';
import { installDeployGuard } from '../../../../src/private/app/cloudflare-worker-deployer/scripts/cf-deploy-guard.mjs';

const accountId = 'a'.repeat(32);
const worker = 'three-cloudflare-worker-deployer';
const origin = 'https://api.cloudflare.com';
const target = `/client/v4/accounts/${accountId}/workers/scripts/${worker}`;

function setup(status = 200) {
  let writes = 0;
  let aborted = false;
  let forwarded = 0;
  let allowH2;
  const dispatcher = {
    dispatch(options, handler) {
      writes++;
      allowH2 = options.allowH2;
      handler.onRequestStart({
        abort: () => {
          aborted = true;
        },
      });
      handler.onResponseStart(
        {
          abort: () => {
            aborted = true;
          },
        },
        status,
      );
      return true;
    },
  };
  const undici = {
    getGlobalDispatcher: () => dispatcher,
    setGlobalDispatcher: (value) => {
      undici.current = value;
    },
  };
  installDeployGuard(undici, { origin, accountId, worker });
  const handler = {
    onRequestStart: () => {},
    onResponseStart: () => {
      forwarded++;
    },
    onResponseError: () => {},
  };
  return {
    undici,
    handler,
    get writes() {
      return writes;
    },
    get aborted() {
      return aborted;
    },
    get forwarded() {
      return forwarded;
    },
    get allowH2() {
      return allowH2;
    },
  };
}

test('allows only the Deployer upload and its subdomain update', () => {
  const p = setup();
  p.undici.current.dispatch({ origin, path: target, method: 'PUT', allowH2: true }, p.handler);
  assert.equal(p.allowH2, false);
  p.undici.current.dispatch({ origin, path: `${target}/subdomain`, method: 'POST' }, p.handler);
  assert.equal(p.writes, 2);
  assert.equal(p.forwarded, 2);
  assert.equal(p.aborted, false);
});

test('blocks other targets and stays stopped', () => {
  for (const options of [
    { origin: 'https://example.invalid', path: target, method: 'PUT' },
    { origin, path: `${target}-other`, method: 'PUT' },
    { origin, path: target, method: 'DELETE' },
  ]) {
    const p = setup();
    assert.throws(() => p.undici.current.dispatch(options, p.handler));
    assert.throws(() => p.undici.current.dispatch({ origin, path: target, method: 'PUT' }, p.handler));
    assert.equal(p.writes, 0);
  }
});

test('stops before a redirect or failed mutation can be retried', () => {
  for (const status of [307, 308, 421, 500]) {
    const p = setup(status);
    p.undici.current.dispatch({ origin, path: target, method: 'PUT' }, p.handler);
    assert.equal(p.aborted, true);
    assert.equal(p.forwarded, 0);
    assert.throws(() => p.undici.current.dispatch({ origin, path: target, method: 'PUT' }, p.handler));
    assert.equal(p.writes, 1);
  }
});

test('counts mutation dispatches and blocks the thirteenth mutation', () => {
  const p = setup();
  for (let i = 0; i < 12; i++) p.undici.current.dispatch({ origin, path: target, method: 'PUT' }, p.handler);
  assert.throws(() => p.undici.current.dispatch({ origin, path: target, method: 'PUT' }, p.handler));
  assert.throws(() => p.undici.current.dispatch({ origin, path: target, method: 'GET' }, p.handler));
  assert.equal(p.writes, 12);
});

test('blocks an internal retry when request starts exceed the budget', () => {
  let observed = 0;
  const dispatcher = {
    dispatch(_options, handler) {
      for (let i = 0; i < 13; i++) {
        let aborted = false;
        handler.onRequestStart({
          abort: () => {
            aborted = true;
          },
        });
        if (!aborted) observed++;
      }
      return true;
    },
  };
  const undici = {
    getGlobalDispatcher: () => dispatcher,
    setGlobalDispatcher: (value) => {
      undici.current = value;
    },
  };
  installDeployGuard(undici, { origin, accountId, worker });
  const handler = { onRequestStart() {}, onResponseStart() {}, onResponseError() {} };
  undici.current.dispatch({ origin, path: target, method: 'PUT' }, handler);
  assert.equal(observed, 12);
  assert.throws(() => undici.current.dispatch({ origin, path: target, method: 'GET' }, handler));
});
