// @ts-check
import assert from 'node:assert/strict';
import { createHash, createHmac } from 'node:crypto';
import { deployment } from './deployment.mjs';

const minute = 60;
const origin = 'https://broker.example.invalid';
export const env = {
  BROKER_PUBLIC_ORIGIN: origin,
  R2_ACCOUNT_ID: 'a'.repeat(32),
  R2_BUCKET: 'example-publish',
  R2_PARENT_ACCESS_KEY_ID: 'b'.repeat(32),
  R2_PARENT_SECRET_ACCESS_KEY: 'c'.repeat(64),
  GITHUB_REPOSITORY_ID: '42',
  GITHUB_OWNER_ID: '7',
  GITHUB_SUBJECT: 'repo:hcoona/three:environment:workflow-delivery-v3-r2-apt',
};

/** @param {Record<string,unknown>} claims */
export async function signed(claims) {
  const pair = await crypto.subtle.generateKey(
    { name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' },
    true,
    ['sign', 'verify'],
  );
  const key = { ...(await crypto.subtle.exportKey('jwk', pair.publicKey)), kid: 'fixture' };
  const data = [{ alg: 'RS256', kid: key.kid }, claims]
    .map((x) => Buffer.from(JSON.stringify(x)).toString('base64url'))
    .join('.');
  const signature = await crypto.subtle.sign('RSASSA-PKCS1-v1_5', pair.privateKey, Buffer.from(data));
  const jwt = data + '.' + Buffer.from(signature).toString('base64url');
  return { key, jwt };
}

/** @param {number} epoch */
export async function publisher(epoch) {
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
    nbf: epoch - 1,
    exp: epoch + 2 * minute,
  };
  const { key, jwt } = await signed(claims);
  const request = new Request(origin + '/v1/credentials', {
    method: 'POST',
    headers: { authorization: 'Bearer ' + jwt, 'content-type': 'application/json' },
    body: JSON.stringify({ bucket: env.R2_BUCKET, permission: 'apt-publish', ttlSeconds: 2 * minute }),
  });
  return { key, request };
}

/**
 * Verify the synthetic vector independently. Pass only observed scope and times to TLC.
 * @param {Record<string,string>} child
 * @param {number} epoch
 */
export function grant(child, epoch, unit = minute) {
  assert.deepEqual(Object.keys(child).sort(), ['accessKeyId', 'secretAccessKey', 'sessionToken']);
  assert.ok(child.accessKeyId === env.R2_PARENT_ACCESS_KEY_ID);
  const raw = Buffer.from(child.sessionToken, 'base64').toString();
  assert.ok(raw.startsWith('jwt/') && Buffer.from(raw).toString('base64') === child.sessionToken);
  const jwt = raw.slice(4);
  const [header, body, signature, ...more] = jwt.split('.');
  assert.ok(more.length === 0 && signature);
  assert.ok(
    createHmac('sha256', env.R2_PARENT_SECRET_ACCESS_KEY)
      .update(header + '.' + body)
      .digest('base64url') === signature,
  );
  assert.ok(createHash('sha256').update(jwt).digest('hex') === child.secretAccessKey);
  assert.deepEqual(JSON.parse(Buffer.from(header, 'base64url').toString()), { alg: 'HS256', typ: 'JWT' });
  const { bucket, actions, iat, exp, ...fixed } = JSON.parse(Buffer.from(body, 'base64url').toString());
  assert.deepEqual(fixed, {
    sub: env.R2_ACCOUNT_ID,
    iss: env.R2_PARENT_ACCESS_KEY_ID,
    aud: env.R2_ACCOUNT_ID + '.r2.cloudflarestorage.com',
  });
  assert.ok(Array.isArray(actions) && actions.length === 2 && new Set(actions).size === 2);
  assert.ok(Number.isSafeInteger(iat) && Number.isSafeInteger(exp));
  return {
    bucket: bucket === env.R2_BUCKET ? 'publish-bucket' : 'other',
    actions: actions.map((op) => (op === 'GetObject' ? 'read' : op === 'PutObject' ? 'put' : 'other')),
    born: (iat - epoch) / unit,
    ends: (exp - epoch) / unit,
  };
}

/**
 * In-memory control plane. Only route v1 to the real exchange handler.
 * Keep the observed order separate from the model's inferred internal steps.
 * @param {import('./deployment.mjs').Factory} createDeployer
 * @param {typeof import('../../r2-oidc-broker/src/index.js').exchange} exchange
 * @param {Buffer} bytes
 * @param {string} scenario
 */
export async function handoff(createDeployer, exchange, bytes, scenario) {
  const sourceRevision = '1'.repeat(40);
  const activation = { workerVersionId: 'v1', deploymentId: 'd1' };
  const review = {
    reviewedRevision: sourceRevision,
    reviewedBundleSha256: createHash('sha256').update(bytes).digest('hex'),
    activation,
  };
  const requestBody = { sourceRevision, bundle: bytes.toString('base64') };
  const lose = scenario === 'uncertain';
  const response = await deployment(createDeployer, review, { principal: 'deployment', request: requestBody }, lose);
  const events = ['bootstrap', 'base', ...response.calls];
  if (lose) {
    assert.equal(response.status, 504);
    assert.deepEqual(response.body, { code: 'outcome_unknown' });
    assert.deepEqual(response.calls, ['review', 'upload', 'send']);
    // A pending command completes in the controlled platform after reply loss.
    events.push('unknown', 'apply');
  } else {
    assert.equal(response.status, 200);
    assert.deepEqual(response.body, { sourceRevision, ...activation });
    assert.deepEqual(response.calls, ['review', 'upload', 'send', 'apply']);
    events.push('confirm');
  }
  if (scenario === 'lateRoute') events.push('restore');
  events.push('route');
  const epoch = Math.floor(Date.now() / 1000);
  const { key, request } = await publisher(epoch);
  /** @type {typeof globalThis.fetch} */
  const keys = async (url) => {
    assert.equal(String(url), 'https://token.actions.githubusercontent.com/.well-known/jwks');
    events.push('verifyKey');
    // The request has entered this image but verification has not finished.
    if (scenario === 'inflight') events.push('restore', 'base');
    return Response.json({ keys: [key] });
  };
  const stale = scenario === 'stale';
  const expired = scenario === 'expired';
  const ticks = stale ? [2] : [1, expired ? 3 : 2];
  const clock = async () => {
    const tick = ticks.shift();
    assert.ok(tick !== undefined);
    events.push('time' + tick);
    return (epoch + minute * tick) * 1000;
  };
  events.push('dispatch');
  const result = await exchange(request, env, keys, clock);
  const payload = await result.json();
  assert.equal(result.headers.get('cache-control'), 'no-store');
  assert.deepEqual(ticks, []);
  if (stale || expired) {
    assert.equal(result.status, stale ? 401 : 504);
    assert.deepEqual(payload, { code: stale ? 'invalid_identity' : 'outcome_unknown' });
    return { events, status: result.status };
  }
  assert.equal(result.status, 200);
  return { events, status: result.status, child: grant(payload, epoch) };
}
