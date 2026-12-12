import assert from 'node:assert/strict';
import { createHash, webcrypto } from 'node:crypto';
import test from 'node:test';

import { createDeployer, verifyGithubToken } from '../../../../src/private/app/cloudflare-worker-deployer/src/index.js';

const revision = '1'.repeat(40);
const candidate = 'export default { fetch() { return new Response("v1"); } };\n';
const bundle = Buffer.from(candidate).toString('base64');
const digest = createHash('sha256').update(candidate).digest('hex');
const versionId = 'worker-version-from-upload';
const deploymentId = 'deployment-from-activation';

const env = {
  GITHUB_OWNER: 'hcoona',
  GITHUB_REPO: 'three',
  GITHUB_REPOSITORY_ID: '42',
  GITHUB_OWNER_ID: '7',
  GITHUB_WORKFLOW_REF: 'hcoona/three/.github/workflows/r2-oidc-broker-deploy.yml@refs/heads/main',
  GITHUB_SUBJECT: 'repo:hcoona/three:environment:r2-oidc-broker-deploy',
  CLOUDFLARE_ACCOUNT_ID: 'a'.repeat(32),
  CLOUDFLARE_API_TOKEN: 'fake-cloudflare-token',
  BROKER_PROFILE_REVISION: 'profile-1',
  BROKER_CONFIG_JSON: JSON.stringify({
    compatibility_date: '2025-01-01',
    bindings: [],
  }),
};

const claims = {
  iss: 'https://token.actions.githubusercontent.com',
  aud: 'urn:three:cloudflare-worker-deployer',
  repository: 'hcoona/three',
  repository_id: env.GITHUB_REPOSITORY_ID,
  repository_owner_id: env.GITHUB_OWNER_ID,
  workflow_ref: env.GITHUB_WORKFLOW_REF,
  sub: env.GITHUB_SUBJECT,
  sha: revision,
  run_id: '1001',
  run_attempt: '1',
  ref: 'refs/heads/main',
  event_name: 'workflow_dispatch',
};

function artifactName(
  configuration = env.BROKER_CONFIG_JSON,
  accountId = env.CLOUDFLARE_ACCOUNT_ID,
  profileRevision = env.BROKER_PROFILE_REVISION,
) {
  const binding = JSON.stringify([
    'three-broker-profile-v1',
    accountId,
    'three-r2-oidc-broker',
    profileRevision,
    configuration,
  ]);
  const profile = createHash('sha256').update(binding, 'utf8').digest('hex');
  return `broker-v1-${profile}.mjs`;
}

function artifact(overrides = {}) {
  return {
    id: 91,
    name: artifactName(),
    expired: false,
    digest: `sha256:${digest}`,
    workflow_run: {
      id: 1001,
      repository_id: 42,
      head_repository_id: 42,
      head_sha: revision,
    },
    ...overrides,
  };
}

function json(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  });
}

test('the temporary artifact token reaches only the matching run artifact query without redirects', async () => {
  const h = harness();
  const credential = 'fixture-artifact-token';
  const response = await h.worker.fetch(request(undefined, { 'x-three-github-artifact-token': credential }), {
    ...env,
    GITHUB_ARTIFACT_TOKEN_RUN_ID: claims.run_id,
  });
  assert.equal(response.status, 200);
  const authorized = h.calls.filter(
    (call) => new Headers(call.init.headers).get('authorization') === `Bearer ${credential}`,
  );
  assert.equal(authorized.length, 1);
  const [lookup] = authorized;
  assert.equal(lookup.url.origin, 'https://api.github.com');
  assert.equal(lookup.url.pathname, '/repos/hcoona/three/actions/runs/1001/artifacts');
  assert.equal(lookup.init.redirect, 'manual');
});

for (const status of [206, 301, 302, 303, 307, 308]) {
  test(`rejects HTTP ${status} before accepting even matching artifact metadata`, async () => {
    const h = harness({
      onGithub() {
        const response = json({ total_count: 1, artifacts: [artifact()] }, status);
        response.headers.set('location', 'https://other.example.invalid/');
        return response;
      },
    });
    const result = await h.worker.fetch(request(undefined, { 'x-three-github-artifact-token': 'fixture' }), {
      ...env,
      GITHUB_ARTIFACT_TOKEN_RUN_ID: claims.run_id,
    });
    await expectResult(result, 503, { code: 'dependency_unavailable' });
    assert.equal(h.calls.length, 1);
    const [lookup] = h.calls;
    assert.equal(lookup.url.hostname, 'api.github.com');
    assert.equal(new Request(lookup.url, lookup.init).redirect, 'manual');
  });
}

for (const [name, role, run, token] of [
  ['a different run', claims, '1002', 'fixture-artifact-token'],
  ['a workflow rerun', { ...claims, run_attempt: '2' }, '1001', 'fixture-artifact-token'],
  ['an unbound token', claims, undefined, 'fixture-artifact-token'],
  ['a missing token', claims, '1001', undefined],
  ['a malformed token', claims, '1001', 'invalid token'],
  ['an untrusted workflow', { ...claims, workflow_ref: 'untrusted' }, '1001', 'fixture-artifact-token'],
]) {
  test(`refuses temporary artifact lookup for ${name}`, async () => {
    const h = harness({ claims: role });
    const response = await h.worker.fetch(request(undefined, token ? { 'x-three-github-artifact-token': token } : {}), {
      ...env,
      GITHUB_ARTIFACT_TOKEN_RUN_ID: run,
    });
    await expectResult(response, 403, { code: 'denied' }, 'Bearer realm="three", error="insufficient_scope"');
    assert.equal(h.calls.length, 0);
  });
}

