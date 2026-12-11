import { OidcUnavailable, verifyGithubOidc } from '../../cloudflare-worker-deployer/src/github-oidc.js';

const AUDIENCE = 'urn:three:r2-oidc-broker';
const ENVIRONMENT = 'workflow-delivery-v3-r2-apt';
const RELEASE_WORKFLOW = 'hcoona/three/.github/workflows/workflow-delivery-v3-r2-apt-release.yml@refs/heads/main';
const PERMISSION = 'apt-publish';
const ACTIONS = ['GetObject', 'PutObject'];
const MAX_TTL_SECONDS = 4200;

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
    typeof env.R2_PARENT_API_TOKEN === 'string' &&
    env.R2_PARENT_API_TOKEN.length > 0 &&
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

function readChild(value) {
  if (
    !value ||
    typeof value.accessKeyId !== 'string' ||
    !/^[A-Za-z0-9]+$/.test(value.accessKeyId) ||
    typeof value.secretAccessKey !== 'string' ||
    typeof value.sessionToken !== 'string' ||
    !/^[A-Za-z0-9+=/_-]+$/.test(value.secretAccessKey) ||
    !/^[A-Za-z0-9+=/_-]+$/.test(value.sessionToken)
  ) {
    return null;
  }
  const { accessKeyId, secretAccessKey, sessionToken } = value;
  return { accessKeyId, secretAccessKey, sessionToken };
}

async function issue(env, scope, fetchImpl) {
  const url = `https://api.cloudflare.com/client/v4/accounts/${env.R2_ACCOUNT_ID}/r2/temp-access-credentials`;
  try {
    const response = await fetchImpl(url, {
      method: 'POST',
      redirect: 'error',
      signal: AbortSignal.timeout(10_000),
      headers: { authorization: `Bearer ${env.R2_PARENT_API_TOKEN}`, 'content-type': 'application/json' },
      body: JSON.stringify({
        bucket: scope.bucket,
        parentAccessKeyId: env.R2_PARENT_ACCESS_KEY_ID,
        actions: ACTIONS,
        ttlSeconds: scope.ttlSeconds,
      }),
    });
    if (!response.ok) {
      return null;
    }
    const payload = await response.json();
    return payload?.success === true ? readChild(payload.result) : null;
  } catch {
    return null;
  }
}

export async function exchange(request, env, fetchImpl = globalThis.fetch) {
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

  const submittedAt = Date.now();
  if (claims.exp * 1000 <= submittedAt) {
    return reply(401, 'invalid_identity', 'Bearer realm="three", error="invalid_token"');
  }

  const child = await issue(env, scope, fetchImpl);
  if (!child || Date.now() - submittedAt >= scope.ttlSeconds * 1000) {
    return reply(504, 'outcome_unknown');
  }
  return Response.json(child, { headers: { 'cache-control': 'no-store' } });
}

export default { fetch: (request, env) => exchange(request, env) };
