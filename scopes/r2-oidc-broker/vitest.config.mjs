// @ts-check
import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: { dir: 'tests', setupFiles: ['../cloudflare-worker-deployer/tests/offline.mjs'] },
});