function request(body = { sourceRevision: revision, bundle }, headers = {}) {
  return new Request('https://deployer.example.invalid/v1/deployments', {
    method: 'POST',
    headers: { 'content-type': 'application/json', authorization: 'Bearer fake-token', ...headers },
    body: typeof body === 'string' ? body : JSON.stringify(body),
  });
}

function cloudflareDeployment(overrides = {}) {
  return {
    id: deploymentId,
    strategy: 'percentage',
    versions: [{ version_id: versionId, percentage: 100 }],
    ...overrides,
  };
}

// A 307/308 preserves the method and body when Fetch follows the location.
function redirectingProvider(call, status, followed, success) {
  const request = new Request(call.url, call.init);
  const location = 'https://api.cloudflare.com/redirected-write';
  if (request.redirect === 'follow') {
    followed.push({ method: request.method, location });
    return json(success);
  }
  if (request.redirect === 'error') throw new TypeError('Unexpected redirect');
  return new Response(null, { status, headers: { location } });
}

function harness(options = {}) {
  const calls = [];
  const fetch = async (input, init = {}) => {
    const url = new URL(typeof input === 'string' || input instanceof URL ? input : input.url);
    const method = init.method ?? (input instanceof Request ? input.method : 'GET');
    const call = { url, method, init };
    calls.push(call);

    if (url.hostname === 'token.actions.githubusercontent.com') {
      assert.equal(url.pathname, '/.well-known/jwks');
      if (options.jwksFailure) throw new Error('JWKS unavailable');
      return options.jwksResponse ?? json(options.jwks);
    }
    if (url.hostname === 'api.github.com') {
      if (options.onGithub) return options.onGithub(call);
      if (options.githubFailure) throw new Error('GitHub unavailable');
      return options.githubResponse ?? json({ total_count: 1, artifacts: [artifact()] });
    }

    assert.equal(url.hostname, 'api.cloudflare.com');
    if (url.pathname.endsWith('/versions')) {
      if (options.onUpload) return options.onUpload(call);
      if (options.uploadFailure) throw new Error('Upload unavailable');
      return options.uploadResponse ?? json({ success: true, result: { id: versionId } });
    }
    if (url.pathname.endsWith('/deployments')) {
      if (options.onActivation) return options.onActivation(call);
      if (options.activationFailure) throw new Error('Activation response lost');
      return options.activationResponse ?? json({ success: true, result: cloudflareDeployment() });
    }
    if (url.pathname.endsWith(`/deployments/${deploymentId}`)) {
      if (options.onConfirmation) return options.onConfirmation(call);
      if (options.confirmationFailure) throw new Error('Confirmation unavailable');
      return options.confirmationResponse ?? json({ success: true, result: cloudflareDeployment() });
    }
    assert.fail(`Unexpected provider request: ${method} ${url}`);
  };

  const worker = createDeployer({
    fetch,
    verifyToken: options.verifyToken ?? (async () => options.claims ?? claims),
  });
  return {
    calls,
    worker,
    cloudflareCalls: () => calls.filter((call) => call.url.hostname === 'api.cloudflare.com'),
  };
}

async function withSyntheticDeadlines(body) {
  const originalTimeout = AbortSignal.timeout;
  const deadlines = [];
  AbortSignal.timeout = (milliseconds) => {
    const controller = new AbortController();
    deadlines.push({ milliseconds, controller });
    return controller.signal;
  };
  try {
    await body(deadlines);
  } finally {
    AbortSignal.timeout = originalTimeout;
  }
}

function stalledJsonBody(call, deadlines) {
  const deadline = deadlines.find((item) => item.controller.signal === call.init.signal);
  assert.ok(deadline, 'provider request must carry its deadline signal');
  const signal = deadline.controller.signal;
  const stream = new ReadableStream({
    start(controller) {
      signal.addEventListener('abort', () => controller.error(signal.reason), { once: true });
      queueMicrotask(() => deadline.controller.abort(new Error('synthetic deadline')));
    },
  });
  return new Response(stream, { status: 200, headers: { 'content-type': 'application/json' } });
}

async function makeSigner() {
  const keys = await webcrypto.subtle.generateKey(
    {
      name: 'RSASSA-PKCS1-v1_5',
      modulusLength: 2048,
      publicExponent: new Uint8Array([1, 0, 1]),
      hash: 'SHA-256',
    },
    true,
    ['sign', 'verify'],
  );
  const publicKey = await webcrypto.subtle.exportKey('jwk', keys.publicKey);
  const jwks = { keys: [{ ...publicKey, kid: 'test-key', alg: 'RS256', use: 'sig' }] };
  return {
    jwks,
    async sign(payload, signingKeys = keys) {
      const header = Buffer.from(JSON.stringify({ alg: 'RS256', kid: 'test-key', typ: 'JWT' })).toString('base64url');
      const body = Buffer.from(JSON.stringify(payload)).toString('base64url');
      const signature = await webcrypto.subtle.sign(
        'RSASSA-PKCS1-v1_5',
        signingKeys.privateKey,
        Buffer.from(`${header}.${body}`),
      );
      return `${header}.${body}.${Buffer.from(signature).toString('base64url')}`;
    },
  };
}

async function expectResult(response, status, body, challenge) {
  assert.equal(response.status, status);
  assert.deepEqual(await response.json(), body);
  if (challenge) assert.equal(response.headers.get('www-authenticate'), challenge);
}

