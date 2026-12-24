import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync } from 'node:fs';
import * as nodeModule from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve, sep } from 'node:path';
import { pathToFileURL } from 'node:url';

const worker = 'three-r2-oidc-broker';
const apiOrigin = 'https://api.cloudflare.com';
const pinnedDist = 'e04b59f3a593fc13f56b7229c986970bf1ecfad5ff1f2c5ff89ca91dea0d8ecf';
const pinnedBin = '0ebae764acd60cf74bdfd84c5950c4902da96cee3a126fcf416e7ace10aa1632';
const pinnedPackage = '4136587f4e736150bb9edf08fd91b2baedd3470afd32455442d5608eb5d158df';
const pinnedDependencies = {
  '@cloudflare/build-output-utils': 'b6202d634b087edf5b95c0808cb21010c2c2443cd3f24897b0f13c2cc623caa5',
  '@cloudflare/config': '5c430d857ffe9c9cc089d95adb33bd8680c256de7f8ae78a3f443521041dca70',
  zod: 'db46a4d7204c9de4701f51791c62271afeaa809e1d44902f772b9fb174253987',
};
const overrides = [
  'CF_ACCOUNT_ID',
  'CF_API_KEY',
  'CF_API_TOKEN',
  'CF_EMAIL',
  'CF_DELEGATION',
  'CF_API_BASE_URL',
  'CLOUDFLARE_ACCESS_CLIENT_ID',
  'CLOUDFLARE_ACCESS_CLIENT_SECRET',
  'CLOUDFLARE_API_BASE_URL',
  'CLOUDFLARE_API_HEADERS',
  'CLOUDFLARE_API_KEY',
  'CLOUDFLARE_API_TOKEN',
  'CLOUDFLARE_AUTH_PROFILE',
  'CLOUDFLARE_AUTH_USE_KEYRING',
  'CLOUDFLARE_CI_OVERRIDE_WORKER_NAME',
  'CLOUDFLARE_CLIENT_ID',
  'CLOUDFLARE_COMPLIANCE_REGION',
  'CLOUDFLARE_CF_FETCH_PATH',
  'CLOUDFLARE_EMAIL',
  'CLOUDFLARE_ENV',
  'CLOUDFLARE_ZONE_ID',
  'DEBUG',
  'ALL_PROXY',
  'HTTP_PROXY',
  'HTTPS_PROXY',
  'NODE_DEBUG',
  'NODE_OPTIONS',
  'NODE_TLS_REJECT_UNAUTHORIZED',
  'NODE_USE_ENV_PROXY',
  'WRANGLER_API_ENVIRONMENT',
  'WRANGLER_AUTH_DOMAIN',
  'WRANGLER_AUTH_URL',
  'WRANGLER_CF_AUTHORIZATION_TOKEN',
  'WRANGLER_LOG_SANITIZE',
  'WRANGLER_REVOKE_URL',
  'WRANGLER_TOKEN_URL',
  'all_proxy',
  'http_proxy',
  'https_proxy',
];

export function checkOverrides(env) {
  if (overrides.some((name) => env[name] !== undefined)) throw new Error('Environment override present');
}

export function checkProjectConfig(start) {
  let directory = realpathSync(start);
  while (true) {
    if (existsSync(join(directory, 'cloudflare.config.ts'))) throw new Error('Project configuration present');
    const parent = dirname(directory);
    if (parent === directory) return;
    directory = parent;
  }
}

function distHash(directory) {
  const files = [];
  function collect(relative) {
    for (const entry of readdirSync(join(directory, relative), { withFileTypes: true })) {
      const path = join(relative, entry.name);
      if (entry.isDirectory()) collect(path);
      else if (entry.isFile()) files.push(path);
      else throw new Error('Unexpected cf package entry');
    }
  }
  collect('');
  files.sort();
  const digest = createHash('sha256');
  for (const path of files) {
    digest.update(path.split(sep).join('/')).update('\0');
    digest.update(
      createHash('sha256')
        .update(readFileSync(join(directory, path)))
        .digest(),
    );
  }
  return digest.digest('hex');
}

