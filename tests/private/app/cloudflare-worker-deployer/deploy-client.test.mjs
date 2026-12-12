import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const client = fileURLToPath(
  new URL('../../../../src/private/app/cloudflare-worker-deployer/scripts/deploy.mjs', import.meta.url),
);
const revision = '1'.repeat(40);
const candidate = 'export default { fetch() { return new Response("example"); } };\n';
const runnerToken = 'fake-runner-secret';
const oidcToken = 'fake-oidc-token';
const artifactToken = 'fake-job-artifact-token';

// This module replaces fetch inside the child before the real client starts.
// Any URL not recognized here throws without opening a network connection.
const fakeFetch = `
import { appendFileSync } from 'node:fs';

let deadline;
let deadlineMilliseconds;
if (process.env.TEST_SCENARIO === 'stalled_success_body') {
  AbortSignal.timeout = (milliseconds) => {
    deadlineMilliseconds = milliseconds;
    deadline = new AbortController();
    return deadline.signal;
  };
}

globalThis.fetch = async (input, options = {}) => {
  const url = new URL(input);
  const headers = Object.fromEntries(new Headers(options.headers));
  const call = { url: url.toString(), method: options.method ?? 'GET', headers, body: options.body ?? null, redirect: options.redirect ?? null, deadlineMilliseconds: deadlineMilliseconds ?? null, matchingSignal: !!deadline && options.signal === deadline.signal };
  appendFileSync(process.env.TEST_CALL_LOG, JSON.stringify(call) + '\\n');
  const scenario = process.env.TEST_SCENARIO;
  if (url.hostname === 'token.actions.githubusercontent.com') {
    if (scenario === 'token_failure') return new Response('secret provider error', { status: 500 });
    if (scenario === 'missing_token') return Response.json({});
    return Response.json({ value: 'fake-oidc-token' });
  }
  if (url.hostname !== 'deployer.example.invalid') throw new Error('Unexpected fetch URL');
  if (scenario === 'stalled_success_body') {
    if (!deadline || options.signal !== deadline.signal) throw new Error('Missing deployment deadline');
    const stream = new ReadableStream({
      start(controller) {
        deadline.signal.addEventListener('abort', () => controller.error(deadline.signal.reason), { once: true });
        queueMicrotask(() => deadline.abort(new Error('synthetic deadline')));
      }
    });
    return new Response(stream, { status: 200 });
  }
  if (scenario === 'network_loss') throw new Error('fake-runner-secret fake-oidc-token');
  if (scenario === 'outcome_unknown') return Response.json({ code: 'outcome_unknown' }, { status: 504 });
  if (scenario === 'provider_failure') return Response.json({ code: 'dependency_unavailable' }, { status: 503 });
  if (scenario === 'gateway_failure') return new Response('gateway error', { status: 502 });
  if (scenario === 'gateway_unavailable') return new Response('gateway error', { status: 503 });
  if (scenario === 'worker_failure') return new Response('worker error', { status: 500 });
  if (scenario === 'invalid_503') return Response.json({ code: 'dependency_unavailable', extra: true }, { status: 503 });
  if (scenario === 'unrecognized_202') return new Response('{}', { status: 202 });
  if (scenario === 'unrecognized_204') return new Response(null, { status: 204 });
  if (scenario === 'unrecognized_404') return new Response('{}', { status: 404 });
  if (scenario === 'contract_400') return Response.json({ code: 'invalid_request' }, { status: 400 });
  if (scenario === 'contract_401') return Response.json({ code: 'invalid_identity' }, { status: 401, headers: { 'www-authenticate': 'Bearer realm="three", error="invalid_token"' } });
  if (scenario === 'contract_403') return Response.json({ code: 'denied' }, { status: 403, headers: { 'www-authenticate': 'Bearer realm="three", error="insufficient_scope"' } });
  if (scenario === 'opaque_receipts') return Response.json(JSON.parse(process.env.TEST_RECEIPT));
  if (scenario === 'bad_json') return new Response('{', { status: 200 });
  if (scenario === 'missing_deployment') return Response.json({ sourceRevision: process.env.GITHUB_SHA, workerVersionId: 'version-1' });
  if (scenario === 'wrong_source') return Response.json({ sourceRevision: '2'.repeat(40), workerVersionId: 'version-1', deploymentId: 'deployment-1' });
  return Response.json({ sourceRevision: process.env.GITHUB_SHA, workerVersionId: 'version-1', deploymentId: 'deployment-1' });
};
`;