test('an approved candidate yields its own confirmed single-version deployment receipt', async () => {
  const h = harness();
  const response = await h.worker.fetch(request(), env);
  await expectResult(response, 200, {
    sourceRevision: revision,
    workerVersionId: versionId,
    deploymentId,
  });

  const github = h.calls.find((call) => call.url.hostname === 'api.github.com');
  assert.equal(github.url.pathname, '/repos/hcoona/three/actions/runs/1001/artifacts');
  assert.equal(github.url.searchParams.get('name'), artifactName());

  const cloudflare = h.cloudflareCalls();
  assert.equal(cloudflare.length, 2);
  const upload = cloudflare[0];
  assert.equal(upload.method, 'POST');
  assert.equal(
    upload.url.pathname,
    `/client/v4/accounts/${env.CLOUDFLARE_ACCOUNT_ID}/workers/workers/three-r2-oidc-broker/versions`,
  );
  assert.equal(upload.url.searchParams.get('deploy'), 'false');
  assert.equal(new Headers(upload.init.headers).get('authorization'), 'Bearer fake-cloudflare-token');
  assert.equal(new Headers(upload.init.headers).get('content-type'), 'application/json');
  const metadata = JSON.parse(upload.init.body);
  assert.equal(metadata.main_module, 'broker-v1.mjs');
  assert.equal(metadata.compatibility_date, '2025-01-01');
  assert.deepEqual(metadata.modules, [
    { name: 'broker-v1.mjs', content_type: 'application/javascript+module', content_base64: bundle },
  ]);
  assert.equal(Buffer.from(metadata.modules[0].content_base64, 'base64').toString('utf8'), candidate);

  const activation = cloudflare[1];
  assert.equal(activation.method, 'POST');
  assert.equal(
    activation.url.pathname,
    `/client/v4/accounts/${env.CLOUDFLARE_ACCOUNT_ID}/workers/scripts/three-r2-oidc-broker/deployments`,
  );
  const activationBody = JSON.parse(activation.init.body);
  assert.equal(activationBody.strategy, 'percentage');
  assert.deepEqual(activationBody.versions, [{ version_id: versionId, percentage: 100 }]);
});

test('deploys an initial version and a later update to a provisioned Worker', async () => {
  const versions = new Set();
  const previousSelections = [];
  let selected = null;
  const h = harness({
    onUpload: () => {
      const version = `version-${versions.size + 1}`;
      versions.add(version);
      return json({ success: true, result: { id: version } });
    },
    onActivation: (call) => {
      const allocation = JSON.parse(call.init.body).versions;
      assert.equal(allocation.length, 1);
      assert.equal(allocation[0].percentage, 100);
      assert.ok(versions.has(allocation[0].version_id));
      previousSelections.push(selected);
      selected = allocation[0].version_id;
      return json({
        success: true,
        result: cloudflareDeployment({
          id: `deployment-${previousSelections.length}`,
          versions: allocation,
        }),
      });
    },
  });

  await expectResult(await h.worker.fetch(request(), env), 200, {
    sourceRevision: revision,
    workerVersionId: 'version-1',
    deploymentId: 'deployment-1',
  });
  await expectResult(await h.worker.fetch(request(), env), 200, {
    sourceRevision: revision,
    workerVersionId: 'version-2',
    deploymentId: 'deployment-2',
  });
  assert.deepEqual(previousSelections, [null, 'version-1']);
  assert.equal(selected, 'version-2');
});

test('verifies a real RS256 GitHub-shaped JWT using the trusted JWKS', async () => {
  const signer = await makeSigner();
  const token = await signer.sign({ ...claims, iat: 1, nbf: 1, exp: 4102444800 });
  const h = harness({ jwks: signer.jwks, verifyToken: verifyGithubToken });
  const response = await h.worker.fetch(request(undefined, { authorization: `Bearer ${token}` }), env);
  await expectResult(response, 200, { sourceRevision: revision, workerVersionId: versionId, deploymentId });
  assert.equal(h.calls.filter((call) => call.url.hostname === 'token.actions.githubusercontent.com').length, 1);
});

for (const [name, overrides] of [
  ['expired token', { exp: 1 }],
  ['wrong audience', { aud: 'urn:three:r2-oidc-broker' }],
  ['extra audience', { aud: ['urn:three:cloudflare-worker-deployer', 'other'] }],
  ['wrong issuer', { iss: 'https://attacker.example.invalid' }],
  ['future not-before', { nbf: 4102444800 }],
]) {
  test(`a real JWT with ${name} is rejected before Cloudflare`, async () => {
    const signer = await makeSigner();
    const token = await signer.sign({ ...claims, iat: 1, nbf: 1, exp: 4102444800, ...overrides });
    const h = harness({ jwks: signer.jwks, verifyToken: verifyGithubToken });
    const response = await h.worker.fetch(request(undefined, { authorization: `Bearer ${token}` }), env);
    await expectResult(response, 401, { code: 'invalid_identity' }, 'Bearer realm="three", error="invalid_token"');
    assert.equal(h.cloudflareCalls().length, 0);
  });
}

test('an unavailable JWKS produces 503 and no deployment', async () => {
  const signer = await makeSigner();
  const token = await signer.sign({ ...claims, iat: 1, nbf: 1, exp: 4102444800 });
  const h = harness({ jwksFailure: true, verifyToken: verifyGithubToken });
  const response = await h.worker.fetch(request(undefined, { authorization: `Bearer ${token}` }), env);
  await expectResult(response, 503, { code: 'dependency_unavailable' });
  assert.equal(h.cloudflareCalls().length, 0);
});

