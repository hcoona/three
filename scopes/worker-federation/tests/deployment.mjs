// @ts-check
// Synthetic deployment transport. Log messages and normalized outcomes, never bearer material.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

export const env = {
  GITHUB_OWNER: 'hcoona',
  GITHUB_REPO: 'three',
  GITHUB_REPOSITORY_ID: '42',
  GITHUB_OWNER_ID: '7',
  GITHUB_WORKFLOW_REF: 'hcoona/three/.github/workflows/r2-oidc-broker-deploy.yml@refs/heads/main',
  GITHUB_SUBJECT: 'repo:hcoona/three:environment:r2-oidc-broker-deploy',
  CLOUDFLARE_ACCOUNT_ID: 'a'.repeat(32),
  CLOUDFLARE_API_TOKEN: 'fake-cloudflare-token',
  BROKER_PROFILE_REVISION: 'profile-1',
  BROKER_CONFIG_JSON: JSON.stringify({ compatibility_date: '2025-01-01', bindings: [] }),
};
const target = 'three-r2-oidc-broker';
const binding = JSON.stringify([
  'three-broker-profile-v1',
  env.CLOUDFLARE_ACCOUNT_ID,
  target,
  env.BROKER_PROFILE_REVISION,
  env.BROKER_CONFIG_JSON,
]);
const profile = createHash('sha256').update(binding).digest('hex');
const name = `broker-v1-${profile}.mjs`;
const api = `https://api.cloudflare.com/client/v4/accounts/${env.CLOUDFLARE_ACCOUNT_ID}/workers`;
const metadata = `https://api.github.com/repos/hcoona/three/actions/runs/1001/artifacts?name=${name}&per_page=100`;

/**
 * @typedef {{reviewedRevision: string, reviewedBundleSha256: string, activation: {workerVersionId: string, deploymentId: string}}} Review
 * @typedef {{principal: string, request: {sourceRevision: string, bundle: string}}} Example
 * @typedef {typeof import('../../cloudflare-worker-deployer/src/index.js').createDeployer} Factory
 * @param {Review} input
 * @param {Example} example
 */
export function platform(input, example, lose = false) {
  /** @type {string[]} */
  const calls = [];
  const identity = {
    iss: 'https://token.actions.githubusercontent.com',
    aud: example.principal === 'publisher' ? 'urn:three:r2-oidc-broker' : 'urn:three:cloudflare-worker-deployer',
    repository: 'hcoona/three',
    repository_id: env.GITHUB_REPOSITORY_ID,
    repository_owner_id: env.GITHUB_OWNER_ID,
    workflow_ref: env.GITHUB_WORKFLOW_REF,
    sub: env.GITHUB_SUBJECT,
    sha: input.reviewedRevision,
    run_id: '1001',
    ref: 'refs/heads/main',
    event_name: 'workflow_dispatch',
  };
  const { workerVersionId, deploymentId } = input.activation;
  const allocation = { strategy: 'percentage', versions: [{ version_id: workerVersionId, percentage: 100 }] };
  /** @type {typeof globalThis.fetch} */
  const provider = async (url, options = {}) => {
    if (url === metadata && (options.method ?? 'GET') === 'GET') {
      calls.push('review');
      return Response.json({
        total_count: 1,
        artifacts: [
          {
            id: 91,
            name,
            expired: false,
            digest: 'sha256:' + input.reviewedBundleSha256,
            workflow_run: { id: 1001, repository_id: 42, head_repository_id: 42, head_sha: input.reviewedRevision },
          },
        ],
      });
    }
    calls.push('unexpected');
    assert.equal(options.method, 'POST');
    assert.equal(options.redirect, 'manual');
    assert.ok(typeof options.body === 'string');
    if (url === api + '/workers/' + target + '/versions?deploy=false') {
      assert.deepEqual(JSON.parse(options.body), {
        ...JSON.parse(env.BROKER_CONFIG_JSON),
        main_module: 'broker-v1.mjs',
        modules: [
          {
            name: 'broker-v1.mjs',
            content_type: 'application/javascript+module',
            content_base64: example.request.bundle,
          },
        ],
      });
      calls[calls.length - 1] = 'upload';
      return Response.json({ success: true, result: { id: workerVersionId } });
    }
    assert.equal(url, api + '/scripts/' + target + '/deployments');
    assert.deepEqual(JSON.parse(options.body), allocation);
    calls[calls.length - 1] = 'send';
    if (lose) throw new Error('Synthetic response loss');
    calls.push('apply');
    return Response.json({ success: true, result: { id: deploymentId, ...allocation } });
  };

  return { calls, provider, identity };
}

/**
 * @param {Factory} createDeployer
 * @param {Review} input
 * @param {Example} example
 */
export async function deployment(createDeployer, input, example, lose = false) {
  const { calls, provider, identity } = platform(input, example, lose);
  const worker = createDeployer({ fetch: provider, verifyToken: async () => identity });
  const result = await worker.fetch(
    new Request('https://deployer.example.invalid/v1/deployments', {
      method: 'POST',
      headers: { 'content-type': 'application/json', authorization: 'Bearer synthetic' },
      body: JSON.stringify(example.request),
    }),
    env,
  );
  assert.ok(!calls.includes('unexpected'));
  return { status: result.status, body: await result.json(), challenge: result.headers.get('www-authenticate'), calls };
}
