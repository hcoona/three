import { copyFile, mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { basename, join } from 'node:path';
import { brokerProfileFingerprint } from '../src/profile.js';

const compatibilityDate = '2026-12-09';
const brokerConfiguration = JSON.stringify({ compatibility_date: compatibilityDate });
const profileRevision = 'bootstrap-1';
const text = (value) => ({ type: 'text', value });

async function prepare() {
  const [kind, bundle] = process.argv.slice(2);
  const accountId = process.env.CLOUDFLARE_ACCOUNT_ID;
  if (!['broker', 'deployer'].includes(kind) || !bundle || process.argv.length !== 4) {
    throw new Error('Usage: prepare-bootstrap.mjs <broker|deployer> <built-module>');
  }
  if (kind === 'deployer' && !/^[0-9a-f]{32}$/.test(accountId ?? '')) {
    throw new Error('Set CLOUDFLARE_ACCOUNT_ID to the designated account ID');
  }

  const isBroker = kind === 'broker';
  const moduleName = isBroker ? 'broker-v1.mjs' : 'deployer.mjs';
  if (basename(bundle) !== moduleName) {
    throw new Error(`Expected the built ${moduleName} module`);
  }

  const worker = {
    name: isBroker ? 'three-r2-oidc-broker' : 'three-cloudflare-worker-deployer',
    compatibilityDate,
    workersDev: !isBroker,
    previewUrls: false,
    env: isBroker
      ? {}
      : {
          CLOUDFLARE_ACCOUNT_ID: { type: 'secret' },
          CLOUDFLARE_API_TOKEN: { type: 'secret' },
          GITHUB_OWNER: text('hcoona'),
          GITHUB_REPO: text('three'),
          GITHUB_OWNER_ID: text('712433'),
          GITHUB_REPOSITORY_ID: text('1102295886'),
          GITHUB_WORKFLOW_REF: text('hcoona/three/.github/workflows/r2-oidc-broker-deploy.yml@refs/heads/main'),
          GITHUB_SUBJECT: text('repo:hcoona@712433/three@1102295886:environment:r2-oidc-broker-deploy'),
          BROKER_PROFILE_REVISION: text(profileRevision),
          BROKER_CONFIG_JSON: text(brokerConfiguration),
        },
    manifest: { type: 'complete', mainModule: moduleName, modules: { [moduleName]: { type: 'esm' } } },
  };
  const profileSha256 = isBroker
    ? undefined
    : await brokerProfileFingerprint(accountId, profileRevision, brokerConfiguration);
  const root = await mkdtemp(join(tmpdir(), 'three-worker-bootstrap-'));
  try {
    const output = join(root, '.cloudflare', 'output', 'v1');
    const workerDirectory = join(output, 'workers', 'default');
    const bundleDirectory = join(workerDirectory, 'bundle');
    await mkdir(bundleDirectory, { recursive: true });
    await copyFile(bundle, join(bundleDirectory, moduleName));
    await writeFile(join(output, 'config.json'), JSON.stringify({ buildContext: { isPreview: false } }));
    await writeFile(join(workerDirectory, 'worker.config.json'), JSON.stringify(worker));
  } catch {
    try {
      await rm(root, { recursive: true, force: true });
    } catch {
      throw new Error('Could not prepare or remove temporary bootstrap output');
    }
    throw new Error('Could not prepare bootstrap output');
  }
  process.stdout.write(`${JSON.stringify({ directory: root, worker: worker.name, profileSha256 })}\n`);
}

prepare().catch((error) => {
  process.stderr.write(`${error.message}\n`);
  process.exitCode = 1;
});