test('a malformed JWKS response produces 503 and no deployment', async () => {
  const signer = await makeSigner();
  const token = await signer.sign({ ...claims, iat: 1, nbf: 1, exp: 4102444800 });
  const h = harness({
    jwksResponse: new Response('{', { headers: { 'content-type': 'application/json' } }),
    verifyToken: verifyGithubToken,
  });
  const response = await h.worker.fetch(request(undefined, { authorization: `Bearer ${token}` }), env);
  await expectResult(response, 503, { code: 'dependency_unavailable' });
  assert.equal(h.cloudflareCalls().length, 0);
});

test('rejects a JWT whose signature was made with another key', async () => {
  const signer = await makeSigner();
  const other = await makeSigner();
  const token = await other.sign({ ...claims, iat: 1, nbf: 1, exp: 4102444800 });
  const h = harness({ jwks: signer.jwks, verifyToken: verifyGithubToken });
  const response = await h.worker.fetch(request(undefined, { authorization: `Bearer ${token}` }), env);
  await expectResult(response, 401, { code: 'invalid_identity' }, 'Bearer realm="three", error="invalid_token"');
  assert.equal(h.cloudflareCalls().length, 0);
});

test('rejects a malformed bearer value with an invalid-token challenge', async () => {
  const h = harness();
  const response = await h.worker.fetch(request(undefined, { authorization: 'Basic fake-token' }), env);
  await expectResult(response, 401, { code: 'invalid_identity' }, 'Bearer realm="three", error="invalid_token"');
  assert.equal(h.calls.length, 0);
});

test('accepts JSON requests with a UTF-8 charset', async () => {
  const h = harness();
  const response = await h.worker.fetch(request(undefined, { 'content-type': 'application/json; charset=utf-8' }), env);
  await expectResult(response, 200, { sourceRevision: revision, workerVersionId: versionId, deploymentId });
});

test('rejects text/plain even when its bytes form valid JSON', async () => {
  const h = harness();
  const response = await h.worker.fetch(request(undefined, { 'content-type': 'text/plain' }), env);
  await expectResult(response, 400, { code: 'invalid_request' });
  assert.equal(h.cloudflareCalls().length, 0);
});

test('rejects a request with no Content-Type before contacting Cloudflare', async () => {
  const h = harness();
  const incoming = new Request('https://deployer.example.invalid/v1/deployments', {
    method: 'POST',
    headers: { authorization: 'Bearer fake-token' },
    body: new TextEncoder().encode(JSON.stringify({ sourceRevision: revision, bundle })),
  });
  assert.equal(incoming.headers.has('content-type'), false);
  const response = await h.worker.fetch(incoming, env);
  await expectResult(response, 400, { code: 'invalid_request' });
  assert.equal(h.cloudflareCalls().length, 0);
});

for (const [name, method, path] of [
  ['another path', 'POST', '/v1/other'],
  ['another method', 'GET', '/v1/deployments'],
]) {
  test(`does not expose deployment on ${name}`, async () => {
    const h = harness();
    const response = await h.worker.fetch(new Request(`https://deployer.example.invalid${path}`, { method }), env);
    assert.equal(response.status, 404);
    assert.equal(h.calls.length, 0);
  });
}

test('missing credentials produce a realm challenge without contacting providers', async () => {
  const h = harness();
  const response = await h.worker.fetch(request(undefined, { authorization: '' }), env);
  await expectResult(response, 401, {}, 'Bearer realm="three"');
  assert.equal(h.calls.length, 0);
});

test('invalid bearer identity is rejected with the invalid-token challenge', async () => {
  const h = harness({
    verifyToken: async () => {
      throw new Error('Invalid JWT');
    },
  });
  const response = await h.worker.fetch(request(), env);
  await expectResult(response, 401, { code: 'invalid_identity' }, 'Bearer realm="three", error="invalid_token"');
  assert.equal(h.calls.length, 0);
});

for (const [name, replacement] of [
  ['repository', { repository_id: '43' }],
  ['repository owner', { repository_owner_id: '8' }],
  ['environment subject', { sub: 'repo:hcoona/three:environment:other' }],
  ['workflow', { workflow_ref: 'hcoona/three/.github/workflows/other.yml@refs/heads/main' }],
  ['branch', { ref: 'refs/heads/other' }],
  ['event', { event_name: 'push' }],
  ['non-numeric run', { run_id: '../1001' }],
  ['source revision', { sha: '2'.repeat(40) }],
]) {
  test(`unauthorized ${name} never reaches Cloudflare`, async () => {
    const h = harness({ claims: { ...claims, ...replacement } });
    const response = await h.worker.fetch(request(), env);
    await expectResult(response, 403, { code: 'denied' }, 'Bearer realm="three", error="insufficient_scope"');
    assert.equal(h.cloudflareCalls().length, 0);
  });
}

