import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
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

// This module replaces fetch inside the child before the real client starts.
// Any URL not recognized here throws without opening a network connection.
const fakeFetch = `
import { appendFileSync } from 'node:fs';

globalThis.fetch = async (input, options = {}) => {
  const url = new URL(input);
  const headers = Object.fromEntries(new Headers(options.headers));
  const call = { url: url.toString(), method: options.method ?? 'GET', headers, body: options.body ?? null, redirect: options.redirect ?? null };
  appendFileSync(process.env.TEST_CALL_LOG, JSON.stringify(call) + '\\n');
  const scenario = process.env.TEST_SCENARIO;
  if (url.hostname === 'token.actions.githubusercontent.com') {
    if (scenario === 'token_failure') return new Response('secret provider error', { status: 500 });
    if (scenario === 'missing_token') return Response.json({});
    return Response.json({ value: 'fake-oidc-token' });
  }
  if (url.hostname !== 'deployer.example.invalid') throw new Error('Unexpected fetch URL');
  if (scenario === 'network_loss') throw new Error('fake-runner-secret fake-oidc-token');
  if (scenario === 'outcome_unknown') return Response.json({ code: 'outcome_unknown' }, { status: 504 });
  if (scenario === 'provider_failure') return Response.json({ code: 'dependency_unavailable' }, { status: 503 });
  if (scenario === 'gateway_failure') return new Response('gateway error', { status: 502 });
  if (scenario === 'gateway_unavailable') return new Response('gateway error', { status: 503 });
  if (scenario === 'worker_failure') return new Response('worker error', { status: 500 });
  if (scenario === 'invalid_503') return Response.json({ code: 'dependency_unavailable', extra: true }, { status: 503 });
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
        GITHUB_STEP_SUMMARY: summaryPath,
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
}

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

for (const [name, scenario, message] of [
  ['an explicit unknown response', 'outcome_unknown', /outcome unknown/i],
  ['a lost network response', 'network_loss', /outcome unknown/i],
  ['a gateway 502 response', 'gateway_failure', /outcome unknown/i],
  ['a gateway 503 response', 'gateway_unavailable', /outcome unknown/i],
  ['an unclassified Worker 500 response', 'worker_failure', /outcome unknown/i],
  ['an invalid 503 envelope', 'invalid_503', /outcome unknown/i],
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
