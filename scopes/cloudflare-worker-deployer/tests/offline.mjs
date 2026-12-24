// @ts-check
import assert from 'node:assert/strict';
import { afterAll } from 'vitest';

// A missing substitute must fail even when the Worker catches the error.
let requests = 0;
globalThis.fetch = () => {
  requests++;
  throw new Error('Worker tests require a synthetic transport');
};
afterAll(() => assert.equal(requests, 0));