for (const [name, body] of [
  ['malformed JSON', '{'],
  ['missing bundle', { sourceRevision: revision }],
  ['missing revision', { bundle }],
  ['caller-selected target', { sourceRevision: revision, bundle, target: 'other' }],
  ['caller-selected configuration', { sourceRevision: revision, bundle, config: {} }],
  ['upper-case revision', { sourceRevision: 'A'.repeat(40), bundle }],
  ['newline after revision', { sourceRevision: `${revision}\n`, bundle }],
  ['bad base64', { sourceRevision: revision, bundle: '!!!!' }],
  ['noncanonical base64', { sourceRevision: revision, bundle: 'Zh==' }],
  ['newline after bundle', { sourceRevision: revision, bundle: `${bundle}\n` }],
  ['invalid UTF-8', { sourceRevision: revision, bundle: '/w==' }],
]) {
  test(`rejects ${name} before uploading`, async () => {
    const h = harness();
    const response = await h.worker.fetch(request(body), env);
    await expectResult(response, 400, { code: 'invalid_request' });
    assert.equal(h.cloudflareCalls().length, 0);
  });
}

test('rejects a large malformed base64 bundle without throwing or contacting providers', async () => {
  const h = harness();
  const response = await h.worker.fetch(
    request({ sourceRevision: revision, bundle: `${'A'.repeat(8_000_000)}!` }),
    env,
  );
  await expectResult(response, 400, { code: 'invalid_request' });
  assert.equal(h.calls.length, 0);
});

for (const [name, records, total] of [
  ['missing candidate', [], 0],
  ['expired candidate', [artifact({ expired: true })], 1],
  ['different file', [artifact({ name: 'other.mjs' })], 1],
  ['different digest', [artifact({ digest: `sha256:${'2'.repeat(64)}` })], 1],
  ['missing digest', [artifact({ digest: null })], 1],
  ['different run', [artifact({ workflow_run: { ...artifact().workflow_run, id: 1002 } })], 1],
  ['different repository', [artifact({ workflow_run: { ...artifact().workflow_run, repository_id: 43 } })], 1],
  [
    'different head repository',
    [artifact({ workflow_run: { ...artifact().workflow_run, head_repository_id: 43 } })],
    1,
  ],
  ['different source', [artifact({ workflow_run: { ...artifact().workflow_run, head_sha: '2'.repeat(40) } })], 1],
  ['duplicate candidates', [artifact(), artifact({ id: 92 })], 2],
]) {
  test(`rejects ${name} without uploading`, async () => {
    const h = harness({ githubResponse: json({ total_count: total, artifacts: records }) });
    const response = await h.worker.fetch(request(), env);
    await expectResult(response, 403, { code: 'denied' }, 'Bearer realm="three", error="insufficient_scope"');
    assert.equal(h.cloudflareCalls().length, 0);
  });
}

test('returns 503 when GitHub metadata is unavailable before upload', async () => {
  const h = harness({ githubFailure: true });
  await expectResult(await h.worker.fetch(request(), env), 503, { code: 'dependency_unavailable' });
  assert.equal(h.cloudflareCalls().length, 0);
});

test('a stalled GitHub response body reaches its deadline before upload', async () => {
  await withSyntheticDeadlines(async (deadlines) => {
    const h = harness({ onGithub: (call) => stalledJsonBody(call, deadlines) });
    await expectResult(await h.worker.fetch(request(), env), 503, { code: 'dependency_unavailable' });
    assert.equal(deadlines.length, 1);
    assert.equal(deadlines[0].milliseconds, 60_000);
    assert.equal(h.calls[0].init.signal, deadlines[0].controller.signal);
    assert.equal(h.calls.length, 1);
    assert.equal(h.cloudflareCalls().length, 0);
  });
});

test('rejects a validly encoded but substituted bundle for the same signed source', async () => {
  const h = harness();
  const altered = Buffer.from('export default { fetch() { return new Response("other"); } };\n').toString('base64');
  const response = await h.worker.fetch(request({ sourceRevision: revision, bundle: altered }), env);
  await expectResult(response, 403, { code: 'denied' }, 'Bearer realm="three", error="insufficient_scope"');
  assert.equal(h.cloudflareCalls().length, 0);
});

test('returns 503 for a malformed GitHub metadata response', async () => {
  const h = harness({ githubResponse: json({ total_count: 1 }) });
  await expectResult(await h.worker.fetch(request(), env), 503, { code: 'dependency_unavailable' });
  assert.equal(h.cloudflareCalls().length, 0);
});

test('returns 503 for invalid JSON from the GitHub metadata service', async () => {
  const h = harness({ githubResponse: new Response('{', { headers: { 'content-type': 'application/json' } }) });
  await expectResult(await h.worker.fetch(request(), env), 503, { code: 'dependency_unavailable' });
  assert.equal(h.cloudflareCalls().length, 0);
});

test('rejects a body revision different from the authenticated GitHub run', async () => {
  const h = harness();
  const response = await h.worker.fetch(request({ sourceRevision: '2'.repeat(40), bundle }), env);
  await expectResult(response, 403, { code: 'denied' }, 'Bearer realm="three", error="insufficient_scope"');
  assert.equal(h.cloudflareCalls().length, 0);
});

test('accepts an approved full 64-character Git object ID', async () => {
  const longRevision = '1'.repeat(64);
  const record = artifact({ workflow_run: { ...artifact().workflow_run, head_sha: longRevision } });
  const h = harness({
    claims: { ...claims, sha: longRevision },
    githubResponse: json({ total_count: 1, artifacts: [record] }),
  });
  const response = await h.worker.fetch(request({ sourceRevision: longRevision, bundle }), env);
  await expectResult(response, 200, {
    sourceRevision: longRevision,
    workerVersionId: versionId,
    deploymentId,
  });
});