export function guardedFetch(fetchImpl, createUrl) {
  const origin = new URL(createUrl).origin;
  let sent = false;
  return (input, init = {}) => {
    const request = input instanceof Request ? input : new Request(input, init);
    const method = init.method ?? request.method;
    if (new URL(request.url).origin !== origin) return fetchImpl(input, init);
    if (method !== 'GET') {
      if (method !== 'POST' || request.url !== createUrl || sent) throw new Error('Unexpected provider write');
      sent = true;
    }
    return fetchImpl(input, { ...init, redirect: 'manual' });
  };
}

export async function guardedClient(auth, createUrl) {
  const nativeFetch = globalThis.fetch;
  globalThis.fetch = guardedFetch(nativeFetch, createUrl);
  try {
    return await auth.n({ local: false, dryRun: false });
  } finally {
    globalThis.fetch = nativeFetch;
  }
}

async function readAccount(client, accountUrl, accountId) {
  const response = await client.fetch(
    accountUrl,
    { method: 'GET', signal: AbortSignal.timeout(20_000) },
    { timeoutInSeconds: 20 },
  );
  if (!response.ok) throw new Error('Account could not be verified');
  const body = await response.json();
  if (body?.success !== true || body.result?.id !== accountId) throw new Error('Unexpected account');
}

export async function provisionBroker(client, accountId, create, dashboard = false) {
  if (!/^[0-9a-f]{32}$/.test(accountId)) throw new Error('Invalid account');
  const accountUrl = `${apiOrigin}/client/v4/accounts/${accountId}`;
  const createUrl = `${accountUrl}/workers/workers`;
  const workerUrl = `${createUrl}/${worker}`;
  await readAccount(client, accountUrl, accountId);
  const existing = await client.fetch(
    workerUrl,
    { method: 'GET', signal: AbortSignal.timeout(20_000) },
    { timeoutInSeconds: 20 },
  );
  if (existing.status !== 404) throw new Error('Worker absence could not be established');
  if (!dashboard) {
    const roleName = 'Individual Workers Editor';
    const roleUrl = `${accountUrl}/tokens/permission_groups?name=${encodeURIComponent(roleName)}`;
    const roleResponse = await client.fetch(
      roleUrl,
      { method: 'GET', signal: AbortSignal.timeout(20_000) },
      { timeoutInSeconds: 20 },
    );
    if (!roleResponse.ok) throw new Error('Permission group could not be checked');
    const roleBody = await roleResponse.json();
    if (roleBody?.success !== true || !Array.isArray(roleBody.result)) {
      throw new Error('Permission group could not be checked');
    }
    const roles = roleBody.result.filter((item) => item?.name === roleName);
    if (roles.length !== 1 || typeof roles[0].is_selectable !== 'boolean') {
      throw new Error('Permission group could not be checked');
    }
    if (!roles[0].is_selectable) {
      if (create) throw new Error('Permission group unavailable');
      return 'role-unavailable';
    }
  }
  if (!create) return dashboard ? 'resource-ready' : 'ready';

  const response = await client.fetch(
    createUrl,
    {
      method: 'POST',
      signal: AbortSignal.timeout(30_000),
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        name: worker,
        logpush: false,
        observability: { enabled: false },
        subdomain: { enabled: false, previews_enabled: false },
        tags: [],
        tail_consumers: [],
      }),
    },
    { timeoutInSeconds: 30 },
  );
  if (!response.ok) throw new Error('Worker creation was not confirmed');
  const body = await response.json();
  if (body?.success !== true || body.result?.name !== worker || typeof body.result.id !== 'string' || !body.result.id) {
    throw new Error('Worker creation was not confirmed');
  }
  const observed = await client.fetch(
    workerUrl,
    { method: 'GET', signal: AbortSignal.timeout(20_000) },
    { timeoutInSeconds: 20 },
  );
  if (!observed.ok) throw new Error('Worker state was not confirmed');
  const state = await observed.json();
  if (
    state?.success !== true ||
    state.result?.id !== body.result.id ||
    state.result.name !== worker ||
    state.result.deployed_on !== null ||
    state.result.subdomain?.enabled !== false ||
    state.result.subdomain.previews_enabled !== false
  )
    throw new Error('Worker state was not confirmed');
  return 'created';
}

