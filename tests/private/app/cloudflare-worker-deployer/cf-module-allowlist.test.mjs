import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
import { pinnedCfFiles } from '../../../../src/private/app/cloudflare-worker-deployer/scripts/provision-broker.mjs';

const installed = (() => {
  if (process.versions.node !== '26.15.0' || process.platform === 'win32') return false;
  try {
    pinnedCfFiles();
    return true;
  } catch {
    return false;
  }
})();

test('loads only verified roots and rejects a symlink escaping them', {
  skip: process.versions.node !== '26.15.0' || process.platform === 'win32',
}, (t) => {
  const directory = mkdtempSync(join(tmpdir(), 'cf-allowlist-test-'));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const allowed = join(directory, 'allowed');
  mkdirSync(allowed);
  const entry = join(directory, 'entry.mjs');
  const good = join(allowed, 'good.mjs');
  const outside = join(directory, 'outside.mjs');
  const escapeLink = join(allowed, 'escape.mjs');
  writeFileSync(entry, '');
  writeFileSync(good, 'export default 42;');
  writeFileSync(outside, 'throw new Error("outside code executed");');
  symlinkSync(outside, escapeLink);
  const moduleUrl = new URL(
    '../../../../src/private/app/cloudflare-worker-deployer/scripts/cf-module-allowlist.mjs',
    import.meta.url,
  );
  const code = `
    import { installModuleAllowlist } from ${JSON.stringify(moduleUrl.href)};
    installModuleAllowlist(${JSON.stringify(entry)}, [${JSON.stringify(allowed)}]);
    if ((await import(${JSON.stringify(pathToFileURL(good).href)})).default !== 42) process.exit(2);
    await import('node:path');
    for (const url of [${JSON.stringify(pathToFileURL(outside).href)}, ${JSON.stringify(pathToFileURL(escapeLink).href)}]) {
      try { await import(url); process.exit(3); }
      catch (error) { if (!String(error.message).includes('Unexpected module')) process.exit(4); }
    }
  `;
  const child = spawnSync(process.execPath, ['--input-type=module', '-e', code], { encoding: 'utf8', timeout: 10_000 });
  assert.equal(child.status, 0, child.stderr);
});

test('the production loader installs the allowlist before executing other modules', { skip: !installed }, (t) => {
  const directory = mkdtempSync(join(tmpdir(), 'cf-loader-test-'));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const outside = join(directory, 'outside.mjs');
  writeFileSync(outside, 'throw new Error("outside code executed");');
  const loader = new URL(
    '../../../../src/private/app/cloudflare-worker-deployer/scripts/cf-deploy-guard-loader.mjs',
    import.meta.url,
  );
  const code = `
    try { await import(${JSON.stringify(pathToFileURL(outside).href)}); process.exit(3); }
    catch (error) { if (!String(error.message).includes('Unexpected module')) process.exit(4); }
  `;
  const child = spawnSync(process.execPath, ['--import', loader.href, '--input-type=module', '-e', code], {
    encoding: 'utf8',
    timeout: 30_000,
    env: { ...process.env, CLOUDFLARE_ACCOUNT_ID: 'a'.repeat(32), CF_DELEGATION: '1', MISE_LOCKFILE: '0' },
  });
  assert.equal(child.status, 0, child.stderr);
});
