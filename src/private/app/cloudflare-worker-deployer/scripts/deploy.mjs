import { createHash } from 'node:crypto';
import { appendFile, readFile } from 'node:fs/promises';
import { deploymentDenial } from './deployment-denial.mjs';

const audience = 'urn:three:cloudflare-worker-deployer';
const deploymentTimeoutMs = 300_000;

function receiptField(value) {
  return JSON.stringify(value)
    .slice(1, -1)
    .replace(
      /[ #`\u007f-\u009f\u2028\u2029]/g,
      (character) => `\\u${character.charCodeAt(0).toString(16).padStart(4, '0')}`,
    );
}

async function deploy() {
  const {
    ACTIONS_ID_TOKEN_REQUEST_URL,
    ACTIONS_ID_TOKEN_REQUEST_TOKEN,
    DEPLOYER_ARTIFACT_TOKEN,
    DEPLOYER_ORIGIN_SHA256,
    DEPLOYER_URL,
    GITHUB_SHA,
    GITHUB_STEP_SUMMARY,
  } = process.env;
  const candidate = process.argv[2];
  if (
    !ACTIONS_ID_TOKEN_REQUEST_URL ||
    !ACTIONS_ID_TOKEN_REQUEST_TOKEN ||
    !DEPLOYER_URL ||
    !GITHUB_SHA ||
    !candidate ||
    !GITHUB_STEP_SUMMARY
  ) {
    throw new Error('Missing deployment job configuration');
  }

  const endpoint = new URL(DEPLOYER_URL);
  if (
    endpoint.protocol !== 'https:' ||
    endpoint.username ||
    endpoint.password ||
    endpoint.pathname !== '/' ||
    endpoint.search ||
    endpoint.hash
  ) {
    throw new Error('Deployer URL must be an HTTPS origin');
  }
  if (DEPLOYER_ARTIFACT_TOKEN || DEPLOYER_ORIGIN_SHA256) {
    const digest = createHash('sha256').update(endpoint.origin).digest('hex');
    if (!DEPLOYER_ARTIFACT_TOKEN || DEPLOYER_ORIGIN_SHA256 !== digest) {
      throw new Error('Temporary artifact authentication requires the reviewed Deployer origin');
    }
  }
  const tokenUrl = new URL(ACTIONS_ID_TOKEN_REQUEST_URL);
  tokenUrl.searchParams.set('audience', audience);
  const tokenResponse = await fetch(tokenUrl, {
    headers: { authorization: `Bearer ${ACTIONS_ID_TOKEN_REQUEST_TOKEN}` },
  });
  if (!tokenResponse.ok) {
    throw new Error('GitHub OIDC token request failed');
  }
  const token = (await tokenResponse.json()).value;
  if (typeof token !== 'string' || !token) {
    throw new Error('GitHub OIDC token response was incomplete');
  }

  const bytes = await readFile(candidate);
  const url = new URL('/v1/deployments', endpoint);
  let response;
  try {
    response = await fetch(url, {
      method: 'POST',
      redirect: 'error',
      signal: AbortSignal.timeout(deploymentTimeoutMs),
      headers: {
        authorization: `Bearer ${token}`,
        ...(DEPLOYER_ARTIFACT_TOKEN ? { 'x-three-github-artifact-token': DEPLOYER_ARTIFACT_TOKEN } : {}),
        'content-type': 'application/json',
      },
      body: JSON.stringify({ sourceRevision: GITHUB_SHA, bundle: bytes.toString('base64') }),
    });
  } catch {
    throw new Error('Deployment outcome unknown; the request may have completed');
  }
  if (response.status === 503) {
    let body;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    if (body?.code === 'dependency_unavailable' && Object.keys(body).length === 1) {
      throw new Error('Deployer returned HTTP 503');
    }
  }
  if (response.status === 403) {
    throw new Error(await deploymentDenial(response, url, token));
  }
  if ([400, 401].includes(response.status)) {
    throw new Error(`Deployer returned HTTP ${response.status}`);
  }
  if (response.status !== 200) {
    throw new Error(`Deployment outcome unknown; Deployer returned HTTP ${response.status}`);
  }

  let receipt;
  try {
    receipt = await response.json();
  } catch {
    throw new Error('Deployment outcome unknown; the success receipt was unreadable');
  }
  if (
    receipt?.sourceRevision !== GITHUB_SHA ||
    typeof receipt.workerVersionId !== 'string' ||
    !receipt.workerVersionId ||
    typeof receipt.deploymentId !== 'string' ||
    !receipt.deploymentId
  ) {
    throw new Error('Deployment outcome unknown; the success receipt was incomplete');
  }
  const summary = `Broker revision: \x60${receiptField(receipt.sourceRevision)}\x60\n\nWorker version: \x60${receiptField(receipt.workerVersionId)}\x60\n\nDeployment: \x60${receiptField(receipt.deploymentId)}\x60\n`;
  process.stdout.write(`Broker deployment confirmed.\n${summary}`);
  try {
    await appendFile(GITHUB_STEP_SUMMARY, summary);
  } catch {
    throw new Error('Broker deployment confirmed, but writing the job summary failed');
  }
}

deploy().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
