// @ts-check
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, isAbsolute, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const profile = fileURLToPath(new URL('../verification/adapter/', import.meta.url));
const graph = '.mise/locks/npm-cf/1.1.0';
const nodeDigest = '8d6c23efd53826dd23137d83c44b504c0909357067947bfc3245513ad42027c6';

/** @param {import('vitest').TestContext} t */
export function adapter(t, needCf = true) {
  const home = mkdtempSync(join(tmpdir(), 'worker-tools-'));
  t.onTestFinished(() => rmSync(home, { recursive: true, force: true }));
  return lockedTools(home, needCf);
}

/**
 * DEP-003 and DEP-010. No clone trust or ambient configuration for either lookup.
 * @param {string} home Fresh private directory; the caller owns cleanup.
 */
export function lockedTools(home, needCf = true) {
  const installs = process.env.WORKER_TEST_INSTALLS;
  assert.ok(installs && isAbsolute(installs), 'Prepare the locked Worker test tools first');
  const config = join(home, 'profile');
  for (const file of ['mise.toml', 'mise.lock', graph + '/package.json', graph + '/aube-lock.yaml']) {
    mkdirSync(dirname(join(config, file)), { recursive: true });
    copyFileSync(join(profile, file), join(config, file));
  }
  const base = { HOME: home, TMPDIR: home, PATH: process.env.PATH, MISE_OFFLINE: '1', MISE_AUTO_INSTALL: '0' };
  /** @param {string} tool */
  const where = (tool) =>
    execFileSync('mise', ['-C', config, '--locked', 'where', tool], {
      encoding: 'utf8',
      cwd: home,
      env: { ...base, MISE_TRUSTED_CONFIG_PATHS: config, MISE_INSTALLS_DIR: installs },
    }).trim();
  const runtime = join(where('node@26.15.0'), 'bin', 'node');
  assert.equal(createHash('sha256').update(readFileSync(runtime)).digest('hex'), nodeDigest);
  const versions = execFileSync(runtime, ['-p', 'JSON.stringify([process.versions.node, process.versions.undici])'], {
    encoding: 'utf8',
    cwd: home,
    env: base,
  });
  assert.deepEqual(JSON.parse(versions), ['26.15.0', '8.14.1']);

  const local = join(home, 'installs');
  if (needCf) {
    const root = where('npm:cf@1.1.0');
    const expected = readFileSync(join(config, graph, 'aube-lock.yaml'));
    assert.ok(readFileSync(join(root, 'aube-lock.yaml')).equals(expected), 'Unexpected cf tool graph');
    // Only the child sees the graph-specific installation under the ordinary
    // operator name. It still runs pinnedCfFiles before loading any modules.
    mkdirSync(join(local, 'npm-cf'), { recursive: true });
    symlinkSync(root, join(local, 'npm-cf', '1.1.0'));
  }
  return { runtime, env: { ...base, MISE_INSTALLS_DIR: local, MISE_LOCKFILE: '0' } };
}
