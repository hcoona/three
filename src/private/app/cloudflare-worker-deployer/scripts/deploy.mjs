import { appendFile, readFile } from 'node:fs/promises';

const audience = 'urn:three:cloudflare-worker-deployer';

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
      headers: {
        authorization: `Bearer ${token}`,
        'content-type': 'application/json',
      },
      body: JSON.stringify({ sourceRevision: GITHUB_SHA, bundle: bytes.toString('base64') }),
    });
  } catch {
    throw new Error('Deployment outcome unknown; the request may have completed');
  }
  if (response.status >= 500) {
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
    throw new Error('Deployment outcome unknown; the request may still complete');
  }
  if (response.status !== 200) {
    throw new Error(`Deployer returned HTTP ${response.status}`);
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
  await appendFile(
    GITHUB_STEP_SUMMARY,
    `Broker revision: \x60${receipt.sourceRevision}\x60\n\nWorker version: \x60${receipt.workerVersionId}\x60\n\nDeployment: \x60${receipt.deploymentId}\x60\n`,
  );
  process.stdout.write('Broker deployment confirmed.\n');
}

deploy().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
