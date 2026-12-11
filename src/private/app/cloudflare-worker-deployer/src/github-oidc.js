import { createRemoteJWKSet, customFetch, errors, jwtVerify } from 'jose';

export const ISSUER = 'https://token.actions.githubusercontent.com';
const JWKS = new URL('https://token.actions.githubusercontent.com/.well-known/jwks');

export class OidcUnavailable extends Error {}

export function validAudience(audience, expected) {
  return audience === expected || (Array.isArray(audience) && audience.length === 1 && audience[0] === expected);
}

export async function verifyGithubOidc(token, audience, fetchImpl) {
  const keys = createRemoteJWKSet(JWKS, {
    [customFetch]: async (...args) => {
      try {
        const response = await fetchImpl(...args);
        if (!response.ok) {
          throw new OidcUnavailable();
        }
        const keyset = await response.clone().json();
        if (!keyset || typeof keyset !== 'object' || !Array.isArray(keyset.keys)) {
          throw new OidcUnavailable();
        }
        return response;
      } catch {
        throw new OidcUnavailable();
      }
    },
  });
  try {
    const { payload } = await jwtVerify(token, keys, {
      issuer: ISSUER,
      audience,
      algorithms: ['RS256'],
      requiredClaims: ['exp', 'nbf', 'iss', 'aud'],
    });
    if (!validAudience(payload.aud, audience)) {
      throw new errors.JWTClaimValidationFailed('Unexpected audience');
    }
    return payload;
  } catch (error) {
    if (
      error instanceof OidcUnavailable ||
      error instanceof errors.JWKSTimeout ||
      error instanceof errors.JWKSInvalid
    ) {
      throw new OidcUnavailable();
    }
    throw error;
  }
}
