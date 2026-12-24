// @ts-check
// DEP-002: import the real output outside the source and dependency tree.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { copyFileSync, lstatSync, mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { env as deployerEnv, platform } from '../../worker-federation/tests/deployment.mjs';
import { env as brokerEnv, grant, handoff, publisher, signed } from '../../worker-federation/tests/handoff.mjs';

const origin = 'https://worker.example.invalid';
const clock = '/clock-diagnostic/' + 'a'.repeat(32);
const config = { BROKER_PUBLIC_ORIGIN: origin, BROKER_CLOCK_DIAGNOSTIC_PATH: clock };
const expected = {
  'deployer.mjs': [401, 404, 404],
  'broker-v1.mjs': [404, 503, 404],
  'broker-clock-diagnostic.mjs': [404, 404, 200],
};
let outbound = 0;
/** @type {typeof globalThis.fetch | undefined} */
let peer;
// The default Deployer captures fetch on import. Install the delegate first.
/**
 * @param {Parameters<typeof globalThis.fetch>[0]} url
 * @param {Parameters<typeof globalThis.fetch>[1]} [init]
 */
globalThis.fetch = (url, init) => {
  if (peer) return peer(url, init);
  outbound++;
  throw new Error('Unexpected dependency in an isolated Worker');
};
/**
 * Exercise the platform entry, not just the exported test seams.
 * @param {{fetch(req:Request, bindings:Record<string,string>):Promise<Response>}} deployer
 * @param {{fetch(req:Request, bindings:Record<string,string>):Promise<Response>}} broker
 * @param {Buffer} bytes
 */
async function mounted(deployer, broker, bytes) {
  const sourceRevision = '1'.repeat(40);
  const request = { sourceRevision, bundle: bytes.toString('base64') };
  const activation = { workerVersionId: 'v1', deploymentId: 'd1' };
  const { calls, provider, identity } = platform(
    {
      reviewedRevision: sourceRevision,
      reviewedBundleSha256: createHash('sha256').update(bytes).digest('hex'),
      activation,
    },
    { principal: 'deployment', request },
  );
  const start = Math.floor(Date.now() / 1000);
  const job = await signed({ ...identity, nbf: start - 1, exp: start + 120 });
  const jwks = 'https://token.actions.githubusercontent.com/.well-known/jwks';
  let lookups = 0;
  peer = async (url, options) => {
    if (String(url) !== jwks) return provider(url, options);
    lookups++;
    return Response.json({ keys: [job.key] });
  };
  const update = await deployer.fetch(
    new Request(origin + '/v1/deployments', {
      method: 'POST',
      headers: { authorization: 'Bearer ' + job.jwt, 'content-type': 'application/json' },
      body: JSON.stringify(request),
    }),
    deployerEnv,
  );
  assert.equal(update.status, 200, 'Deployer entry did not confirm the update');
  assert.deepEqual(await update.json(), { sourceRevision, ...activation });
  assert.deepEqual(calls, ['review', 'upload', 'send', 'apply']);
  assert.equal(lookups, 1);
  const now = Math.floor(Date.now() / 1000);
  const caller = await publisher(now);
  peer = async (url) => {
    if (String(url) !== jwks) {
      outbound++;
      throw new Error('Unexpected exchange dependency');
    }
    lookups++;
    return Response.json({ keys: [caller.key] });
  };
  const reply = await broker.fetch(caller.request, brokerEnv);
  const end = Math.floor(Date.now() / 1000);
  peer = undefined;
  assert.equal(reply.status, 200, 'Broker entry did not deliver the grant');
  assert.equal(lookups, 2);
  assert.equal(reply.headers.get('cache-control'), 'no-store');
  const child = grant(await reply.json(), 0, 1);
  assert.equal(child.bucket, 'publish-bucket');
  assert.deepEqual(child.actions, ['read', 'put']);
  assert.ok(now <= child.born && child.born <= end && end < child.ends);
  assert.equal(child.ends - child.born, 120);
  return [update.status, reply.status];
}

const tmp = mkdtempSync(join(tmpdir(), 'worker-artifacts-'));
try {
  assert.ok(lstatSync('dist').isDirectory());
  assert.deepEqual(readdirSync('dist').sort(), Object.keys(expected).sort());
  // The host receives one module, never the other two build outputs.
  /** @type {Record<string, string>} */
  const copies = {};
  for (const file of Object.keys(expected)) {
    const path = join('dist', file);
    assert.ok(lstatSync(path).isFile());
    copies[file] = join(mkdtempSync(join(tmp, 'module-')), file);
    copyFileSync(path, copies[file]);
  }
  /** @param {string} file */
  const artifact = (file) => import(pathToFileURL(copies[file]).href);
  /** @type {Record<string, number[]>} */
  const results = {};
  for (const file of Object.keys(expected)) {
    const { default: worker } = await artifact(file);
    const status = [];
    for (const [method, path, env] of /** @type {const} */ ([
      ['POST', '/v1/deployments', {}],
      ['POST', '/v1/credentials', {}],
      ['GET', clock, config],
    ])) {
      const reply = await worker.fetch(new Request(origin + path, { method }), env);
      status.push(reply.status);
      if (reply.status === 401) {
        assert.equal(reply.headers.get('www-authenticate'), 'Bearer realm="three"');
        assert.deepEqual(await reply.json(), {});
      } else if (reply.status === 503) {
        assert.deepEqual(await reply.json(), { code: 'dependency_unavailable' });
        assert.equal(reply.headers.get('cache-control'), 'no-store');
      } else if (reply.status === 200) {
        const { before, capturedAt, beforeReply, checkedAt, ...more } = await reply.json();
        assert.deepEqual(more, {});
        assert.ok(before < capturedAt && capturedAt <= beforeReply && beforeReply < checkedAt);
        assert.equal(reply.headers.get('cache-control'), 'no-store');
      } else {
        assert.equal(reply.status, 404);
        assert.equal(await reply.text(), '');
      }
    }
    results[file] = status;
  }
  assert.deepEqual(results, expected);
  const { createDeployer } = await artifact('deployer.mjs');
  const { exchange } = await artifact('broker-v1.mjs');
  const bytes = readFileSync(copies['broker-v1.mjs']);
  const observed = await handoff(createDeployer, exchange, bytes, 'inflight');
  assert.deepEqual(observed, {
    events: [
      'bootstrap',
      'base',
      'review',
      'upload',
      'send',
      'apply',
      'confirm',
      'route',
      'dispatch',
      'verifyKey',
      'restore',
      'base',
      'time1',
      'time2',
    ],
    status: 200,
    child: { bucket: 'publish-bucket', actions: ['read', 'put'], born: 1, ends: 3 },
  });
  const entries = await mounted(
    (await artifact('deployer.mjs')).default,
    (await artifact('broker-v1.mjs')).default,
    bytes,
  );
  assert.equal(outbound, 0);
  process.stdout.write(JSON.stringify({ node: process.version, outbound, results, observed, entries }) + '\n');
} finally {
  rmSync(tmp, { recursive: true, force: true });
}
