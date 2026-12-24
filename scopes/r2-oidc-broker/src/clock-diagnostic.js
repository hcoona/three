import { issue, observeClock } from './index.js';

const synthetic = {
  R2_ACCOUNT_ID: '0'.repeat(32),
  R2_PARENT_ACCESS_KEY_ID: '0'.repeat(32),
  R2_PARENT_SECRET_ACCESS_KEY: '0'.repeat(64),
};
const headers = { 'cache-control': 'no-store' };

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (
      request.method !== 'GET' ||
      url.origin !== env.BROKER_PUBLIC_ORIGIN ||
      typeof env.BROKER_CLOCK_DIAGNOSTIC_PATH !== 'string' ||
      !/^\/clock-diagnostic\/[a-f0-9]{32}$/.test(env.BROKER_CLOCK_DIAGNOSTIC_PATH) ||
      url.pathname !== env.BROKER_CLOCK_DIAGNOSTIC_PATH ||
      url.search !== '' ||
      env.R2_PARENT_SECRET_ACCESS_KEY !== undefined ||
      env.R2_PARENT_ACCESS_KEY_ID !== undefined ||
      env.R2_PARENT_API_TOKEN !== undefined
    ) {
      return new Response(null, { status: 404, headers });
    }
    try {
      const before = Date.now();
      const capturedAt = await observeClock();
      const issuedAt = Math.floor(capturedAt / 1000);
      await issue(synthetic, { bucket: 'synthetic-diagnostic', ttlSeconds: 4200 }, issuedAt);
      const beforeReply = Date.now();
      const checkedAt = await observeClock();
      return Response.json({ before, capturedAt, beforeReply, checkedAt }, { headers });
    } catch {
      return new Response(null, { status: 503, headers });
    }
  },
};