export function pinnedCfFiles() {
  const root = execFileSync('mise', ['where', 'npm:cf@1.1.0'], {
    encoding: 'utf8',
    env: { ...process.env, MISE_LOCKFILE: '0' },
    stdio: ['ignore', 'pipe', 'ignore'],
  }).trim();
  const modules = join(root, 'node_modules', '.mise');
  const candidates = readdirSync(modules).filter((name) => name === 'cf@1.1.0' || name.startsWith('cf@1.1.0_'));
  if (candidates.length !== 1) throw new Error('Pinned cf installation unavailable');
  const packageRoot = join(modules, candidates[0], 'node_modules', 'cf');
  return verifyPinnedCfRoot(packageRoot);
}

export function verifyPinnedCfRoot(packageRoot) {
  const packageContents = readFileSync(join(packageRoot, 'package.json'));
  if (
    createHash('sha256').update(packageContents).digest('hex') !== pinnedPackage ||
    JSON.parse(packageContents.toString('utf8')).version !== '1.1.0'
  ) {
    throw new Error('Unexpected cf version');
  }
  const dist = join(packageRoot, 'dist');
  if (distHash(dist) !== pinnedDist) throw new Error('Pinned cf adapter mismatch');
  const bin = join(packageRoot, 'bin', 'cf');
  if (createHash('sha256').update(readFileSync(bin)).digest('hex') !== pinnedBin) {
    throw new Error('Pinned cf entrypoint mismatch');
  }
  const resolvePackage = (name, from) => {
    const manifest = nodeModule.findPackageJSON(name, pathToFileURL(from));
    if (!manifest) throw new Error('Pinned cf dependency unavailable');
    const root = dirname(realpathSync(manifest));
    if (distHash(root) !== pinnedDependencies[name]) throw new Error('Pinned cf dependency mismatch');
    return join(root, 'package.json');
  };
  const output = resolvePackage('@cloudflare/build-output-utils', join(dist, 'index.mjs'));
  const config = resolvePackage('@cloudflare/config', output);
  if (resolvePackage('@cloudflare/config', join(dist, 'index.mjs')) !== config) {
    throw new Error('Unexpected cf dependency resolution');
  }
  const zod = resolvePackage('zod', config);
  return { bin, dist, dependencyRoots: [dirname(output), dirname(config), dirname(zod)] };
}

async function pinnedCf() {
  const { dist } = pinnedCfFiles();
  const auth = await import(pathToFileURL(join(dist, 'auth-DyniKh7d.mjs')).href);
  const oauth = await import(pathToFileURL(join(dist, 'oauth-C_B_KG1W.mjs')).href);
  oauth.h('default');
  if (oauth.i() !== 'default' || oauth.l() !== true || oauth.u() !== false)
    throw new Error('Default OAuth unavailable');
  return auth;
}

async function main() {
  const args = process.argv.slice(2);
  if (args.length !== 1 || !['--check', '--create', '--check-dashboard', '--create-dashboard'].includes(args[0]))
    throw new Error('Invalid mode');
  if (process.versions.node !== '26.15.0' || process.versions.undici !== '8.14.1') throw new Error('Unexpected Node');
  checkOverrides(process.env);
  const accountId = process.env.CLOUDFLARE_ACCOUNT_ID ?? '';
  if (!/^[0-9a-f]{32}$/.test(accountId)) throw new Error('Invalid account');
  const cwd = process.cwd();
  const directory = mkdtempSync(join(tmpdir(), 'three-cf-provision-'));
  try {
    checkProjectConfig(directory);
    process.chdir(directory);
    const auth = await pinnedCf();
    const createUrl = `${apiOrigin}/client/v4/accounts/${accountId}/workers/workers`;
    const client = await guardedClient(auth, createUrl);
    const outcome = await provisionBroker(
      client,
      accountId,
      args[0].startsWith('--create'),
      args[0].endsWith('-dashboard'),
    );
    process.stdout.write(`${JSON.stringify({ outcome })}\n`);
  } finally {
    process.chdir(cwd);
    rmSync(directory, { recursive: true, force: true });
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  main().catch(() => {
    process.stderr.write(
      process.argv[2]?.startsWith('--check')
        ? 'Broker preflight was not confirmed.\n'
        : 'Broker provisioning was not confirmed; stop and reconcile before another attempt.\n',
    );
    process.exitCode = 1;
  });
}