test('rejects the previous candidate when the server Broker configuration changes', async () => {
  const changed = JSON.stringify({ compatibility_date: '2025-02-01', bindings: [] });
  const h = harness();
  const response = await h.worker.fetch(request(), { ...env, BROKER_CONFIG_JSON: changed });
  await expectResult(response, 403, { code: 'denied' }, 'Bearer realm="three", error="insufficient_scope"');
  assert.equal(h.calls[0].url.searchParams.get('name'), artifactName(changed));
  assert.equal(h.cloudflareCalls().length, 0);
});

test('rejects the previous candidate when the target Cloudflare account changes', async () => {
  const accountId = 'b'.repeat(32);
  const h = harness();
  const response = await h.worker.fetch(request(), { ...env, CLOUDFLARE_ACCOUNT_ID: accountId });
  await expectResult(response, 403, { code: 'denied' }, 'Bearer realm="three", error="insufficient_scope"');
  assert.equal(h.calls[0].url.searchParams.get('name'), artifactName(env.BROKER_CONFIG_JSON, accountId));
  assert.equal(h.cloudflareCalls().length, 0);
});

test('rejects the previous candidate when the administrator changes the profile revision', async () => {
  const profileRevision = 'profile-2';
  const h = harness();
  const response = await h.worker.fetch(request(), { ...env, BROKER_PROFILE_REVISION: profileRevision });
  await expectResult(response, 403, { code: 'denied' }, 'Bearer realm="three", error="insufficient_scope"');
  assert.equal(
    h.calls[0].url.searchParams.get('name'),
    artifactName(env.BROKER_CONFIG_JSON, env.CLOUDFLARE_ACCOUNT_ID, profileRevision),
  );
  assert.equal(h.cloudflareCalls().length, 0);
});

test('admits a candidate bound to the new account and profile revision', async () => {
  const accountId = 'b'.repeat(32);
  const profileRevision = 'profile-2';
  const h = harness({
    githubResponse: json({
      total_count: 1,
      artifacts: [artifact({ name: artifactName(env.BROKER_CONFIG_JSON, accountId, profileRevision) })],
    }),
  });
  const response = await h.worker.fetch(request(), {
    ...env,
    CLOUDFLARE_ACCOUNT_ID: accountId,
    BROKER_PROFILE_REVISION: profileRevision,
  });
  await expectResult(response, 200, { sourceRevision: revision, workerVersionId: versionId, deploymentId });
  assert.equal(
    h.calls[0].url.searchParams.get('name'),
    artifactName(env.BROKER_CONFIG_JSON, accountId, profileRevision),
  );
  assert.equal(
    h.cloudflareCalls()[0].url.pathname,
    `/client/v4/accounts/${accountId}/workers/workers/three-r2-oidc-broker/versions`,
  );
});

test('rejects deployment when the administrator profile revision is missing', async () => {
  const h = harness();
  const response = await h.worker.fetch(request(), { ...env, BROKER_PROFILE_REVISION: '' });
  await expectResult(response, 503, { code: 'dependency_unavailable' });
  assert.equal(h.cloudflareCalls().length, 0);
});

test('admits the same candidate when its artifact is bound to the new Broker configuration', async () => {
  const changed = JSON.stringify({ compatibility_date: '2025-02-01', bindings: [] });
  const h = harness({
    githubResponse: json({
      total_count: 1,
      artifacts: [artifact({ name: artifactName(changed) })],
    }),
  });
  const response = await h.worker.fetch(request(), { ...env, BROKER_CONFIG_JSON: changed });
  await expectResult(response, 200, { sourceRevision: revision, workerVersionId: versionId, deploymentId });
  assert.equal(h.calls[0].url.searchParams.get('name'), artifactName(changed));
  const metadata = JSON.parse(h.cloudflareCalls()[0].init.body);
  assert.equal(metadata.compatibility_date, '2025-02-01');
  assert.equal(metadata.main_module, 'broker-v1.mjs');
  assert.equal(Buffer.from(metadata.modules[0].content_base64, 'base64').toString('utf8'), candidate);
});

test('rejects an absent artifact for the current Broker configuration before uploading', async () => {
  const h = harness({ githubResponse: json({ total_count: 0, artifacts: [] }) });
  const response = await h.worker.fetch(request(), env);
  await expectResult(response, 403, { code: 'denied' }, 'Bearer realm="three", error="insufficient_scope"');
  assert.equal(h.calls[0].url.searchParams.get('name'), artifactName());
  assert.equal(h.cloudflareCalls().length, 0);
});

test('binds the profile to exact UTF-8 configuration bytes including whitespace', async () => {
  const differentlyFormatted = ` ${env.BROKER_CONFIG_JSON}`;
  const h = harness();
  const response = await h.worker.fetch(request(), { ...env, BROKER_CONFIG_JSON: differentlyFormatted });
  await expectResult(response, 403, { code: 'denied' }, 'Bearer realm="three", error="insufficient_scope"');
  assert.equal(h.calls[0].url.searchParams.get('name'), artifactName(differentlyFormatted));
  assert.equal(h.cloudflareCalls().length, 0);
});

test('computes the profile over UTF-8 bytes for non-ASCII configuration', async () => {
  const changed = JSON.stringify({
    compatibility_date: '2025-02-01',
    bindings: [{ type: 'plain_text', name: 'LABEL', text: '测试' }],
  });
  const h = harness({
    githubResponse: json({
      total_count: 1,
      artifacts: [artifact({ name: artifactName(changed) })],
    }),
  });
  const response = await h.worker.fetch(request(), { ...env, BROKER_CONFIG_JSON: changed });
  await expectResult(response, 200, { sourceRevision: revision, workerVersionId: versionId, deploymentId });
  assert.equal(h.calls[0].url.searchParams.get('name'), artifactName(changed));
});

