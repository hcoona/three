// @ts-check
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { getBrowserExtensionVersion, getVersionInfo, projectRoot } from '../build/version-utils.mjs';

const output = path.join(projectRoot, '.output');
const product = path.basename(projectRoot);
const workspace = path.resolve(projectRoot, '../..');
const member = path.relative(workspace, projectRoot);
const expected = getBrowserExtensionVersion(await getVersionInfo(projectRoot));

/** @param {string} root */
function files(root) {
  return readdirSync(root, { recursive: true, encoding: 'utf8' })
    .filter((name) => statSync(path.join(root, name)).isFile())
    .sort();
}

/** @param {string} suffix @param {string} destination */
function unpack(suffix, destination) {
  const names = readdirSync(output).filter((name) => name.endsWith(`-${suffix}.zip`));
  assert.equal(names.length, 1, `Expected one new ${suffix} ZIP`);
  const [name] = names;
  assert.ok(name);
  execFileSync('python', ['-m', 'zipfile', '-e', path.join(output, name), destination]);
}

// Only run against disposable output. Never delete a developer's previous ZIP.
assert.equal(readdirSync(output).some((name) => name.endsWith('.zip')), false, 'Use a clean build directory');
const temp = mkdtempSync(path.join(tmpdir(), 'extension-delivery-'));
try {
  for (const browser of ['chrome', 'edge', 'firefox']) {
    const command = browser === 'chrome' ? 'zip' : `zip:${browser}`;
    execFileSync('pnpm', ['run', command], { cwd: projectRoot, stdio: 'inherit' });
    const root = path.join(temp, browser);
    unpack(browser, root);
    const manifest = JSON.parse(readFileSync(path.join(root, 'manifest.json'), 'utf8'));
    assert.equal(manifest.version, expected);
    assert.equal(manifest.manifest_version, browser === 'firefox' ? 2 : 3);
  }

  const source = path.join(temp, 'source');
  unpack('sources', source);
  assert.deepEqual(readFileSync(path.join(source, 'pnpm-lock.yaml')),
    readFileSync(path.join(workspace, 'pnpm-lock.yaml')));
  execFileSync('pnpm', ['install', '--frozen-lockfile', '--ignore-scripts', '--filter', `${product}...`],
    { cwd: source, stdio: 'inherit' });
  execFileSync('pnpm', ['--dir', member, 'exec', 'wxt', 'build', '-b', 'firefox'], {
    cwd: source, stdio: 'inherit', env: { ...process.env, BROWSER_EXTENSION_VERSION: expected },
  });
  const rebuilt = path.join(source, member, '.output', 'firefox-mv2');
  const archive = path.join(temp, 'firefox');
  assert.deepEqual(files(rebuilt), files(archive));
  for (const file of files(archive)) {
    assert.deepEqual(readFileSync(path.join(rebuilt, file)), readFileSync(path.join(archive, file)), file);
  }
} finally {
  rmSync(temp, { recursive: true, force: true });
}
