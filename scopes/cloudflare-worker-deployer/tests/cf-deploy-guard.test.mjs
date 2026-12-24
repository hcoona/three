// @ts-check
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'vitest';
import { installDeployGuard } from '../cli/cf-deploy-guard.mjs';

const accountId = 'a'.repeat(32);
const worker = 'three-cloudflare-worker-deployer';
const origin = 'https://api.cloudflare.com';
const target = `/client/v4/accounts/${accountId}/workers/scripts/${worker}`;

/**
 * @typedef {{abort(): void}} Control
 * @typedef {{onRequestStart(c: Control): void, onResponseStart(c: Control, status: number): void, onResponseError(): void}} Handler
 * @typedef {{dispatch(options: {origin: string, path: string, method: string, allowH2?: boolean}, handler: Handler): boolean}} Dispatcher
 */

/** @param {Dispatcher} dispatcher */
function installed(dispatcher) {
  /** @type {Dispatcher | undefined} */
  let current;
  const undici = {
    getGlobalDispatcher: () => dispatcher,
    /** @param {Dispatcher} value */
    setGlobalDispatcher(value) {
      current = value;
    },
    get current() {
      assert.ok(current);
      return current;
    },
  };
  installDeployGuard(undici, { origin, accountId, worker });
  return undici;
}

function setup(status = 200) {
  let writes = 0;
  let aborted = false;
  let forwarded = 0;
  /** @type {boolean | undefined} */
  let allowH2;
  /** @type {Dispatcher} */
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
  const undici = installed(dispatcher);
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
  /** @type {Dispatcher} */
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
  const undici = installed(dispatcher);
  const handler = { onRequestStart() {}, onResponseStart() {}, onResponseError() {} };
  undici.current.dispatch({ origin, path: target, method: 'PUT' }, handler);
  assert.equal(observed, 12);
  assert.throws(() => undici.current.dispatch({ origin, path: target, method: 'GET' }, handler));
});

// A handler can receive several physical starts from just one dispatch.
// Replay the same inputs checked against the GuardOracle output.
test('the transport follows each dispatch and start decision through stop', () => {
  /** @type {[string[], number[]][]} */
  const histories = JSON.parse(readFileSync(new URL('../verification/guard.json', import.meta.url), 'utf8'));
  assert.equal(histories.length, 8);
  for (const [plan, expected] of histories) {
    /** @type {Handler | undefined} */
    let issued;
    // A response can stop the guard while the next dispatch awaits its first start.
    /** @type {Handler | undefined} */
    let started;
    let forwarded = false;
    const guard = installed({
      dispatch(options, handler) {
        assert.equal(options.allowH2, false);
        if (options.method === 'PUT') issued = handler;
        forwarded = true;
        return true;
      },
    });
    const observer = {
      onRequestStart() {
        forwarded = true;
      },
      onResponseStart() {
        forwarded = true;
      },
      onResponseError() {},
    };
    const actual = plan.map((action) => {
      forwarded = false;
      let aborted = false;
      const control = {
        abort() {
          aborted = true;
        },
      };
      if (action === 'start') {
        assert.ok(issued);
        issued.onRequestStart(control);
        assert.equal(aborted, !forwarded);
        if (forwarded) started = issued;
      } else if (action === 'redirect' || action === 'failed') {
        assert.ok(started);
        if (action === 'redirect') {
          started.onResponseStart(control, 307);
          assert.equal(aborted, !forwarded);
        } else {
          started.onResponseError();
        }
      } else {
        assert.ok(['read', 'write', 'wrong'].includes(action));
        try {
          guard.current.dispatch(
            {
              origin,
              method: action === 'read' ? 'GET' : 'PUT',
              path: action === 'wrong' ? target + '-other' : target,
            },
            observer,
          );
        } catch (error) {
          assert.ok(error instanceof Error);
          assert.match(error.message, /^(Unexpected provider request|Deployment guard stopped)$/);
          assert.equal(forwarded, false);
        }
      }
      return Number(forwarded);
    });
    assert.deepEqual(actual, expected, plan.join(' '));
  }
});
