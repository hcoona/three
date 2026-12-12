import { ISSUER, OidcUnavailable, validAudience, verifyGithubOidc } from './github-oidc.js';
import { BROKER, brokerProfileFingerprint, sha256Hex } from './profile.js';

const AUDIENCE = 'urn:three:cloudflare-worker-deployer';
const MODULE = 'broker-v1.mjs';
const PROVIDER_TIMEOUT_MS = 60_000;
const REVISION = /^(?:[0-9a-f]{40}|[0-9a-f]{64})(?![\s\S])/;

class DependencyUnavailable extends Error {}

class ArtifactLookupFailure extends DependencyUnavailable {
  constructor(kind, status, rateLimited = false) {
    super('GitHub artifact lookup failed');
    this.kind = kind;
    this.status = status;
    this.rateLimited = rateLimited;
  }
}

function errorResponse(status, code, challenge) {
  const headers = { 'content-type': 'application/json' };
  if (challenge) {
    headers['www-authenticate'] = challenge;
  }
  return new Response(JSON.stringify(code ? { code } : {}), { status, headers });
}

function unavailable(error) {
  const response = errorResponse(503, 'dependency_unavailable');
  if (error instanceof ArtifactLookupFailure) {
    response.headers.set('cache-control', 'no-store');
    response.headers.set('x-three-artifact-failure', error.kind);
    if (error.status !== undefined) {
      response.headers.set('x-three-artifact-status', String(error.status));
    }
    if (error.rateLimited) {
      response.headers.set('x-three-artifact-rate-limited', 'true');
    }
  }
  return response;
}

function unknown() {
  return errorResponse(504, 'outcome_unknown');
}

function denied() {
  return errorResponse(403, 'denied', 'Bearer realm="three", error="insufficient_scope"');
}

export async function verifyGithubToken(token, fetchImpl = globalThis.fetch) {
  try {
    return await verifyGithubOidc(token, AUDIENCE, fetchImpl);
  } catch (error) {
    if (error instanceof OidcUnavailable) {
      throw new DependencyUnavailable();
    }
    throw error;
  }
}

function configured(env) {
  const names = [
    'GITHUB_OWNER',
    'GITHUB_REPO',
    'GITHUB_REPOSITORY_ID',
    'GITHUB_OWNER_ID',
    'GITHUB_WORKFLOW_REF',
    'GITHUB_SUBJECT',
    'CLOUDFLARE_ACCOUNT_ID',
    'CLOUDFLARE_API_TOKEN',
    'BROKER_PROFILE_REVISION',
    'BROKER_CONFIG_JSON',
  ];
  if (names.some((name) => typeof env[name] !== 'string' || !env[name])) {
    return false;
  }
  return (
    /^[A-Za-z0-9_.-]+$/.test(env.GITHUB_OWNER) &&
    /^[A-Za-z0-9_.-]+$/.test(env.GITHUB_REPO) &&
    /^[0-9]+$/.test(env.GITHUB_REPOSITORY_ID) &&
    /^[0-9]+$/.test(env.GITHUB_OWNER_ID) &&
    /^[0-9a-f]{32}$/.test(env.CLOUDFLARE_ACCOUNT_ID)
  );
}

function admittedIdentity(claims, env) {
  return (
    claims.repository === `${env.GITHUB_OWNER}/${env.GITHUB_REPO}` &&
    claims.repository_id === env.GITHUB_REPOSITORY_ID &&
    claims.repository_owner_id === env.GITHUB_OWNER_ID &&
    claims.workflow_ref === env.GITHUB_WORKFLOW_REF &&
    claims.sub === env.GITHUB_SUBJECT &&
    claims.ref === 'refs/heads/main' &&
    claims.event_name === 'workflow_dispatch' &&
    typeof claims.sha === 'string' &&
    REVISION.test(claims.sha) &&
    typeof claims.run_id === 'string' &&
    /^[0-9]+$/.test(claims.run_id)
  );
}

function parseBundle(body) {
  if (
    !body ||
    typeof body !== 'object' ||
    Array.isArray(body) ||
    Object.keys(body).length !== 2 ||
    typeof body.sourceRevision !== 'string' ||
    !REVISION.test(body.sourceRevision) ||
    typeof body.bundle !== 'string' ||
    body.bundle.length < 4
  ) {
    return null;
  }
  try {
    const binary = atob(body.bundle);
    if (btoa(binary) !== body.bundle) {
      return null;
    }
    const bytes = Uint8Array.from(binary, (character) => character.charCodeAt(0));
    new TextDecoder('utf-8', { fatal: true }).decode(bytes);
    return bytes;
  } catch {
    return null;
  }
}

