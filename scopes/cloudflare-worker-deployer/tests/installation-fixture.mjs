// @ts-check
import assert from 'node:assert/strict';
import { appendFileSync, copyFileSync, cpSync, mkdirSync, realpathSync } from 'node:fs';
import * as nodeModule from 'node:module';
import { dirname, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { pinnedCfFiles, verifyPinnedCfRoot } from '../cli/provision-broker.mjs';

const installation = pinnedCfFiles();
const directory = process.argv[2];
assert.ok(directory && process.versions.node === '26.15.0');
const modules = join(directory, 'node_modules');
const cfRoot = join(modules, 'cf');
const sourceRoot = dirname(dirname(installation.bin));
mkdirSync(join(cfRoot, 'bin'), { recursive: true });
copyFileSync(join(sourceRoot, 'package.json'), join(cfRoot, 'package.json'));
copyFileSync(installation.bin, join(cfRoot, 'bin', 'cf'));
cpSync(installation.dist, join(cfRoot, 'dist'), { recursive: true });

/**
 * @param {string} name
 * @param {string} from
 */
const findRoot = (name, from) => {
  const path = nodeModule.findPackageJSON(name, pathToFileURL(from));
  assert.ok(path);
  return dirname(realpathSync(path));
};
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
process.stdout.write(JSON.stringify({ node: process.versions.node, checked: ['original', 'modified'] }));
