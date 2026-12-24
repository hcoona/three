import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { createInterface } from 'node:readline/promises';
import { Writable } from 'node:stream';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { checkOverrides, checkProjectConfig, pinnedCfFiles } from './provision-broker.mjs';

const worker = 'three-cloudflare-worker-deployer';

export async function verifyAndDeploy({ accountId, tokenId, token, fetchImpl, deploy }) {
  if (!/^[0-9a-f]{32}$/.test(accountId) || !/^[0-9a-f]{32}$/.test(tokenId)) throw new Error('Invalid identity');
  if (!token || token.length > 1024 || !/^[A-Za-z0-9._~+/-]+=*$/.test(token)) throw new Error('Invalid token');
  const response = await fetchImpl(`https://api.cloudflare.com/client/v4/accounts/${accountId}/tokens/verify`, {
    method: 'GET',
    headers: { authorization: `Bearer ${token}` },
    redirect: 'error',
    signal: AbortSignal.timeout(20_000),
  });
  if (!response.ok) throw new Error('Token verification failed');
  const body = await response.json();
  if (body?.success !== true || body.result?.id !== tokenId || body.result.status !== 'active') {
    throw new Error('Token verification failed');
  }
  await deploy(JSON.stringify({ CLOUDFLARE_ACCOUNT_ID: accountId, CLOUDFLARE_API_TOKEN: token }));
}

/**
 * @param {import('node:stream').Readable & {isTTY?: boolean}} [input]
 * @param {import('node:stream').Writable & {isTTY?: boolean}} [status]
 */
export async function promptForCredentials(input = process.stdin, status = process.stderr) {
  if (!input.isTTY || !status.isTTY) throw new Error('A private terminal is required');
  const silentOutput = new Writable({
    write(_chunk, _encoding, done) {
      done();
    },
  });
  const terminal = createInterface({ input, output: silentOutput, terminal: true });
  try {
    status.write('Verified token ID (input hidden): ');
    const tokenId = await terminal.question('');
    status.write('\nDashboard token (input hidden): ');
    const token = await terminal.question('');
    status.write('\n');
    return { tokenId, token };
  } finally {
    terminal.close();
    silentOutput.destroy();
  }
}

/**
 * @typedef {{detached: boolean, env: NodeJS.ProcessEnv, stdio: ['pipe', 'ignore', 'ignore']}} LaunchOptions
 * @typedef {import('node:events').EventEmitter & {stdin: import('node:stream').Writable, pid?: number}} Child
 * @param {string} input
 * @param {string} bin
 * @param {(program: string, args: string[], options: LaunchOptions) => Child} [spawnImpl]
 */
export function deploySecrets(input, bin, spawnImpl = spawn, timeoutMs = 180_000) {
  return new Promise((resolvePromise, reject) => {
    const child = spawnImpl(
      '/bin/sh',
      [
        '-c',
        '/bin/cat | "$@"',
        'cf-deploy',
        process.execPath,
        '--import',
        fileURLToPath(new URL('./cf-deploy-guard-loader.mjs', import.meta.url)),
        bin,
        'deploy',
        '--prebuilt',
        '--no-provision',
        '--secrets-file',
        '/dev/stdin',
        '--profile',
        'default',
      ],
      {
        detached: true,
        stdio: ['pipe', 'ignore', 'ignore'],
        env: {
          ...process.env,
          CF_DELEGATION: '1',
          DO_NOT_TRACK: '1',
          MISE_LOCKFILE: '0',
          WRANGLER_SEND_METRICS: 'false',
        },
      },
    );
    let stopping = false;
    let finished = false;
    const finish = (error) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      process.off('SIGINT', stop);
      process.off('SIGTERM', stop);
      if (error) reject(error);
      else resolvePromise();
    };
    const stop = () => {
      if (stopping) return;
      stopping = true;
      if (!Number.isInteger(child.pid) || child.pid <= 1) {
        finish(new Error('Deployment not confirmed'));
        return;
      }
      try {
        process.kill(-child.pid, 'SIGKILL');
      } catch (error) {
        if (error.code !== 'ESRCH') finish(new Error('Deployment not confirmed'));
      }
    };
    const timer = setTimeout(stop, timeoutMs);
    process.on('SIGINT', stop);
    process.on('SIGTERM', stop);
    child.on('error', finish);
    child.stdin.on('error', () => {});
    child.on('close', (code) => finish(!stopping && code === 0 ? undefined : new Error('Deployment not confirmed')));
    child.stdin.end(input);
  });
}

async function main() {
  if (process.argv.length !== 2 || process.versions.node !== '26.15.0' || process.versions.undici !== '8.14.1') {
    throw new Error('Invalid environment');
  }
  checkOverrides(process.env);
  checkProjectConfig(process.cwd());
  const config = JSON.parse(
    readFileSync(
      join(process.cwd(), '.cloudflare', 'output', 'v1', 'workers', 'default', 'worker.config.json'),
      'utf8',
    ),
  );
  if (config?.name !== worker || config.workersDev !== true || config.previewUrls !== false) {
    throw new Error('Unexpected prebuilt output');
  }
  const { bin } = pinnedCfFiles();
  const { tokenId, token } = await promptForCredentials();
  await verifyAndDeploy({
    accountId: process.env.CLOUDFLARE_ACCOUNT_ID ?? '',
    tokenId,
    token,
    fetchImpl: globalThis.fetch,
    deploy: (input) => deploySecrets(input, bin),
  });
  process.stdout.write('Deployment command completed; verify provider state.\n');
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  main().catch(() => {
    process.stderr.write('Deployer bootstrap was not confirmed; stop and reconcile.\n');
    process.exitCode = 1;
  });
}