for (const [name, configuration] of [
  ['invalid JSON', '{'],
  ['missing compatibility date', '{}'],
  ['caller-selected main module', JSON.stringify({ compatibility_date: '2025-01-01', main_module: 'other.mjs' })],
  ['caller-selected modules', JSON.stringify({ compatibility_date: '2025-01-01', modules: [] })],
]) {
  test(`returns 503 for ${name} in the fixed Broker configuration`, async () => {
    const h = harness();
    const response = await h.worker.fetch(request(), { ...env, BROKER_CONFIG_JSON: configuration });
    await expectResult(response, 503, { code: 'dependency_unavailable' });
    assert.equal(h.cloudflareCalls().length, 0);
  });
}

test('returns 503 when upload fails before any activation can be submitted', async () => {
  const h = harness({ uploadFailure: true });
  await expectResult(await h.worker.fetch(request(), env), 503, { code: 'dependency_unavailable' });
  assert.deepEqual(
    h.cloudflareCalls().map((call) => call.url.pathname.split('/').at(-1)),
    ['versions'],
  );
});

test('an unresolved inherited binding prevents activation', async () => {
  const configuration = JSON.stringify({
    compatibility_date: '2025-01-01',
    bindings: [{ name: 'BROKER_SECRET', type: 'inherit' }],
  });
  const h = harness({
    githubResponse: json({ total_count: 1, artifacts: [artifact({ name: artifactName(configuration) })] }),
    uploadResponse: json({ success: false, errors: [{ code: 10057 }] }, 400),
  });
  await expectResult(await h.worker.fetch(request(), { ...env, BROKER_CONFIG_JSON: configuration }), 503, {
    code: 'dependency_unavailable',
  });
  const calls = h.cloudflareCalls();
  assert.equal(calls.length, 1);
  assert.deepEqual(JSON.parse(calls[0].init.body).bindings, [{ name: 'BROKER_SECRET', type: 'inherit' }]);
});

test('a stalled upload response body reaches its deadline before activation', async () => {
  await withSyntheticDeadlines(async (deadlines) => {
    const h = harness({ onUpload: (call) => stalledJsonBody(call, deadlines) });
    await expectResult(await h.worker.fetch(request(), env), 503, { code: 'dependency_unavailable' });
    assert.equal(deadlines.length, 2);
    assert.equal(deadlines[1].milliseconds, 60_000);
    assert.equal(h.cloudflareCalls()[0].init.signal, deadlines[1].controller.signal);
    assert.deepEqual(
      h.cloudflareCalls().map((call) => call.url.pathname.split('/').at(-1)),
      ['versions'],
    );
  });
});

test('returns 503 on an unsuccessful provider upload without submitting an activation', async () => {
  const h = harness({ uploadResponse: json({ success: false, errors: [{ message: 'unavailable' }] }, 503) });
  await expectResult(await h.worker.fetch(request(), env), 503, { code: 'dependency_unavailable' });
  assert.equal(h.cloudflareCalls().length, 1);
});

for (const status of [307, 308]) {
  test(`upload HTTP ${status} stops without following the redirect or activating`, async () => {
    const followed = [];
    const h = harness({
      onUpload: (call) => redirectingProvider(call, status, followed, { success: true, result: { id: versionId } }),
    });
    await expectResult(await h.worker.fetch(request(), env), 503, { code: 'dependency_unavailable' });
    assert.equal(h.cloudflareCalls().length, 1);
    assert.deepEqual(followed, []);
  });
}

test('returns 503 for a successful HTTP upload with no provider version', async () => {
  const h = harness({ uploadResponse: json({ success: true, result: {} }) });
  await expectResult(await h.worker.fetch(request(), env), 503, { code: 'dependency_unavailable' });
  assert.equal(h.cloudflareCalls().length, 1);
});

test('returns 504 when activation submission loses its response', async () => {
  const h = harness({ activationFailure: true });
  await expectResult(await h.worker.fetch(request(), env), 504, { code: 'outcome_unknown' });
  assert.equal(h.cloudflareCalls().filter((call) => call.url.pathname.endsWith('/deployments')).length, 1);
});

for (const status of [307, 308]) {
  test(`activation HTTP ${status} is unknown without following the redirect`, async () => {
    const followed = [];
    const h = harness({
      onActivation: (call) =>
        redirectingProvider(call, status, followed, { success: true, result: cloudflareDeployment() }),
    });
    await expectResult(await h.worker.fetch(request(), env), 504, { code: 'outcome_unknown' });
    assert.deepEqual(
      h.cloudflareCalls().map((call) => call.method),
      ['POST', 'POST'],
    );
    assert.deepEqual(followed, []);
  });
}

test('a stalled activation response body is unknown after the submission deadline', async () => {
  await withSyntheticDeadlines(async (deadlines) => {
    const h = harness({ onActivation: (call) => stalledJsonBody(call, deadlines) });
    await expectResult(await h.worker.fetch(request(), env), 504, { code: 'outcome_unknown' });
    assert.equal(deadlines.length, 3);
    assert.equal(deadlines[2].milliseconds, 60_000);
    assert.equal(h.cloudflareCalls()[1].init.signal, deadlines[2].controller.signal);
    assert.deepEqual(
      h.cloudflareCalls().map((call) => [call.method, call.url.pathname.split('/').at(-1)]),
      [
        ['POST', 'versions'],
        ['POST', 'deployments'],
      ],
    );
  });
});

