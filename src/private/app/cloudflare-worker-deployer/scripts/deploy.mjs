import { publicEncrypt } from 'node:crypto';
import { appendFile, readFile } from 'node:fs/promises';
import { deploymentDenial } from './deployment-denial.mjs';

const audience = 'urn:three:cloudflare-worker-deployer';
const deploymentTimeoutMs = 300_000;

async function dependencyFailure(headers) {
  const message = 'Deployer returned HTTP 503';
  const failure = headers.get('x-three-artifact-failure');
  if (!['http', 'response-format', 'transport'].includes(failure)) {
    return message;
  }
  const status = headers.get('x-three-artifact-status');
  const upstream = /^[1-5][0-9]{2}$/.test(status) ? `, upstream HTTP ${status}` : '';
  const rateLimited =
    failure === 'http' && ['403', '429'].includes(status) && headers.get('x-three-artifact-rate-limited') === 'true'
      ? ', rate-limited'
      : '';
  const diagnostic = `GitHub artifact lookup: ${failure}${upstream}${rateLimited}`;
  try {
    const key = await readFile(new URL('artifact-diagnostic-key.pem', import.meta.url));
    const capsule = publicEncrypt({ key, oaepHash: 'sha256' }, Buffer.from(diagnostic)).toString('base64url');
    return `${message} [artifact diagnostic ${capsule}]`;
  } catch {
    return message;
  }
}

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
      throw new Error(await dependencyFailure(response.headers));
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
