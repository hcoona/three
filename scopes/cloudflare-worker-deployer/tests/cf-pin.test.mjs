// @ts-check
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'vitest';
import { adapter } from './adapter-runtime.mjs';

test('rejects a modified dependency resolved by the cf installation', (t) => {
  const directory = mkdtempSync(join(tmpdir(), 'cf-pin-test-'));
  t.onTestFinished(() => rmSync(directory, { recursive: true, force: true }));
  const fixture = fileURLToPath(new URL('./installation-fixture.mjs', import.meta.url));
  const { runtime, env } = adapter(t);
  const proof = execFileSync(runtime, [fixture, directory], { cwd: env.HOME, env, encoding: 'utf8' });
  assert.deepEqual(JSON.parse(proof), { node: '26.15.0', checked: ['original', 'modified'] });
});
