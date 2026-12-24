// @ts-check
// FED-002 / FED-003. This native test fixture runs only in a private source copy.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { deployment } from './deployment.mjs';
import { handoff } from './handoff.mjs';

assert.equal(process.versions.node.split('.')[0], '26');
assert.equal(process.permission.has('net'), false);
let outbound = 0;
globalThis.fetch = () => {
  outbound++;
  throw new Error('No external dependencies in a Worker fixture');
};
const { createDeployer } = await import('../../cloudflare-worker-deployer/src/index.js');
const input = JSON.parse(readFileSync(0, 'utf8'));
const output = [];
for (const example of input.examples) output.push(await deployment(createDeployer, input, example));
if (input.scenarios.length) {
  const file = new URL('../../cloudflare-worker-deployer/broker-v1.mjs', import.meta.url);
  const bytes = readFileSync(file);
  const { exchange } = await import(file.href);
  for (const scenario of input.scenarios) output.push(await handoff(createDeployer, exchange, bytes, scenario));
}
assert.equal(outbound, 0);
process.stdout.write(JSON.stringify(output));
