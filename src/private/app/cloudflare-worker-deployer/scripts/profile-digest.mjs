import { brokerProfileFingerprint } from '../src/profile.js';

const { CLOUDFLARE_ACCOUNT_ID, BROKER_PROFILE_REVISION, BROKER_CONFIG_JSON } = process.env;
if (!CLOUDFLARE_ACCOUNT_ID || !BROKER_PROFILE_REVISION || !BROKER_CONFIG_JSON) {
  console.error('Missing Broker profile configuration');
  process.exitCode = 1;
} else {
  console.log(await brokerProfileFingerprint(CLOUDFLARE_ACCOUNT_ID, BROKER_PROFILE_REVISION, BROKER_CONFIG_JSON));
}
