import { createHash } from 'node:crypto';

const modulePath =
  process.env.WORKER_SOURCE_MODULE ??
  new URL('../../../../src/private/app/cloudflare-worker-deployer/src/index.js', import.meta.url).href;
const { createDeployer } = await import(modulePath);

let inputText = '';
for await (const chunk of process.stdin) inputText += chunk;
const input = JSON.parse(inputText);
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
  BROKER_CONFIG_JSON: JSON.stringify({ compatibility_date: '2025-01-01', bindings: [] }),
};
const binding = JSON.stringify([
  'three-broker-profile-v1',
  env.CLOUDFLARE_ACCOUNT_ID,
  'three-r2-oidc-broker',
  env.BROKER_PROFILE_REVISION,
  env.BROKER_CONFIG_JSON,
]);
const profile = createHash('sha256').update(binding, 'utf8').digest('hex');
const claims = {
  iss: 'https://token.actions.githubusercontent.com',
  aud: 'urn:three:cloudflare-worker-deployer',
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

async function fetchProvider(target) {
  const url = new URL(target);
  if (url.hostname === 'api.github.com') {
    return Response.json({
      total_count: 1,
      artifacts: [
        {
          id: 91,
          name: `broker-v1-${profile}.mjs`,
          expired: false,
          digest: `sha256:${input.reviewedBundleSha256}`,
          workflow_run: {
            id: 1001,
            repository_id: 42,
            head_repository_id: 42,
            head_sha: input.reviewedRevision,
          },
        },
      ],
    });
  }
  if (url.hostname === 'api.cloudflare.com' && url.pathname.endsWith('/versions')) {
    return Response.json({ success: true, result: { id: input.activation.workerVersionId } });
  }
  if (url.hostname === 'api.cloudflare.com' && url.pathname.endsWith('/deployments')) {
    return Response.json({
      success: true,
      result: {
        id: input.activation.deploymentId,
        strategy: 'percentage',
        versions: [{ version_id: input.activation.workerVersionId, percentage: 100 }],
      },
    });
  }
  throw new Error(`Unexpected provider URL: ${url.hostname}`);
}

const observations = [];
for (const example of input.examples) {
  const identity = {
    ...claims,
    aud: example.principal === 'publisher' ? 'urn:three:r2-oidc-broker' : claims.aud,
  };
  const worker = createDeployer({
    fetch: fetchProvider,
    verifyToken: async () => identity,
  });
  const response = await worker.fetch(
    new Request('https://deployer.example.invalid/v1/deployments', {
      method: 'POST',
      headers: { 'content-type': 'application/json', authorization: 'Bearer fake-token' },
      body: JSON.stringify(example.request),
    }),
    env,
  );
  observations.push({ status: response.status, body: await response.json() });
}
process.stdout.write(JSON.stringify(observations));
