export const BROKER = 'three-r2-oidc-broker';

export async function sha256Hex(bytes) {
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), (value) => value.toString(16).padStart(2, '0')).join('');
}

export async function brokerProfileFingerprint(accountId, revision, configJson) {
  const profile = JSON.stringify(['three-broker-profile-v1', accountId, BROKER, revision, configJson]);
  return sha256Hex(new TextEncoder().encode(profile));
}