async function readJson(fetchImpl, url, options) {
  let response;
  try {
    response = await fetchImpl(url, { ...options, signal: AbortSignal.timeout(PROVIDER_TIMEOUT_MS) });
    if (!response.ok) {
      throw new DependencyUnavailable();
    }
    return await response.json();
  } catch {
    throw new DependencyUnavailable();
  }
}

async function approvedArtifact(fetchImpl, env, claims, bytes) {
  const expected = `sha256:${await sha256Hex(bytes)}`;
  const profile = await brokerProfileFingerprint(
    env.CLOUDFLARE_ACCOUNT_ID,
    env.BROKER_PROFILE_REVISION,
    env.BROKER_CONFIG_JSON,
  );
  const artifactName = `broker-v1-${profile}.mjs`;
  const endpoint = `https://api.github.com/repos/${env.GITHUB_OWNER}/${env.GITHUB_REPO}/actions/runs/${claims.run_id}/artifacts?name=${artifactName}&per_page=100`;
  const signal = AbortSignal.timeout(PROVIDER_TIMEOUT_MS);
  let response;
  try {
    response = await fetchImpl(endpoint, {
      headers: {
        accept: 'application/vnd.github+json',
        'user-agent': 'three-cloudflare-worker-deployer',
      },
      signal,
    });
  } catch {
    throw new ArtifactLookupFailure('transport');
  }
  if (!response.ok) {
    const rateLimited =
      response.status === 429 ||
      (response.status === 403 &&
        (response.headers.get('x-ratelimit-remaining') === '0' || response.headers.has('retry-after')));
    throw new ArtifactLookupFailure('http', response.status, rateLimited);
  }
  let result;
  try {
    result = await response.json();
  } catch (error) {
    throw new ArtifactLookupFailure(error instanceof SyntaxError ? 'response-format' : 'transport', response.status);
  }
  if (!result || !Array.isArray(result.artifacts) || !Number.isInteger(result.total_count)) {
    throw new ArtifactLookupFailure('response-format', response.status);
  }
  if (result.total_count !== 1 || result.artifacts.length !== 1) {
    return false;
  }
  const artifact = result.artifacts[0];
  const run = artifact?.workflow_run;
  return (
    artifact?.name === artifactName &&
    artifact.expired === false &&
    artifact.digest === expected &&
    String(run?.id) === claims.run_id &&
    String(run?.repository_id) === env.GITHUB_REPOSITORY_ID &&
    String(run?.head_repository_id) === env.GITHUB_REPOSITORY_ID &&
    run?.head_sha === claims.sha
  );
}

function brokerMetadata(env) {
  try {
    const profile = JSON.parse(env.BROKER_CONFIG_JSON);
    if (
      !profile ||
      typeof profile !== 'object' ||
      Array.isArray(profile) ||
      Object.hasOwn(profile, 'main_module') ||
      Object.hasOwn(profile, 'modules') ||
      typeof profile.compatibility_date !== 'string' ||
      !/^\d{4}-\d{2}-\d{2}$/.test(profile.compatibility_date)
    ) {
      return null;
    }
    return { ...profile, main_module: MODULE };
  } catch {
    return null;
  }
}

function deploymentMatches(deployment, version) {
  return (
    deployment &&
    typeof deployment.id === 'string' &&
    deployment.id.length > 0 &&
    deployment.strategy === 'percentage' &&
    Array.isArray(deployment.versions) &&
    deployment.versions.length === 1 &&
    deployment.versions[0]?.version_id === version &&
    deployment.versions[0]?.percentage === 100
  );
}

function deploymentConflicts(deployment, version) {
  if (deployment.strategy !== undefined && deployment.strategy !== 'percentage') {
    return true;
  }
  if (deployment.versions === undefined) {
    return false;
  }
  if (!Array.isArray(deployment.versions) || deployment.versions.length !== 1) {
    return true;
  }
  const entry = deployment.versions[0];
  return (
    !entry ||
    (entry.version_id !== undefined && entry.version_id !== version) ||
    (entry.percentage !== undefined && entry.percentage !== 100)
  );
}

