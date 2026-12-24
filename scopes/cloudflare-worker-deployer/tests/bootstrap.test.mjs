// @ts-check
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'vitest';

const script = fileURLToPath(new URL('../cli/prepare-bootstrap.mjs', import.meta.url));
const account = '0123456789abcdef0123456789abcdef';
const token = 'synthetic-broker-token';
const source = 'export default { fetch() { return new Response("fixture"); } };\n';

/**
 * @param {import('vitest').TestContext} t
 * @param {'broker'|'deployer'} kind
 */
function fixture(t, kind) {
  const directory = mkdtempSync(join(tmpdir(), 'three-bootstrap-test-'));
  t.onTestFinished(() => rmSync(directory, { recursive: true, force: true }));
  const bundle = join(directory, kind === 'broker' ? 'broker-v1.mjs' : 'deployer.mjs');
  writeFileSync(bundle, source);
  return { directory, bundle };
}

/**
 * @param {string} directory
 * @param {'broker'|'deployer'} kind
 * @param {string} bundle
 * @param {NodeJS.ProcessEnv} [overrides]
 */
function run(directory, kind, bundle, overrides = {}) {
  const env = {
    HOME: directory,
    TMPDIR: directory,
    CLOUDFLARE_ACCOUNT_ID: account,
    CLOUDFLARE_API_TOKEN: token,
    ...overrides,
  };
  return spawnSync(process.execPath, [script, kind, bundle], { encoding: 'utf8', env });
}

/** @param {ReturnType<typeof run>} result */
function output(result) {
  assert.equal(result.status, 0, result.stderr);
  const description = JSON.parse(result.stdout);
  const base = join(description.directory, '.cloudflare', 'output', 'v1');
  const root = JSON.parse(readFileSync(join(base, 'config.json'), 'utf8'));
  const worker = JSON.parse(readFileSync(join(base, 'workers', 'default', 'worker.config.json'), 'utf8'));
  const module = readFileSync(join(base, 'workers', 'default', 'bundle', worker.manifest.mainModule), 'utf8');
  return { description, root, worker, module };
}

test('Broker bootstrap packages the built module without an accessible route or preview', (t) => {
  const { directory, bundle } = fixture(t, 'broker');
  const { description, root, worker, module } = output(run(directory, 'broker', bundle));
  assert.equal(description.worker, 'three-r2-oidc-broker');
  assert.equal(description.profileSha256, undefined);
  assert.deepEqual(root.buildContext, { isPreview: false });
  assert.equal(worker.name, 'three-r2-oidc-broker');
  assert.equal(worker.workersDev, false);
  assert.equal(worker.previewUrls, false);
  assert.deepEqual(worker.env, {});
  assert.deepEqual(worker.manifest, {
    type: 'complete',
    mainModule: 'broker-v1.mjs',
    modules: { 'broker-v1.mjs': { type: 'esm' } },
  });
  assert.equal(module, source);
});

test('Deployer bootstrap binds the protected GitHub identity and hides account and token values', (t) => {
  const { directory, bundle } = fixture(t, 'deployer');
  const result = run(directory, 'deployer', bundle);
  const { description, root, worker, module } = output(result);
  assert.equal(description.worker, 'three-cloudflare-worker-deployer');
  assert.equal(description.profileSha256, '9c4cfde0ed42aee483d3b312adc54875bf772dc984c4244b57ec80e4e177ed82');
  assert.equal(worker.workersDev, true);
  assert.equal(worker.previewUrls, false);
  assert.deepEqual(worker.env.CLOUDFLARE_ACCOUNT_ID, { type: 'secret' });
  assert.deepEqual(worker.env.CLOUDFLARE_API_TOKEN, { type: 'secret' });
  assert.deepEqual(worker.env.GITHUB_OWNER_ID, { type: 'text', value: '712433' });
  assert.deepEqual(worker.env.GITHUB_REPOSITORY_ID, { type: 'text', value: '1102295886' });
  assert.deepEqual(worker.env.GITHUB_SUBJECT, {
    type: 'text',
    value: 'repo:hcoona@712433/three@1102295886:environment:r2-oidc-broker-deploy',
  });
  assert.deepEqual(worker.env.GITHUB_WORKFLOW_REF, {
    type: 'text',
    value: 'hcoona/three/.github/workflows/r2-oidc-broker-deploy.yml@refs/heads/main',
  });
  assert.equal(worker.env.BROKER_CONFIG_JSON.value, '{"compatibility_date":"2026-12-09"}');
  assert.equal(worker.env.BROKER_PROFILE_REVISION.value, 'bootstrap-1');
  assert.equal(module, source);
  for (const data of [result.stdout, result.stderr, JSON.stringify(root), JSON.stringify(worker)]) {
    assert.equal(data.includes(account), false);
    assert.equal(data.includes(token), false);
  }
});

test('Bootstrap rejects an invalid account before creating output', (t) => {
  const { directory, bundle } = fixture(t, 'deployer');
  const result = run(directory, 'deployer', bundle, { CLOUDFLARE_ACCOUNT_ID: 'invalid' });
  assert.notEqual(result.status, 0);
  assert.equal(result.stdout, '');
  assert.deepEqual(readdirSync(directory), ['deployer.mjs']);
});

test('Bootstrap removes its temporary output if the built module cannot be copied', (t) => {
  const { directory, bundle } = fixture(t, 'broker');
  rmSync(bundle);
  const result = run(directory, 'broker', bundle);
  assert.notEqual(result.status, 0);
  assert.equal(result.stdout, '');
  assert.equal(result.stderr.includes(directory), false);
  assert.deepEqual(readdirSync(directory), []);
});
