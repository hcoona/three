// @ts-check
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { test } from 'vitest';

const script = fileURLToPath(new URL('../cli/profile-digest.mjs', import.meta.url));
const configuration =
  '{"compatibility_date":"2026-01-01","bindings":[{"type":"plain_text","name":"LABEL","text":"测试"}]}';
const inputs = {
  CLOUDFLARE_ACCOUNT_ID: '0123456789abcdef0123456789abcdef',
  BROKER_PROFILE_REVISION: 'profile-1',
  BROKER_CONFIG_JSON: configuration,
};

/** @param {string} [omitted] */
function runProfile(omitted) {
  /** @type {NodeJS.ProcessEnv} */
  const env = { ...inputs };
  if (omitted) delete env[omitted];
  return spawnSync(process.execPath, [script], { encoding: 'utf8', env });
}

test('profile digest command matches an independent UTF-8 golden', () => {
  const result = runProfile();
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout, 'c337748664e8b8abffc83bff1d1c7b2cbcd17b6bdafc300a45da7bd6d4e92904\n');
  assert.equal(result.stderr, '');
});

for (const name of ['CLOUDFLARE_ACCOUNT_ID', 'BROKER_PROFILE_REVISION', 'BROKER_CONFIG_JSON']) {
  test(`profile digest command fails when ${name} is absent`, () => {
    const result = runProfile(name);
    assert.notEqual(result.status, 0);
    assert.equal(result.stdout, '');
    assert.notEqual(result.stderr, '');
    assert.equal(result.stderr.includes(configuration), false);
  });
}