async function deploy(fetchImpl, env, metadata, bundle, revision) {
  const root = `https://api.cloudflare.com/client/v4/accounts/${env.CLOUDFLARE_ACCOUNT_ID}/workers/scripts/${BROKER}`;
  const versions = `https://api.cloudflare.com/client/v4/accounts/${env.CLOUDFLARE_ACCOUNT_ID}/workers/workers/${BROKER}/versions`;
  const headers = { authorization: `Bearer ${env.CLOUDFLARE_API_TOKEN}` };

  let uploaded;
  try {
    uploaded = await readJson(fetchImpl, `${versions}?deploy=false`, {
      method: 'POST',
      redirect: 'manual',
      headers: { ...headers, 'content-type': 'application/json' },
      body: JSON.stringify({
        ...metadata,
        modules: [{ name: MODULE, content_type: 'application/javascript+module', content_base64: bundle }],
      }),
    });
  } catch {
    return unavailable();
  }
  const version = uploaded?.result?.id;
  if (uploaded?.success !== true || typeof version !== 'string' || !version) {
    return unavailable();
  }

  let result;
  try {
    result = await readJson(fetchImpl, `${root}/deployments`, {
      method: 'POST',
      redirect: 'manual',
      headers: { ...headers, 'content-type': 'application/json' },
      body: JSON.stringify({
        strategy: 'percentage',
        versions: [{ version_id: version, percentage: 100 }],
      }),
    });
    if (result?.success !== true || typeof result.result?.id !== 'string' || !result.result.id) {
      return unknown();
    }
    const id = result.result.id;
    let deployment = result.result;
    if (!deploymentMatches(deployment, version)) {
      if (deploymentConflicts(deployment, version)) {
        return unknown();
      }
      const lookup = await readJson(fetchImpl, `${root}/deployments/${encodeURIComponent(id)}`, { headers });
      if (lookup?.success !== true || lookup.result?.id !== id) {
        return unknown();
      }
      deployment = lookup.result;
    }
    if (!deploymentMatches(deployment, version)) {
      return unknown();
    }
    return Response.json({
      sourceRevision: revision,
      workerVersionId: version,
      deploymentId: id,
    });
  } catch {
    return unknown();
  }
}

export function createDeployer({ fetch: fetchImpl = globalThis.fetch, verifyToken = verifyGithubToken } = {}) {
  return {
    async fetch(request, env) {
      const url = new URL(request.url);
      if (url.pathname !== '/v1/deployments' || request.method !== 'POST') {
        return new Response(null, { status: 404 });
      }
      const authorization = request.headers.get('authorization');
      if (!authorization) {
        return errorResponse(401, null, 'Bearer realm="three"');
      }
      const match = /^Bearer ([^\s]+)$/i.exec(authorization);
      if (!match) {
        return errorResponse(401, 'invalid_identity', 'Bearer realm="three", error="invalid_token"');
      }
      if (!configured(env)) {
        return unavailable();
      }
      let claims;
      try {
        claims = await verifyToken(match[1], fetchImpl);
      } catch (error) {
        if (error instanceof DependencyUnavailable) {
          return unavailable();
        }
        return errorResponse(401, 'invalid_identity', 'Bearer realm="three", error="invalid_token"');
      }
      if (!claims || claims.iss !== ISSUER || !validAudience(claims.aud, AUDIENCE)) {
        return errorResponse(401, 'invalid_identity', 'Bearer realm="three", error="invalid_token"');
      }
      if (!admittedIdentity(claims, env)) {
        return denied();
      }
      const contentType = request.headers.get('content-type')?.split(';', 1)[0].trim().toLowerCase();
      if (contentType !== 'application/json') {
        return errorResponse(400, 'invalid_request');
      }
      let body;
      try {
        body = await request.json();
      } catch {
        return errorResponse(400, 'invalid_request');
      }
      const bytes = parseBundle(body);
      if (!bytes) {
        return errorResponse(400, 'invalid_request');
      }
      if (body.sourceRevision !== claims.sha) {
        return denied();
      }
      const metadata = brokerMetadata(env);
      if (!metadata) {
        return unavailable();
      }
      try {
        if (!(await approvedArtifact(fetchImpl, env, claims, bytes))) {
          return denied();
        }
      } catch (error) {
        return unavailable(error);
      }
      return deploy(fetchImpl, env, metadata, body.bundle, body.sourceRevision);
    },
  };
}

export default createDeployer();
