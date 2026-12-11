import assert from 'node:assert/strict';
import { appendFileSync, copyFileSync, cpSync, mkdirSync, mkdtempSync, realpathSync, rmSync } from 'node:fs';
import * as nodeModule from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
import {
  pinnedCfFiles,
  verifyPinnedCfRoot,
} from '../../../../src/private/app/cloudflare-worker-deployer/scripts/provision-broker.mjs';

const installation = (() => {
  if (process.versions.node !== '26.15.0' || process.platform === 'win32') return undefined;
  try {
    return pinnedCfFiles();
  } catch {
    return undefined;
  }
})();

test('rejects a modified dependency resolved by the cf installation', { skip: !installation }, (t) => {
  const directory = mkdtempSync(join(tmpdir(), 'cf-pin-test-'));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const modules = join(directory, 'node_modules');
  const cfRoot = join(modules, 'cf');
  const sourceRoot = dirname(dirname(installation.bin));
  mkdirSync(join(cfRoot, 'bin'), { recursive: true });
  copyFileSync(join(sourceRoot, 'package.json'), join(cfRoot, 'package.json'));
  copyFileSync(installation.bin, join(cfRoot, 'bin', 'cf'));
  cpSync(installation.dist, join(cfRoot, 'dist'), { recursive: true });

  const findRoot = (name, from) => dirname(realpathSync(nodeModule.findPackageJSON(name, pathToFileURL(from))));
  const output = findRoot('@cloudflare/build-output-utils', join(installation.dist, 'index.mjs'));
  const config = findRoot('@cloudflare/config', join(output, 'package.json'));
  const zod = findRoot('zod', join(config, 'package.json'));
  mkdirSync(join(modules, '@cloudflare'), { recursive: true });
  cpSync(output, join(modules, '@cloudflare', 'build-output-utils'), { recursive: true });
  cpSync(config, join(modules, '@cloudflare', 'config'), { recursive: true });
  cpSync(zod, join(modules, 'zod'), { recursive: true });
  assert.doesNotThrow(() => verifyPinnedCfRoot(cfRoot));

  appendFileSync(join(modules, 'zod', 'package.json'), '\n');
  assert.throws(() => verifyPinnedCfRoot(cfRoot), /Pinned cf dependency mismatch/);
});