test('returns 504 when an activation response does not identify a deployment', async () => {
  const h = harness({ activationResponse: json({ success: true, result: {} }) });
  await expectResult(await h.worker.fetch(request(), env), 504, { code: 'outcome_unknown' });
});

test('fetches the specific deployment when the activation response contains only an id', async () => {
  const h = harness({ activationResponse: json({ success: true, result: { id: deploymentId } }) });
  const response = await h.worker.fetch(request(), env);
  await expectResult(response, 200, { sourceRevision: revision, workerVersionId: versionId, deploymentId });
  const lookup = h.cloudflareCalls()[2];
  assert.equal(lookup.method, 'GET');
  assert.ok(lookup.url.pathname.endsWith(`/deployments/${deploymentId}`));
});

test('fetches a deployment when the activation reply has a compatible but incomplete allocation', async () => {
  const h = harness({
    activationResponse: json({ success: true, result: { id: deploymentId, strategy: 'percentage' } }),
  });
  const response = await h.worker.fetch(request(), env);
  await expectResult(response, 200, { sourceRevision: revision, workerVersionId: versionId, deploymentId });
  assert.ok(h.cloudflareCalls()[2].url.pathname.endsWith(`/deployments/${deploymentId}`));
});

test('returns 504 if the submitted activation cannot be confirmed', async () => {
  const h = harness({
    activationResponse: json({ success: true, result: { id: deploymentId } }),
    confirmationFailure: true,
  });
  await expectResult(await h.worker.fetch(request(), env), 504, { code: 'outcome_unknown' });
});

test('a stalled confirmation response body is unknown after the lookup deadline', async () => {
  await withSyntheticDeadlines(async (deadlines) => {
    const h = harness({
      activationResponse: json({ success: true, result: { id: deploymentId } }),
      onConfirmation: (call) => stalledJsonBody(call, deadlines),
    });
    await expectResult(await h.worker.fetch(request(), env), 504, { code: 'outcome_unknown' });
    assert.equal(deadlines.length, 4);
    assert.equal(deadlines[3].milliseconds, 60_000);
    assert.equal(h.cloudflareCalls()[2].init.signal, deadlines[3].controller.signal);
    assert.equal(h.cloudflareCalls().filter((call) => call.url.pathname.endsWith('/deployments')).length, 1);
  });
});

test('does not accept the result of a different deployment on confirmation', async () => {
  const h = harness({
    activationResponse: json({ success: true, result: { id: deploymentId } }),
    confirmationResponse: json({ success: true, result: cloudflareDeployment({ id: 'other-deployment' }) }),
  });
  await expectResult(await h.worker.fetch(request(), env), 504, { code: 'outcome_unknown' });
});

test('a contradictory complete activation response cannot be repaired by a later lookup', async () => {
  const h = harness({
    activationResponse: json({
      success: true,
      result: cloudflareDeployment({ versions: [{ version_id: 'other-version', percentage: 100 }] }),
    }),
    confirmationResponse: json({ success: true, result: cloudflareDeployment() }),
  });
  const response = await h.worker.fetch(request(), env);
  await expectResult(response, 504, { code: 'outcome_unknown' });
  assert.equal(h.cloudflareCalls().length, 2);
});

test('overlapping calls keep their own versions and receipts without waiting for a prior call', async () => {
  let uploadCount = 0;
  let releaseFirst;
  let signalFirst;
  const firstGate = new Promise((resolve) => {
    releaseFirst = resolve;
  });
  const firstStarted = new Promise((resolve) => {
    signalFirst = resolve;
  });
  const h = harness({
    onUpload: () => json({ success: true, result: { id: `version-${++uploadCount}` } }),
    onActivation: async (call) => {
      const version = JSON.parse(call.init.body).versions[0].version_id;
      if (version === 'version-1') {
        signalFirst();
        await firstGate;
      }
      const number = version.at(-1);
      return json({
        success: true,
        result: {
          id: `deployment-${number}`,
          strategy: 'percentage',
          versions: [{ version_id: version, percentage: 100 }],
        },
      });
    },
  });

  const first = h.worker.fetch(request(), env);
  await Promise.race([
    firstStarted,
    first.then((response) => assert.fail(`First call finished before activation with HTTP ${response.status}`)),
  ]);
  const second = await h.worker.fetch(request(), env);
  await expectResult(second, 200, {
    sourceRevision: revision,
    workerVersionId: 'version-2',
    deploymentId: 'deployment-2',
  });
  releaseFirst();
  await expectResult(await first, 200, {
    sourceRevision: revision,
    workerVersionId: 'version-1',
    deploymentId: 'deployment-1',
  });
});

for (const [name, deployment] of [
  ['different version', cloudflareDeployment({ versions: [{ version_id: 'other', percentage: 100 }] })],
  ['partial traffic', cloudflareDeployment({ versions: [{ version_id: versionId, percentage: 50 }] })],
  [
    'zero-percent second version',
    cloudflareDeployment({
      versions: [
        { version_id: versionId, percentage: 100 },
        { version_id: 'old', percentage: 0 },
      ],
    }),
  ],
]) {
  test(`never reports success for ${name}`, async () => {
    const h = harness({
      activationResponse: json({ success: true, result: { id: deploymentId } }),
      confirmationResponse: json({ success: true, result: deployment }),
    });
    await expectResult(await h.worker.fetch(request(), env), 504, { code: 'outcome_unknown' });
  });
}