function runClient(scenario, overrides = {}) {
  const dir = mkdtempSync(join(tmpdir(), 'broker-deploy-client-test-'));
  const candidatePath = join(dir, 'broker-v1.mjs');
  const callLog = join(dir, 'calls.jsonl');
  const summaryPath = join(dir, 'summary.md');
  const mockPath = join(dir, 'mock-fetch.mjs');
  try {
    writeFileSync(candidatePath, candidate);
    writeFileSync(callLog, '');
    writeFileSync(summaryPath, '');
    writeFileSync(mockPath, fakeFetch);
    const child = spawnSync(process.execPath, ['--import', mockPath, client, candidatePath], {
      encoding: 'utf8',
      env: {
        ...process.env,
        ACTIONS_ID_TOKEN_REQUEST_URL: 'https://token.actions.githubusercontent.com/request?existing=value',
        ACTIONS_ID_TOKEN_REQUEST_TOKEN: runnerToken,
        DEPLOYER_URL: 'https://deployer.example.invalid',
        GITHUB_SHA: revision,
        GITHUB_STEP_SUMMARY: scenario === 'summary_write_failure' ? dir : summaryPath,
        TEST_SCENARIO: scenario,
        TEST_CALL_LOG: callLog,
        ...overrides,
      },
    });
    const calls = readFileSync(callLog, 'utf8')
      .split('\n')
      .filter(Boolean)
      .map((line) => JSON.parse(line));
    const summary = readFileSync(summaryPath, 'utf8');
    return { child, calls, summary };
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function assertNoSecrets(result) {
  const visible = result.child.stdout + result.child.stderr + result.summary;
  assert.equal(visible.includes(runnerToken), false);
  assert.equal(visible.includes(oidcToken), false);
  assert.equal(visible.includes(artifactToken), false);
}

test('deployment client sends the optional artifact token only to the configured HTTPS Deployer', () => {
  const result = runClient('success', {
    DEPLOYER_ARTIFACT_TOKEN: artifactToken,
    DEPLOYER_ORIGIN_SHA256: createHash('sha256').update('https://deployer.example.invalid').digest('hex'),
  });
  assert.equal(result.child.status, 0, result.child.stderr);
  assert.equal(result.calls.length, 2);
  const [identity, deployment] = result.calls;
  assert.equal(identity.headers['x-three-github-artifact-token'], undefined);
  assert.equal(deployment.url, 'https://deployer.example.invalid/v1/deployments');
  assert.equal(deployment.redirect, 'error');
  assert.equal(deployment.headers['x-three-github-artifact-token'], artifactToken);
  assertNoSecrets(result);
});

test('deployment client stops before network access when the token recipient differs from the reviewed origin', () => {
  const result = runClient('success', {
    DEPLOYER_ARTIFACT_TOKEN: artifactToken,
    DEPLOYER_ORIGIN_SHA256: createHash('sha256').update('https://different.example.invalid').digest('hex'),
  });
  assert.equal(result.child.status, 1);
  assert.match(result.child.stderr, /requires the reviewed Deployer origin/);
  assert.equal(result.calls.length, 0);
  assertNoSecrets(result);
});

test('deployment client sends the exact prepared bytes with the correct OIDC audience and records the receipt', () => {
  const result = runClient('success');
  assert.equal(result.child.status, 0, result.child.stderr);
  assert.equal(result.calls.length, 2);
  const tokenRequest = result.calls[0];
  const tokenUrl = new URL(tokenRequest.url);
  assert.equal(tokenUrl.searchParams.get('audience'), 'urn:three:cloudflare-worker-deployer');
  assert.equal(tokenUrl.searchParams.get('existing'), 'value');
  assert.equal(tokenRequest.headers.authorization, `Bearer ${runnerToken}`);
  const deployRequest = result.calls[1];
  assert.equal(deployRequest.url, 'https://deployer.example.invalid/v1/deployments');
  assert.equal(deployRequest.method, 'POST');
  assert.equal(deployRequest.redirect, 'error');
  assert.equal(deployRequest.headers.authorization, `Bearer ${oidcToken}`);
  assert.equal(deployRequest.headers['content-type'], 'application/json');
  assert.deepEqual(JSON.parse(deployRequest.body), {
    sourceRevision: revision,
    bundle: Buffer.from(candidate).toString('base64'),
  });
  assert.equal(
    result.summary,
    `Broker revision: \`${revision}\`\n\nWorker version: \`version-1\`\n\nDeployment: \`deployment-1\`\n`,
  );
  assertNoSecrets(result);
});

test('deployment client times out a stalled success body without recording success or retrying', () => {
  const result = runClient('stalled_success_body');
  assert.equal(result.child.status, 1);
  assert.match(result.child.stderr, /outcome unknown/i);
  assert.equal(result.calls.length, 2);
  assert.equal(result.calls[1].deadlineMilliseconds, 300_000);
  assert.equal(result.calls[1].matchingSignal, true);
  assert.equal(result.summary, '');
  assertNoSecrets(result);
});

test('deployment client keeps confirmed IDs when the job summary cannot be written', () => {
  const result = runClient('summary_write_failure');
  assert.equal(result.child.status, 1);
  assert.match(result.child.stderr, /summary|report/i);
  assert.ok(result.child.stdout.includes(revision));
  assert.ok(result.child.stdout.includes('version-1'));
  assert.ok(result.child.stdout.includes('deployment-1'));
  assert.equal(result.calls.length, 2);
  assert.equal(result.summary, '');
  assertNoSecrets(result);
});

for (const [name, scenario, message] of [
  ['an explicit unknown response', 'outcome_unknown', /outcome unknown/i],
  ['a lost network response', 'network_loss', /outcome unknown/i],
  ['a gateway 502 response', 'gateway_failure', /outcome unknown/i],
  ['a gateway 503 response', 'gateway_unavailable', /outcome unknown/i],
  ['an unclassified Worker 500 response', 'worker_failure', /outcome unknown/i],
  ['an invalid 503 envelope', 'invalid_503', /outcome unknown/i],
  ['an unrecognized 202 response', 'unrecognized_202', /outcome unknown/i],
  ['an unrecognized 204 response', 'unrecognized_204', /outcome unknown/i],
  ['an unrecognized 404 response', 'unrecognized_404', /outcome unknown/i],
  ['invalid success JSON', 'bad_json', /outcome unknown/i],
  ['an incomplete success receipt', 'missing_deployment', /outcome unknown/i],
  ['a receipt for another source revision', 'wrong_source', /outcome unknown/i],
]) {
  test(`deployment client reports ${name} without recording success or leaking tokens`, () => {
    const result = runClient(scenario);
    assert.equal(result.child.status, 1);
    assert.match(result.child.stderr, message);
    assert.equal(result.calls.length, 2);
    assert.equal(result.summary, '');
    assertNoSecrets(result);
  });
}

test('deployment client reports an upstream 503 without logging the response body or credentials', () => {
  const result = runClient('provider_failure');
  assert.equal(result.child.status, 1);
  assert.match(result.child.stderr, /Deployer returned HTTP 503/);
  assert.equal(result.summary, '');
  assertNoSecrets(result);
});

for (const status of [400, 401, 403]) {
  test(`deployment client reports a contract-defined ${status} as a definite rejection`, () => {
    const result = runClient(`contract_${status}`);
    assert.equal(result.child.status, 1);
    assert.match(result.child.stderr, new RegExp(`Deployer returned HTTP ${status}`));
    assert.doesNotMatch(result.child.stderr, /outcome unknown/i);
    assert.equal(result.calls.length, status === 403 ? 3 : 2);
    if (status === 403) {
      assert.equal(result.calls[2].body, '{}');
      assert.equal(result.calls[2].url, result.calls[1].url);
      assert.match(result.child.stderr, /subsequent identity control was denied/);
    }
    assert.equal(result.summary, '');
    assertNoSecrets(result);
  });
}

test('deployment client losslessly escapes opaque IDs in both summary and stdout', () => {
  const workerVersionId =
    ' version##[error]forged\n::error::forged\t`quoted`\\path\u0000\u007f\u0085\u009f\u2028\u2029" ';
  const deploymentId = ' deployment\r\n::error::other`\\\u001b\u2028 ';
  const result = runClient('opaque_receipts', {
    TEST_RECEIPT: JSON.stringify({ sourceRevision: revision, workerVersionId, deploymentId }),
  });

  assert.equal(result.child.status, 0, result.child.stderr);
  assert.equal(result.calls.length, 2);
  assert.equal(result.child.stdout, `Broker deployment confirmed.\n${result.summary}`);
  const lines = result.summary.split('\n');
  assert.equal(lines.length, 6);
  assert.equal(lines[0], `Broker revision: \`${revision}\``);
  assert.equal(lines[1], '');
  assert.equal(lines[3], '');
  assert.equal(lines[5], '');
  const version = /^Worker version: `([^`]*)`$/.exec(lines[2]);
  const deployment = /^Deployment: `([^`]*)`$/.exec(lines[4]);
  assert.ok(version);
  assert.ok(deployment);
  assert.match(version[1], /^\\u0020/);
  assert.match(version[1], /\\u0020$/);
  assert.match(deployment[1], /^\\u0020/);
  assert.match(deployment[1], /\\u0020$/);
  assert.equal(JSON.parse(`"${version[1]}"`), workerVersionId);
  assert.equal(JSON.parse(`"${deployment[1]}"`), deploymentId);
  const unsafe = [...result.summary].filter((character) => {
    const code = character.codePointAt(0);
    return (
      code <= 9 || (code >= 11 && code <= 31) || (code >= 127 && code <= 159) || code === 0x2028 || code === 0x2029
    );
  });
  assert.deepEqual(unsafe, []);
  assert.doesNotMatch(result.child.stdout, /(?:^|\n)::error::/);
  assert.doesNotMatch(result.child.stdout, /##\[/);
  assert.doesNotMatch(result.summary, /##\[/);
  assertNoSecrets(result);
});

for (const scenario of ['token_failure', 'missing_token']) {
  test(`deployment client stops before deployment when ${scenario}`, () => {
    const result = runClient(scenario);
    assert.equal(result.child.status, 1);
    assert.equal(result.calls.length, 1);
    assert.equal(result.summary, '');
    assertNoSecrets(result);
  });
}

for (const url of [
  'http://deployer.example.invalid',
  'https://user:password@deployer.example.invalid',
  'https://deployer.example.invalid/other',
  'https://deployer.example.invalid?target=other',
  'https://deployer.example.invalid#fragment',
]) {
  test(`deployment client rejects non-origin URL ${url.replace('user:password@', '')}`, () => {
    const result = runClient('success', { DEPLOYER_URL: url });
    assert.equal(result.child.status, 1);
    assert.match(result.child.stderr, /HTTPS origin/);
    assert.equal(result.calls.length, 0);
    assert.equal(result.summary, '');
    assertNoSecrets(result);
  });
}
