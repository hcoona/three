import { OidcUnavailable, verifyGithubOidc } from '../../cloudflare-worker-deployer/src/github-oidc.js';

const AUDIENCE = 'urn:three:r2-oidc-broker';
const ENVIRONMENT = 'workflow-delivery-v3-r2-apt';
const RELEASE_WORKFLOW = 'hcoona/three/.github/workflows/workflow-delivery-v3-r2-apt-release.yml@refs/heads/main';
const PERMISSION = 'apt-publish';
const ACTIONS = ['GetObject', 'PutObject'];
const MAX_TTL_SECONDS = 4200;
const CLOCK_MARGIN_MS = 250;
const encoder = new TextEncoder();

function base64url(bytes) {
  return btoa(String.fromCharCode(...bytes))
    .replaceAll('+', '-')
    .replaceAll('/', '_')
    .replace(/=+$/, '');
}

function encodeJson(value) {
  return base64url(encoder.encode(JSON.stringify(value)));
}

export async function observeClock() {
  // Require the clock to advance after yielding to the Worker timer.
  const before = Date.now();
  await new Promise((resolve) => setTimeout(resolve, 2));
  const after = Date.now();
  if (after <= before) throw new Error('Worker clock did not advance');
  return after;
}

function reply(status, code, challenge) {
  const headers = { 'cache-control': 'no-store' };
  if (challenge) {
    headers['www-authenticate'] = challenge;
  }
  return Response.json(code ? { code } : {}, { status, headers });
}

function validOrigin(origin) {
  try {
    return new URL(origin).origin === origin && origin.startsWith('https://');
  } catch {
    return false;
  }
}

function configured(env) {
  return (
    validOrigin(env.BROKER_PUBLIC_ORIGIN) &&
    /^[a-f0-9]{32}$/.test(env.R2_ACCOUNT_ID) &&
    typeof env.R2_BUCKET === 'string' &&
    /^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$/.test(env.R2_BUCKET) &&
    /^[a-f0-9]{32}$/.test(env.R2_PARENT_ACCESS_KEY_ID) &&
    typeof env.R2_PARENT_SECRET_ACCESS_KEY === 'string' &&
    /^[a-f0-9]{64}$/.test(env.R2_PARENT_SECRET_ACCESS_KEY) &&
    env.R2_PARENT_API_TOKEN === undefined &&
    /^[0-9]+$/.test(env.GITHUB_REPOSITORY_ID) &&
    /^[0-9]+$/.test(env.GITHUB_OWNER_ID) &&
    typeof env.GITHUB_SUBJECT === 'string' &&
    env.GITHUB_SUBJECT.length > 0
  );
}

function publisherIdentity(claims, env) {
  return (
    claims.repository === 'hcoona/three' &&
    claims.repository_id === env.GITHUB_REPOSITORY_ID &&
    claims.repository_owner_id === env.GITHUB_OWNER_ID &&
    claims.sub === env.GITHUB_SUBJECT &&
    claims.environment === ENVIRONMENT &&
    claims.workflow_ref === RELEASE_WORKFLOW &&
    claims.ref === 'refs/heads/main' &&
    claims.event_name === 'workflow_dispatch' &&
    claims.run_attempt === '1'
  );
}

function requestScope(body) {
  return (
    body !== null &&
    typeof body === 'object' &&
    Object.keys(body).length === 3 &&
    typeof body.bucket === 'string' &&
    body.permission === PERMISSION &&
    Number.isSafeInteger(body.ttlSeconds) &&
    body.ttlSeconds >= 1
  );
}

export async function issue(env, scope, issuedAt) {
  const accessKeyId = env.R2_PARENT_ACCESS_KEY_ID;
  const header = encodeJson({ alg: 'HS256', typ: 'JWT' });
  const payload = encodeJson({
    bucket: scope.bucket,
    actions: ACTIONS,
    sub: env.R2_ACCOUNT_ID,
    iss: accessKeyId,
    aud: `${env.R2_ACCOUNT_ID}.r2.cloudflarestorage.com`,
    iat: issuedAt,
    exp: issuedAt + scope.ttlSeconds,
  });
  const input = `${header}.${payload}`;
  const key = await crypto.subtle.importKey(
    'raw',
    encoder.encode(env.R2_PARENT_SECRET_ACCESS_KEY),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign'],
  );
  const signature = await crypto.subtle.sign('HMAC', key, encoder.encode(input));
  const jwt = `${input}.${base64url(new Uint8Array(signature))}`;
  const digest = await crypto.subtle.digest('SHA-256', encoder.encode(jwt));
  const secretAccessKey = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
  return { accessKeyId, secretAccessKey, sessionToken: btoa(`jwt/${jwt}`) };
}

export async function exchange(request, env, fetchImpl = globalThis.fetch, clock = observeClock) {
  const url = new URL(request.url);
  if (request.method !== 'POST' || url.pathname !== '/v1/credentials') {
    return new Response(null, { status: 404 });
  }
  if (!configured(env)) {
    return reply(503, 'dependency_unavailable');
  }
  if (url.origin !== env.BROKER_PUBLIC_ORIGIN) {
    return new Response(null, { status: 404 });
  }

  const token = /^Bearer ([A-Za-z0-9._-]+)$/i.exec(request.headers.get('authorization') ?? '')?.[1];
  if (!token) {
    return reply(401, undefined, 'Bearer realm="three"');
  }

  let claims;
  try {
    claims = await verifyGithubOidc(token, AUDIENCE, fetchImpl);
  } catch (error) {
    return error instanceof OidcUnavailable
      ? reply(503, 'dependency_unavailable')
      : reply(401, 'invalid_identity', 'Bearer realm="three", error="invalid_token"');
  }

  if (!publisherIdentity(claims, env)) {
    return reply(403, 'denied', 'Bearer realm="three", error="insufficient_scope"');
  }

  let scope;
  try {
    scope = await request.json();
  } catch {
    return reply(400, 'invalid_request');
  }
  if (!requestScope(scope)) {
    return reply(400, 'invalid_request');
  }
  if (scope.bucket !== env.R2_BUCKET || scope.ttlSeconds > MAX_TTL_SECONDS) {
    return reply(403, 'denied', 'Bearer realm="three", error="insufficient_scope"');
  }

  let capturedAt;
  try {
    capturedAt = await clock();
    if (!Number.isSafeInteger(capturedAt)) throw new Error('Invalid clock observation');
  } catch {
    return reply(503, 'dependency_unavailable');
  }
  const issuedAt = Math.floor(capturedAt / 1000);
  if (capturedAt - CLOCK_MARGIN_MS < claims.nbf * 1000 || capturedAt + CLOCK_MARGIN_MS >= claims.exp * 1000) {
    return reply(401, 'invalid_identity', 'Bearer realm="three", error="invalid_token"');
  }

  try {
    const child = await issue(env, scope, issuedAt);
    const committedAt = await clock();
    if (
      Number.isSafeInteger(committedAt) &&
      committedAt >= capturedAt &&
      committedAt + CLOCK_MARGIN_MS < (issuedAt + scope.ttlSeconds) * 1000
    ) {
      return Response.json(child, { headers: { 'cache-control': 'no-store' } });
    }
  } catch {
    // A failed observation or signing operation never exposes a child or key material.
  }
  return reply(504, 'outcome_unknown');
}

export default { fetch: (request, env) => exchange(request, env) };
