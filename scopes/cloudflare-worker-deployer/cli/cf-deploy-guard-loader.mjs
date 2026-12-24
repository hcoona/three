import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { installDeployGuard } from './cf-deploy-guard.mjs';
import { installModuleAllowlist } from './cf-module-allowlist.mjs';
import { pinnedCfFiles } from './provision-broker.mjs';

if (process.versions.node !== '26.15.0' || process.versions.undici !== '8.14.1') {
  throw new Error('Unexpected Node');
}
const { bin, dist, dependencyRoots } = pinnedCfFiles();
installModuleAllowlist(bin, [dist, ...dependencyRoots]);
const { t: loadUndici } = await import(pathToFileURL(join(dist, 'undici-Dc9X5Dj_.mjs')).href);
installDeployGuard(loadUndici(), {
  origin: 'https://api.cloudflare.com',
  accountId: process.env.CLOUDFLARE_ACCOUNT_ID ?? '',
  worker: 'three-cloudflare-worker-deployer',
});
